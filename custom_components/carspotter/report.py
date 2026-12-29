"""Earlier sessions from the report of a go-e wallbox.

The wallbox itself only knows the running session. Its report lies in the go-e
cloud, and the wallbox hands out a link to it. The report knows every stay to the
second and its highest power, which the hourly statistics cannot tell. New sessions
never need it: CarSpotter measures all of that itself, without any cloud.

The link opens the report for everybody. It is never stored, logged or passed on.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from math import isfinite
from statistics import median
from typing import Any

from aiohttp import ClientError, ClientTimeout
from yarl import URL

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONF_ENERGY, CONF_PLUG, CONF_POWER, DOMAIN, EMPTY_KWH, GOE
from .engine import SUGGESTION
from .manager import Manager, Session

CLOUD = ".go-e.io"
# Hours are estimated at both ends of an hourly block.
TOLERANCE = timedelta(minutes=20)
# From this share on, one stay stands for the whole block and the other way round.
MOST = 0.8
# Powers this close together belong to the same car, this far apart they do not.
SAME, OTHER = 0.03, 0.05
ENOUGH = 3


class ReportError(Exception):
    """The report could not be read. Never carries the link."""

    def __init__(self, code: str, text: str) -> None:
        """Remember a code the card can translate."""
        super().__init__(text)
        self.code = code


# ----------------------------------------------------------------------- reading


def goe_entry(manager: Manager) -> ConfigEntry | None:
    """The go-e integration behind the wallbox, if there is one."""
    registry = er.async_get(manager.hass)
    for key in (CONF_PLUG, CONF_ENERGY, CONF_POWER):
        entity = registry.async_get(manager.entry.data.get(key) or "")
        if entity and entity.platform == GOE and entity.config_entry_id:
            return manager.hass.config_entries.async_get_entry(entity.config_entry_id)
    return None


async def _ask_wallbox(hass: HomeAssistant, host: str) -> Any:
    base = host if host.startswith(("http://", "https://")) else f"http://{host}"
    url = f"{base.rstrip('/')}/api/status"
    try:
        async with async_get_clientsession(hass).get(
            url, params={"filter": "dll"}, timeout=ClientTimeout(total=15)
        ) as answer:
            if answer.status != 200:
                return None
            return (await answer.json(content_type=None)).get("dll")
    except AttributeError, ClientError, TimeoutError, ValueError:
        return None


def _ask_integration(hass: HomeAssistant, entry: ConfigEntry) -> Any:
    """With a password the integration listens to everything, the link included."""
    try:
        return hass.data[GOE][entry.entry_id].data.get("dll")
    except AttributeError, KeyError, TypeError:
        return None


def _ticket(link: Any) -> URL | None:
    """Address of the report as data. Only go-e itself is ever asked."""
    try:
        url = URL(link)
        ticket = url.query.get("e")
        if url.scheme != "https" or not (url.host or "").endswith(CLOUD) or not ticket:
            return None
        return url.origin().with_path("/api/v1/direct_json").with_query(e=ticket)
    except TypeError, ValueError:
        return None


async def _fetch(hass: HomeAssistant, entry: ConfigEntry) -> Any:
    link = None
    if host := entry.data.get(CONF_HOST):
        link = _ticket(await _ask_wallbox(hass, host))
    link = link or _ticket(_ask_integration(hass, entry))
    if link is None:
        raise ReportError("no_link", "The wallbox did not hand out a link")
    problem = "no answer"
    try:
        async with async_get_clientsession(hass).get(
            link, timeout=ClientTimeout(total=90), allow_redirects=False
        ) as answer:
            if answer.status == 200:
                return await answer.json(content_type=None)
            problem = f"HTTP {answer.status}"
    except ClientError, TimeoutError, ValueError:
        pass  # the original error would contain the link
    raise ReportError("no_report", f"The go-e cloud did not deliver: {problem}")


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if isfinite(value) else None


def read(payload: Any) -> list[Session]:
    """Finished stays of the report, oldest first. Broken rows are left out."""
    rows = payload.get("data") if isinstance(payload, Mapping) else None
    if not isinstance(rows, list):
        raise ReportError("no_report", "The report has an unknown form")
    out: dict[str, Session] = {}
    for row in rows:
        if not isinstance(row, Mapping) or row.get("still_running") is True:
            continue
        start, end = _number(row.get("startUnix")), _number(row.get("endUnix"))
        kwh, peak = _number(row.get("energy")), _number(row.get("max_power"))
        if start is None or end is None or kwh is None or end <= start:
            continue
        if not EMPTY_KWH <= kwh <= 500:
            continue
        try:
            times = [
                datetime.fromtimestamp(int(ms / 1000), UTC).isoformat()
                for ms in (start, end)
            ]
        except OSError, OverflowError, ValueError:
            continue
        out[times[0]] = Session(
            start=times[0],
            end=times[1],
            energy_kwh=round(kwh, 3),
            peak_kw=round(max(peak or 0.0, 0.0), 2),
            imported=True,
            exact=True,
            finished=True,
        )
    if rows and not out:
        raise ReportError("no_report", "The report has an unknown form")
    return sorted(out.values(), key=lambda s: s.begin)


# ----------------------------------------------------------------------- merging


@dataclass(slots=True)
class Share:
    """Energy of one hourly block that belongs to one stay."""

    block: Session
    stay: Session
    kwh: float


def _end(session: Session) -> datetime:
    return session.until or session.begin


def shares(estimated: Sequence[Session], stays: Sequence[Session]) -> list[Share]:
    """Hand out the energy of the blocks to the stays, in the order of time."""
    left = [b.energy_kwh for b in estimated]
    out, first = [], 0
    for stay in stays:
        need = stay.energy_kwh
        while first < len(estimated) and _end(estimated[first]) <= stay.begin - TOLERANCE:
            first += 1
        for number in range(first, len(estimated)):
            block = estimated[number]
            if need <= 0 or block.begin >= _end(stay) + TOLERANCE:
                break
            kwh = min(left[number], need)
            if kwh > 0:
                out.append(Share(block, stay, kwh))
                left[number] -= kwh
                need -= kwh
    return out


def unexplained(blocks: Sequence[Session], found: Sequence[Share]) -> list[Session]:
    """What the report does not know, for example after an outage."""
    taken: dict[int, float] = {}
    for share in found:
        taken[id(share.block)] = taken.get(id(share.block), 0) + share.kwh
    kept = []
    for block in blocks:
        gone, whole = taken.get(id(block), 0.0), block.energy_kwh
        if gone and whole - gone <= max(1.0, (1 - MOST) * whole):
            continue
        if gone:
            if block.cost is not None:
                block.cost = round(block.cost * (whole - gone) / whole, 4)
            block.energy_kwh = round(whole - gone, 3)
            if gone > (1 - MOST) * whole:
                block.soc_start, block.soc_end = {}, {}
        kept.append(block)
    return kept


def usual_power(sessions: Collection[Session]) -> dict[str, float]:
    """Typical highest power of every car we know well enough."""
    peaks: dict[str, list[float]] = {}
    for session in sessions:
        if session.vehicle and session.exact and session.peak_kw >= 1:
            peaks.setdefault(session.vehicle, []).append(session.peak_kw)
    return {v: median(p[-30:]) for v, p in peaks.items() if len(p) >= ENOUGH}


def by_power(peak: float, usual: Mapping[str, float], cars: Collection[str]) -> str | None:
    """The one car that always charges like this, if all the others never do."""
    if len(cars) < 2 or not set(cars) <= usual.keys():
        return None
    off = {v: abs(peak - p) / p for v, p in usual.items()}
    best = min(off, key=lambda v: off[v])
    if off[best] > SAME or any(o < OTHER for v, o in off.items() if v != best):
        return None
    return best


def _suggest(stay: Session, car: str | None) -> None:
    stay.guess, stay.probability = car, SUGGESTION if car else 0.0
    stay.reasons = {car: ["usual_power"]} if car else {}
    stay.soc_start, stay.soc_end = {}, {}


def merge(
    earlier: Sequence[Session], report: Sequence[Session], cars: Collection[str]
) -> tuple[list[Session], int]:
    """Replace hourly blocks by the stays of the report. Nothing gets lost.

    A stay inherits the car and the money of its block. If several stays hide in one
    block, nobody knows which of them the car belonged to, so the power decides what
    to suggest. Blocks the report does not know stay as they are.
    """
    exact = [s for s in earlier if s.exact]
    seen = {s.start for s in exact}
    fresh = [s for s in report if s.start not in seen]
    blocks = [s for s in earlier if not s.exact]
    found = shares(blocks, fresh)
    by_block: dict[int, list[Share]] = {}
    by_stay: dict[int, list[Share]] = {}
    for share in found:
        by_block.setdefault(id(share.block), []).append(share)
        by_stay.setdefault(id(share.stay), []).append(share)
    unsure: set[int] = set()
    for stay in fresh:
        parts = by_stay.get(id(stay), [])
        covered = sum(p.kwh for p in parts)
        if parts and covered >= MOST * stay.energy_kwh:
            if all(p.block.cost is not None and p.block.energy_kwh for p in parts):
                money = sum(p.block.cost * p.kwh / p.block.energy_kwh for p in parts)
                stay.cost = round(money * stay.energy_kwh / covered, 4)
        votes: dict[str | None, float] = {}
        for part in parts:
            whole = sum(p.kwh for p in by_block[id(part.block)])
            alike = all(
                abs(p.stay.peak_kw - stay.peak_kw) <= SAME * stay.peak_kw
                for p in by_block[id(part.block)]
            )
            if part.kwh >= MOST * whole or (alike and stay.peak_kw >= 1):
                votes[part.block.vehicle] = votes.get(part.block.vehicle, 0) + part.kwh
        car = max(votes, key=lambda v: votes[v]) if votes else None
        if car is None or votes[car] < MOST * covered:
            unsure.add(id(stay))
            continue
        source = max(
            (p for p in parts if p.block.vehicle == car), key=lambda p: p.kwh
        ).block
        stay.answer, stay.guess = source.answer, source.guess
        stay.probability, stay.reasons = source.probability, dict(source.reasons)
        if source.energy_kwh * MOST <= stay.energy_kwh:
            stay.soc_start, stay.soc_end = dict(source.soc_start), dict(source.soc_end)
    usual = usual_power([*exact, *fresh])
    for stay in fresh:
        car = by_power(stay.peak_kw, usual, cars)
        # A battery that rose elsewhere fooled the import, the power tells.
        if id(stay) in unsure or (stay.answer is None and car and car != stay.guess):
            _suggest(stay, car)
    kept = unexplained(blocks, found)
    return sorted([*exact, *fresh, *kept], key=lambda s: s.begin), len(fresh)


async def async_report(hass: HomeAssistant, manager: Manager) -> dict[str, int]:
    """Load the report and take over what is better than the statistics."""
    entry_id, entry = manager.entry.entry_id, goe_entry(manager)
    if entry is None:
        raise ReportError("no_link", "This wallbox is not a go-e")
    stays = read(await _fetch(hass, entry))
    # The entry may have been reloaded meanwhile, the old manager is gone then.
    if (current := hass.data[DOMAIN]["managers"].get(entry_id)) is None:
        raise ReportError("no_report", "CarSpotter is just restarting")
    live = min((s.begin for s in current.sessions if not s.imported), default=None)
    stays = [s for s in stays if live is None or _end(s) <= live]
    copies = [Session.load(asdict(s)) for s in current.earlier]
    merged, count = merge([c for c in copies if c], stays, current.candidates.keys())
    if count:
        current.replace_earlier(merged)
    return {
        "count": count,
        "open": sum(s.exact and s.vehicle is None for s in current.earlier),
    }
