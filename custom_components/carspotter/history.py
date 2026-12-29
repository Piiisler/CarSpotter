"""Rebuild earlier sessions from Home Assistant's long-term statistics.

The hourly statistics know how much the wallbox delivered and how full the cars
were. A block of charging hours belongs to a car if its battery rose by the right
amount: at the same time, or days later when the car woke up. Each rise explains
one block only, and whatever stays ambiguous stays open.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.core import HomeAssistant

from .const import CONF_CAPACITY, CONF_COST, CONF_ENERGY, CONF_SOC, DOMAIN, LATE_SOC
from .engine import fits
from .manager import Manager, Session
from .report import shares, unexplained

HOUR = 3600
MIN_KWH = 0.15
RISE_PAUSE = 2 * HOUR


@dataclass
class Block:
    """Consecutive hours in which the wallbox delivered energy."""

    first: float  # start of the first hour
    end: float
    hours: list[float]
    start: float = 0
    cost: float | None = None

    @property
    def kwh(self) -> float:
        """Energy of the whole block."""
        return sum(self.hours)


@dataclass
class Rise:
    """A battery rise: level before, since when, level after, when it came."""

    low: float
    since: float
    high: float
    start: float
    end: float


def blocks(energy: Sequence[Mapping], cost: Sequence[Mapping] = ()) -> list[Block]:
    """Join charging hours to blocks. One idle hour separates two blocks."""
    prices = {row["start"]: row.get("change") for row in cost}
    out: list[Block] = []
    for row in energy:
        change = row.get("change") or 0
        if change <= MIN_KWH:
            continue
        if not out or row["start"] > out[-1].end:
            out.append(Block(row["start"], row["start"], []))
        block = out[-1]
        block.end = row["start"] + HOUR
        block.hours.append(change)
        if (money := prices.get(row["start"])) is not None:
            block.cost = (block.cost or 0) + money
    for block in out:
        block.start = block.first
        # The first and last hour are rarely full. Estimate the real times.
        if len(block.hours) > 1:
            full = max(block.hours)
            block.start += round((1 - block.hours[0] / full) * HOUR)
            block.end -= round((1 - block.hours[-1] / full) * HOUR)
    return out


def rises(rows: Sequence[Mapping]) -> list[Rise]:
    """All battery rises, steps close together count as one."""
    out: list[Rise] = []
    level = since = None
    for row in rows:
        low, high, at = row.get("min"), row.get("max"), row["start"]
        if low is None or high is None:
            continue
        if level is None:
            level, since = low, at
        if high > level:
            last = out[-1] if out else None
            if last and at - last.end <= RISE_PAUSE and level == last.high:
                last.high, last.end = high, at + HOUR
            else:
                out.append(Rise(min(level, low), since, high, at, at + HOUR))
            level, since = high, at + HOUR
        elif low < level:
            level, since = low, at + HOUR
    return out


def _during(rows: Mapping[float, Mapping], block: Block) -> tuple[float, float] | None:
    """Battery level at the beginning and at the end of a block."""
    hours = [
        rows[at]
        for i in range(len(block.hours) + 1)  # reports may lag an hour
        if (at := block.first + i * HOUR) in rows
        and rows[at].get("min") is not None
        and rows[at].get("max") is not None
    ]
    if not hours:
        return None
    earlier = rows.get(block.first - HOUR) or {}
    if len(hours) == 1 and (earlier.get("max") or 0) > hours[0]["min"]:
        return None  # one hour with a fall and maybe a rise tells nothing
    # A level that falls during the block is a car on the road, not a rise.
    return hours[0]["min"], hours[-1]["max"]


def assign(
    found: list[Block], soc: Mapping[str, Sequence[Mapping]], capacity: Mapping
) -> list[Session]:
    """Match blocks and battery rises."""
    owner: dict[int, tuple[str, float, float]] = {}
    index = {v: {r["start"]: r for r in rows} for v, rows in soc.items()}
    risen = {v: rises(rows) for v, rows in soc.items()}

    def _maybe_earlier(vehicle: str, number: int, rise: float) -> bool:
        """A sleeping car may be telling about an earlier block of the same size."""
        block = found[number]
        since = next(
            (r.since for r in risen[vehicle] if block.first <= r.start <= block.end),
            block.first,
        )
        for other in range(number - 1, -1, -1):
            if found[other].end < since:
                return False
            if other not in owner and fits(
                rise, capacity.get(vehicle), found[other].kwh
            ):
                return True
        return False

    # First the clear cases: a battery rose while the wallbox was charging.
    for number, block in enumerate(found):
        fitting = []
        for vehicle, rows in index.items():
            level = _during(rows, block)
            if (
                level
                and fits(level[1] - level[0], capacity.get(vehicle), block.kwh)
                and not _maybe_earlier(vehicle, number, level[1] - level[0])
            ):
                fitting.append((vehicle, *level))
        if len(fitting) == 1:
            owner[number] = fitting[0]
    # Then the cars that slept: a later rise with exactly one open block to it.
    wait = LATE_SOC.total_seconds()
    late: dict[int, list[tuple[str, float, float]]] = {}
    for vehicle in soc:
        first = 0
        for rise in risen[vehicle]:
            earliest = max(rise.since - HOUR, rise.start - wait)
            while first < len(found) and found[first].end < earliest:
                first += 1
            span = []
            for number in range(first, len(found)):
                if found[number].first > rise.start:
                    break
                span.append(number)
            if any(owner.get(n, ("",))[0] == vehicle for n in span):
                continue
            matching = [
                n
                for n in span
                if n not in owner
                and fits(rise.high - rise.low, capacity.get(vehicle), found[n].kwh)
            ]
            if len(matching) == 1:
                late.setdefault(matching[0], []).append((vehicle, rise.low, rise.high))
    owner |= {n: claims[0] for n, claims in late.items() if len(claims) == 1}
    return [_session(block, owner.get(n)) for n, block in enumerate(found)]


def _session(block: Block, owner: tuple[str, float, float] | None) -> Session:
    session = Session(
        start=_iso(block.start),
        end=_iso(block.end),
        energy_kwh=round(block.kwh, 3),
        cost=None if block.cost is None else round(block.cost, 4),
        imported=True,
        finished=True,
    )
    if owner:
        vehicle, low, high = owner
        session.guess, session.probability = vehicle, 0.95
        session.reasons = {vehicle: ["battery_fits"]}
        session.soc_start, session.soc_end = {vehicle: low}, {vehicle: high}
    return session


def _iso(stamp: float) -> str:
    return datetime.fromtimestamp(stamp, UTC).isoformat()


def _work(
    hass: HomeAssistant,
    since: datetime,
    energy: str,
    cost: str | None,
    cars: dict[str, str | None],
    capacity: dict[str, float | None],
) -> list[Session]:
    """Runs in a worker thread, years of data take a moment."""
    ids = {energy, *(c for c in cars.values() if c)} | ({cost} if cost else set())
    rows = statistics_during_period(
        hass, since, None, ids, "hour", {"energy": "kWh"}, {"change", "min", "max"}
    )
    found = blocks(rows.get(energy, []), rows.get(cost or "", []))
    return assign(found, {v: rows.get(c or "", []) for v, c in cars.items()}, capacity)


async def async_import(
    hass: HomeAssistant, manager: Manager, days: int, cost_entity: str | None = None
) -> int:
    """Read the statistics and hand the sessions to the manager."""
    entry_id = manager.entry.entry_id
    since = datetime.now(UTC) - timedelta(days=days)
    found = await get_instance(hass).async_add_executor_job(
        partial(
            _work,
            hass,
            since,
            manager.entry.data[CONF_ENERGY],
            cost_entity or manager.entry.data.get(CONF_COST),
            {v: s.data.get(CONF_SOC) for v, s in manager.vehicles.items()},
            {v: s.data.get(CONF_CAPACITY) for v, s in manager.vehicles.items()},
        )
    )
    # The entry may have been reloaded meanwhile, the old manager is gone then.
    current = hass.data[DOMAIN]["managers"].get(entry_id)
    if current is None:
        return 0
    # The wallbox's own report knows better, only its gaps are filled.
    exact = [s for s in current.sessions if s.exact]
    since = min((s.begin for s in found), default=since)
    return current.replace_imported(unexplained(found, shares(found, exact)), since)
