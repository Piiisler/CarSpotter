"""Follow the wallbox, keep the session book and ask the engine for its verdict."""

from dataclasses import asdict, dataclass, field, fields
from datetime import datetime, timedelta
from math import isfinite
from statistics import median
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_LATITUDE,
    ATTR_LONGITUDE,
    ATTR_UNIT_OF_MEASUREMENT,
    CONF_NAME,
    STATE_HOME,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import (
    CoreState,
    Event,
    HassJob,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.location import distance
from homeassistant.util.unit_conversion import EnergyConverter, PowerConverter

from .const import (
    ASK_AFTER,
    ASK_AFTER_KWH,
    ASK_AT_MOST,
    BLINK,
    CERTAIN,
    CHARGING_KW,
    CONF_ARCHIVED,
    CONF_CAPACITY,
    CONF_CAR_CHARGING,
    CONF_CAR_PLUG,
    CONF_COST,
    CONF_ENERGY,
    CONF_HINTS_AGAINST,
    CONF_HINTS_FOR,
    CONF_MAX_KW,
    CONF_PLUG,
    CONF_POWER,
    CONF_PRICE,
    CONF_SOC,
    CONF_TRACKER,
    DOMAIN,
    EMPTY_KWH,
    EVENT_ASSIGNED,
    EVENT_FINISHED,
    EVENT_IDENTIFIED,
    EVENT_QUESTION,
    GRACE,
    GUEST,
    HEAD_START,
    KEEP_EMPTY,
    LAST_WORD,
    LATE_SOC,
    LATE_STEPS,
    MAX_GAP,
    RISE_PAUSE,
    SAVE_SECONDS,
    SETTLE_SECONDS,
    STEADY,
    SUBENTRY_VEHICLE,
    SWAP,
    TICK,
)
from .engine import SUGGESTION, Clues, Habit, Verdict, Wallbox, decide, fits, possible
from .meter import Meter

type CarSpotterConfigEntry = ConfigEntry[Manager]

PLUGGED_WORDS = {
    "on", "true", "plugged", "plugged_in", "connected", "locked", "charging",
    "completed", "charging_completed", "initialising", "instant_charging",
    "charging_error",
}
UNPLUGGED_WORDS = {
    "off", "false", "unplugged", "not_plugged", "not_plugged_in", "disconnected",
}
CHARGING_WORDS = {
    "on", "true", "charging", "chargingactive", "instant_charging", "in_progress",
}
SETTLED = "settled"
SIGNAL_SETTLED = f"{DOMAIN}_settled"
LONG_AGO = datetime.min.replace(tzinfo=dt_util.UTC)


@callback
def guard_start(hass: HomeAssistant) -> None:
    """Watch the start of Home Assistant, when many states are not real yet."""
    data = hass.data.setdefault(DOMAIN, {})
    if hass.state is CoreState.running:
        data.setdefault(SETTLED, True)
        return
    if data.get(SETTLED) is False:
        return
    data[SETTLED] = False

    @callback
    def settle(_now: datetime) -> None:
        data[SETTLED] = True
        async_dispatcher_send(hass, SIGNAL_SETTLED)

    @callback
    def started(hass: HomeAssistant) -> None:
        async_dispatcher_send(hass, SIGNAL_SETTLED)
        async_call_later(
            hass, SETTLE_SECONDS, HassJob(settle, cancel_on_shutdown=True)
        )

    async_at_started(hass, started)


@dataclass
class Session:
    """One stay at the wallbox, from plugging in to unplugging."""

    start: str
    end: str | None = None
    energy_kwh: float = 0.0
    cost: float | None = None
    unpriced: bool = False  # part of the energy came without a known price
    peak_kw: float = 0.0
    soc_start: dict[str, float] = field(default_factory=dict)
    soc_end: dict[str, float] = field(default_factory=dict)
    guess: str | None = None
    probability: float = 0.0
    answer: str | None = None
    reasons: dict[str, list[str]] = field(default_factory=dict)
    imported: bool = False
    exact: bool = False  # from the wallbox's own report, not from hourly values
    # News of a car before this moment belong to an earlier stay.
    news_since: str | None = None
    # kWh the wallbox had delivered when a battery level was heard: first, latest.
    soc_kwh: dict[str, list[float]] = field(default_factory=dict)
    charged: list[str] = field(default_factory=list)
    denied: list[str] = field(default_factory=list)
    kept: dict[str, Any] | None = None  # the last certain verdict and when it fell
    told: str | None = None  # car the charging logic already heard about
    asked: bool = False
    finished: bool = False

    @classmethod
    def load(cls, data: dict[str, Any]) -> Session | None:
        """Tolerant loading, one broken session must not stop the others."""
        try:
            session = cls(data["start"])
            for field_ in fields(cls):
                value, usual = data.get(field_.name), getattr(session, field_.name)
                kind = (int, float) if isinstance(usual, float) else type(usual)
                if value is not None and (usual is None or isinstance(value, kind)):
                    setattr(session, field_.name, value)
            times = [session.start, session.end, session.news_since]
            if any(t and datetime.fromisoformat(t).tzinfo is None for t in times):
                return None
            if session.cost is not None:
                session.cost = float(session.cost)
        except AttributeError, KeyError, TypeError, ValueError:
            return None
        return session if isfinite(session.energy_kwh) else None

    @property
    def vehicle(self) -> str | None:
        """Vehicle this session is booked on, None while nobody knows."""
        if self.answer:
            return self.answer
        return self.guess if self.probability >= CERTAIN else None

    @property
    def begin(self) -> datetime:
        """Start as a time."""
        return datetime.fromisoformat(self.start)

    @property
    def until(self) -> datetime | None:
        """End as a time."""
        return datetime.fromisoformat(self.end) if self.end else None


LEVEL_KEYS = {"entity", "base", "last", "since", "rose"}
WORD_KEYS = {"plug", "plug_at", "charge", "charge_at", "gone"}


def _whole(data: Any, keys: set[str]) -> dict[str, dict[str, Any]]:
    """Only complete entries, the others start afresh."""
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, dict) and keys <= v.keys()}


def _usable(state: State | None) -> State | None:
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE, ""):
        return None
    return state


def _word(state: State) -> str:
    return state.state.strip().lower().replace(" ", "_").replace("-", "_")


class Manager:
    """Heart of the integration."""

    def __init__(self, hass: HomeAssistant, entry: CarSpotterConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.signal = f"{DOMAIN}_{entry.entry_id}"
        self.sessions: list[Session] = []
        self.verdict: Verdict | None = None
        self.revision = 0  # counts everything but the running measurement
        self.closed = False
        self.meter: Meter | None = None
        self.paid: Meter | None = None
        self.price: float | None = None
        self.levels: dict[str, dict[str, Any]] = {}
        self.words: dict[str, dict[str, Any]] = {}
        self._late: dict[str, datetime] = {}
        self._power_report: datetime | None = None
        self._power_before: float | None = None
        self._save_pending = False
        self._seen: datetime | None = None
        self._watching = False
        self._off: datetime | None = None  # unplugged, but not believed yet
        self.vehicles = {
            sub_id: sub
            for sub_id, sub in entry.subentries.items()
            if sub.subentry_type == SUBENTRY_VEHICLE
        }
        # Archived cars keep their history but no longer take part in guessing.
        self.candidates = {
            sub_id: sub
            for sub_id, sub in self.vehicles.items()
            if not sub.data.get(CONF_ARCHIVED)
        }
        self._own: set[str] = set()
        self._missing: list[str] = []
        self._spoken = {
            entity_id
            for sub in self.candidates.values()
            for key in (CONF_CAR_PLUG, CONF_CAR_CHARGING)
            if (entity_id := sub.data.get(key))
        }
        self._store: Store[dict] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")

    # ---------------------------------------------------------------- start, stop

    async def async_start(self) -> None:
        """Load the session book and start listening."""
        if data := await self._store.async_load():
            loaded = (Session.load(item) for item in data.get("sessions") or [])
            self.sessions = [s for s in loaded if s]
            self.meter = Meter.load(data.get("meter"))
            self.paid = Meter.load(data.get("paid"))
            self.price = data.get("price")
            self.levels = _whole(data.get("levels"), LEVEL_KEYS)
            self.words = _whole(data.get("words"), WORD_KEYS)
            self._seen = dt_util.parse_datetime(str(data.get("seen")))
        # Listening to our own entities would go round in circles.
        registry = er.async_get(self.hass)
        self._own = {
            e.entity_id for e in registry.entities.values() if e.platform == DOMAIN
        }
        self._spoken -= self._own
        self.words = {e: w for e, w in self.words.items() if e in self._spoken}
        if self._seen and not self.hass.data[DOMAIN][SETTLED]:
            # What the cars said while Home Assistant was away, nobody heard.
            for known in self.words.values():
                known["gone"] = known["gone"] or self._seen.isoformat()
        keys = (CONF_PLUG, CONF_POWER, CONF_ENERGY, CONF_COST, CONF_PRICE)
        watched = {self.entry.data.get(k) for k in keys}
        for sub in self.candidates.values():
            watched |= {
                sub.data.get(k)
                for k in (CONF_SOC, CONF_CAR_PLUG, CONF_CAR_CHARGING, CONF_TRACKER)
            }
            for key in (CONF_HINTS_FOR, CONF_HINTS_AGAINST):
                watched |= set(sub.data.get(key) or [])
        unload = self.entry.async_on_unload
        unload(
            async_track_state_change_event(
                self.hass, [e for e in watched if e and e not in self._own], self._on_change
            )
        )
        unload(async_track_time_interval(self.hass, self._tick, TICK))
        unload(async_dispatcher_connect(self.hass, SIGNAL_SETTLED, self.update))
        self.update()

    async def async_stop(self) -> None:
        """Write the session book one last time."""
        self.closed = True
        ir.async_delete_issue(self.hass, DOMAIN, f"missing_{self.entry.entry_id}")
        await self._store.async_save(self._data())

    async def async_remove(self) -> None:
        """Forget everything, the wallbox was deleted."""
        await self._store.async_remove()

    @callback
    def _data(self) -> dict:
        self._save_pending = False
        return {
            "sessions": [asdict(s) for s in self.sessions],
            "meter": self.meter.dump() if self.meter else None,
            "paid": self.paid.dump() if self.paid else None,
            "price": self.price,
            "levels": self.levels,
            "words": self.words,
            "seen": self._seen.isoformat() if self._seen else None,
        }

    @callback
    def _save(self, now: bool = False) -> None:
        """Important news at once, measurements at a steady pace."""
        if now:
            self.hass.async_create_task(self._store.async_save(self._data()))
        elif not self._save_pending:
            self._save_pending = True
            self._store.async_delay_save(self._data, SAVE_SECONDS)

    # ------------------------------------------------------------------ questions

    def name(self, vehicle: str | None) -> str | None:
        """Display name of a vehicle id. Deleted vehicles have none."""
        if sub := self.vehicles.get(vehicle or ""):
            return sub.data[CONF_NAME]
        return None

    @property
    def last(self) -> Session | None:
        """Running session, or the last one if nothing is plugged in."""
        return self.sessions[-1] if self.sessions else None

    @property
    def active(self) -> Session | None:
        """Session that is running right now."""
        return self.last if self.last and self.last.end is None else None

    @property
    def subject(self) -> Session | None:
        """The session a user means when he answers now.

        That is the one we asked about, even if the next car is plugged in already.
        """
        if (question := self.question) is not None:
            return question
        return next(
            (s for s in reversed(self.sessions) if s.end is None or s.energy_kwh), None
        )

    @property
    def question(self) -> Session | None:
        """The newest session whose car we cannot tell."""
        now = dt_util.utcnow()
        for session in reversed(self.sessions):
            if session.imported or now - (session.until or now) > ASK_AT_MOST:
                return None
            if session.vehicle is not None or session.energy_kwh < ASK_AFTER_KWH:
                continue
            if session.end is not None or now - session.begin >= ASK_AFTER:
                return session
        return None

    @property
    def hit_rate(self) -> float | None:
        """Share of answered sessions in which the guess was right.

        Imported sessions were matched in another way and say nothing about this.
        """
        answered = [s for s in self.sessions if s.answer and s.guess and not s.imported]
        if not answered:
            return None
        return 100 * sum(s.answer == s.guess for s in answered) / len(answered)

    def booked(self, vehicle: str | None) -> list[Session]:
        """All sessions of one vehicle."""
        return [s for s in self.sessions if s.vehicle == vehicle]

    def details(self, session: Session, target_soc: float = 100) -> dict[str, Any]:
        """Everything a charging logic may want to know, always the same keys."""
        vehicle = session.vehicle or session.guess
        data = self.vehicles[vehicle].data if vehicle in self.vehicles else {}
        capacity, max_kw = data.get(CONF_CAPACITY), data.get(CONF_MAX_KW)
        soc, needed = self._number(data.get(CONF_SOC)), None
        if soc is not None and capacity:
            needed = round(max(0, target_soc - soc) / 100 * capacity * 1.1, 1)
        kwh, cost = session.energy_kwh, session.cost
        return {
            "entry_id": self.entry.entry_id,
            "wallbox": self.entry.title,
            "session": session.start,
            "plugged": session is self.active,
            "vehicle": GUEST if vehicle == GUEST else self.name(vehicle),
            "vehicle_id": vehicle,
            "certain": session.vehicle is not None,
            "confirmed": session.answer is not None,
            "probability": 100 if session.answer else round(100 * session.probability),
            "soc": soc,
            "capacity_kwh": capacity,
            "max_kw": max_kw,
            "energy_needed_kwh": needed,
            "energy_kwh": round(kwh, 3),
            "cost": None if cost is None else round(cost, 2),
            "price_per_kwh": round(cost / kwh, 4)
            if cost is not None and kwh >= EMPTY_KWH
            else None,
        }

    # -------------------------------------------------------------------- answers

    def find(self, start: str) -> Session | None:
        """Session by its start."""
        return next((s for s in reversed(self.sessions) if s.start == start), None)

    @callback
    def answer(self, vehicle: str | None, start: str | None = None) -> bool:
        """Take the user's word for a session. None withdraws the answer."""
        session = self.find(start) if start else self.subject
        if session is None:
            return False
        session.answer = vehicle
        self.revision += 1
        self.update(important=True)
        return True

    @callback
    def answer_open(
        self,
        vehicle: str,
        start: datetime | None = None,
        end: datetime | None = None,
        max_kwh: float | None = None,
        only: list[str] | None = None,
    ) -> int:
        """Assign many finished sessions at once, but only those still open."""
        count = 0
        for session in self.sessions:
            if (
                session.end is None
                or session.vehicle is not None
                or session.energy_kwh < EMPTY_KWH
                or (start and session.begin < start)
                or (end and session.begin > end)
                or (max_kwh is not None and session.energy_kwh > max_kwh)
                or (only is not None and session.start not in only)
            ):
                continue
            session.answer = vehicle
            count += 1
        if count:
            self.revision += 1
            self.update(important=True)
        return count

    @callback
    def report(
        self,
        vehicle: str | None,
        energy_kwh: float | None,
        cost: float | None,
        start: str | None = None,
    ) -> Session | None:
        """Take over what the charging logic knows better about a session."""
        session = self.find(start) if start else self._reported()
        if session is None:
            return None
        if vehicle is not None:
            session.answer = vehicle
        if energy_kwh is not None:
            session.energy_kwh = energy_kwh
        if cost is not None:
            session.cost, session.unpriced = cost, False
        self.revision += 1
        self.update(important=True)
        return session

    def _reported(self) -> Session | None:
        """Session a report without a session means: the running or just ended one."""
        now = dt_util.utcnow()
        previous = self.sessions[-2] if len(self.sessions) > 1 else None
        if (active := self.active) is not None:
            just_swapped = (
                previous is not None
                and previous.until is not None
                and not active.energy_kwh
                and now - previous.until < timedelta(minutes=2)
            )
            return previous if just_swapped else active
        last = self.last
        if last and last.until and now - last.until < timedelta(minutes=10):
            return last
        return None

    @callback
    def replace_imported(
        self, imported: list[Session], since: datetime | None = None
    ) -> int:
        """Swap in freshly imported sessions without ever losing anything.

        Only sessions inside the imported period are replaced. Answers move to the
        session at the same time. Whatever happened live is always kept.
        """
        if not imported:
            return 0
        since = since or min(s.begin for s in imported)
        live = [s for s in self.sessions if not s.imported]
        first = min((s.begin for s in live), default=None)
        exact = [s for s in self.sessions if s.exact]
        fresh = [
            s
            for s in imported
            if first is None or (s.until or s.begin) <= first
        ]
        kept = list(exact)
        # The statistics may know the money no longer, or not in this meter.
        paid = {s.start: s.cost for s in self.sessions if s.imported}
        for session in fresh:
            if session.cost is None:
                session.cost = paid.get(session.start)
        for old in (s for s in self.sessions if s.imported and not s.exact):
            if old.begin < since:
                kept.append(old)
            elif old.answer:
                twin = next(
                    (
                        s
                        for s in fresh
                        if s.begin <= (old.until or old.begin)
                        and old.begin <= (s.until or s.begin)
                    ),
                    None,
                )
                if twin:
                    twin.answer = old.answer
                else:
                    kept.append(old)
        # The period may begin in the middle of a session we know completely.
        fresh = [
            s
            for s in fresh
            if not any(
                s.begin < (k.until or k.begin) and k.begin < s.begin
                for k in kept
                if not k.exact
            )
        ]
        self.sessions = sorted([*kept, *fresh], key=lambda s: s.begin) + live
        self.revision += 1
        self.update(important=True)
        return len(fresh)

    @property
    def earlier(self) -> list[Session]:
        """Everything from before the time CarSpotter watched itself."""
        return [s for s in self.sessions if s.imported]

    @callback
    def replace_earlier(self, sessions: list[Session]) -> None:
        """Swap in better knowledge about the time before."""
        self.sessions = sessions + [s for s in self.sessions if not s.imported]
        self.revision += 1
        self.update(important=True)

    # ------------------------------------------------------------------ main cycle

    @callback
    def _on_change(self, _event: Event) -> None:
        self.update()

    @callback
    def _tick(self, _now: datetime) -> None:
        """Some conclusions need nothing but time."""
        if self.last and not self.last.finished and not self.last.imported:
            self.update()

    @callback
    def update(self, *, important: bool = False) -> None:
        """Read everything once and bring the session book up to date."""
        # While shutting down, states vanish in any order.
        if self.closed or self.hass.is_stopping:
            return
        now, revision = dt_util.utcnow(), self.revision
        guard = self.hass.data[DOMAIN]
        self._bridge_gap(now)
        self._listen(now)
        plug = _usable(self.hass.states.get(self.entry.data[CONF_PLUG]))
        # Wallbox unreachable: change nothing instead of inventing an unplugging.
        if plug is not None:
            plugged = plug.state == STATE_ON
            if plugged and self.active is None:
                self._begin(max(plug.last_changed, self._seen or LONG_AGO), now)
            elif not plugged and self.active:
                self._off = self._off or now
                if guard[SETTLED]:
                    self._end(self.active, now)
            if plugged or self.active is None:
                self._off = None
        # While the plug is still silent after a start, nobody knows yet whom the
        # energy belongs to. The meter waits.
        if plug is not None or self.active:
            self._measure(now)
        if self.active:
            self._judge(self.active, now)
        self._follow_batteries(now)
        if self.hass.state is CoreState.running:
            self._finish(now)
            self._announce()
            if guard[SETTLED]:
                self._report_missing()
        self._seen = now
        self._save(now=important or revision != self.revision)
        async_dispatcher_send(self.hass, self.signal)

    def _report_missing(self) -> None:
        """Renamed or deleted wallbox entities would stop everything silently."""
        keys = (CONF_PLUG, CONF_POWER, CONF_ENERGY)
        missing = [e for k in keys if not self.hass.states.get(e := self.entry.data[k])]
        if missing == self._missing:
            return
        self._missing = missing
        issue = f"missing_{self.entry.entry_id}"
        if not missing:
            ir.async_delete_issue(self.hass, DOMAIN, issue)
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="missing_entities",
            translation_placeholders={
                "wallbox": self.entry.title,
                "entities": ", ".join(missing),
            },
        )

    def _bridge_gap(self, now: datetime) -> None:
        """After a long time offline nobody knows what happened meanwhile."""
        if self._watching:
            return
        self._watching = True
        if self._seen is None or now - self._seen <= MAX_GAP:
            return
        self.meter = self.paid = None
        if self.active:
            self.active.end = self._seen.isoformat()
            self.revision += 1

    def _begin(self, start: datetime, now: datetime) -> None:
        previous = self.last
        if (
            previous
            and previous.until
            and not previous.finished
            and start - previous.until < BLINK
        ):
            # Nobody changes a cable that fast, the wallbox just blinked.
            previous.end = None
            self.revision += 1
            return
        since = start - HEAD_START
        if previous and previous.until:
            since = max(since, previous.until)
            start = max(start, previous.until)
        session = Session(start=start.isoformat())
        session.news_since = since.isoformat()
        self.sessions.append(session)
        self.verdict = None
        self._power_before = None
        self.revision += 1

    def _end(self, session: Session, now: datetime) -> None:
        session.end = now.isoformat()
        kept, off = session.kept, self._off or now
        # The car noticed the unplugging before the wallbox did. After a start of
        # Home Assistant we heard both at once, but waited to believe the wallbox.
        if (
            session.vehicle is None
            and kept
            and off - datetime.fromisoformat(kept["at"]) <= LAST_WORD
        ):
            session.guess = kept["guess"]
            session.probability = kept["probability"]
            session.reasons = kept["reasons"]
        self.verdict = None
        self.revision += 1
        self.entry.async_on_unload(
            async_call_later(
                self.hass, GRACE + timedelta(seconds=1), self._after_grace
            )
        )

    @callback
    def _after_grace(self, _now: datetime) -> None:
        self.update()

    def _finish(self, now: datetime) -> None:
        """Close ended sessions once the last meter reading had time to arrive."""
        for session in [s for s in self.sessions if not s.finished and not s.imported]:
            if session.until is None:
                continue
            if now - session.until < GRACE:
                continue
            if session is self.last:
                self._book(session, now, settle=True)
            session.finished = True
            self.revision += 1
            empty = session.energy_kwh < EMPTY_KWH and session.answer is None
            if session.vehicle is not None and session.told is None and not empty:
                session.told = session.vehicle
                self._fire(EVENT_IDENTIFIED, session)
            if not empty or session.told:
                self._fire(EVENT_FINISHED, session)
        # Replugged cables leave empty sessions behind. Nobody needs those. If the
        # charging logic heard of one, it gets some time to report about it.
        for session in list(self.sessions):
            if (
                session.finished
                and not session.imported
                and session.answer is None
                and session.energy_kwh < EMPTY_KWH
                and not (session.told and now - session.until < KEEP_EMPTY)
            ):
                self.sessions.remove(session)
                self.revision += 1

    # ----------------------------------------------------------------- measurement

    def _measure(self, now: datetime) -> None:
        session = self.active
        if session is not None:
            power = self._power()
            state = self.hass.states.get(self.entry.data[CONF_POWER])
            if power is not None and state:
                # One reading may be a spike, two in a row or a lasting one are real.
                if now - state.last_changed >= STEADY:
                    session.peak_kw = max(session.peak_kw, power)
                elif state.last_reported != self._power_report:
                    if self._power_before is not None:
                        steady = min(power, self._power_before)
                        session.peak_kw = max(session.peak_kw, steady)
                    self._power_before = power
                self._power_report = state.last_reported
            previous = self.sessions[-2] if len(self.sessions) > 1 else None
            if (
                previous
                and previous.until
                and now - session.begin < SWAP
                and session.begin - previous.until < timedelta(minutes=1)
            ):
                session = previous
        elif self.last and self.last.until and now - self.last.until <= GRACE:
            session = self.last
        self._book(session, now)

    def _book(self, session: Session | None, now: datetime, settle: bool = False) -> None:
        """Read both meters and book what was added."""
        energy = self._energy()
        entity_id = self.entry.data[CONF_ENERGY]
        if self.meter is None or self.meter.entity != entity_id:
            if energy is not None:
                self.meter = Meter(entity_id, energy, now.isoformat())
            kwh = 0.0
        else:
            kwh = self.meter.read(energy, now) if energy is not None else 0.0
            if settle:
                kwh += self.meter.confirm(now)
        if (price := self._price()) is not None:
            self.price = price
        money = self._paid(now, settle)
        if session is None or session.imported:
            return
        session.energy_kwh += kwh
        if (kwh or money) and session is not self.active:
            self.revision += 1  # the card only follows the running session
        if self.entry.data.get(CONF_COST):
            if money is not None:
                session.cost = (session.cost or 0) + money
        elif kwh:
            if self.price is None:
                session.unpriced = True
                session.cost = None
            elif not session.unpriced:
                session.cost = (session.cost or 0) + kwh * self.price

    def _paid(self, now: datetime, settle: bool) -> float | None:
        """What the cost meter added, None as long as it says nothing."""
        entity_id = self.entry.data.get(CONF_COST)
        value = self._number(entity_id)
        if not entity_id:
            self.paid = None
            return None
        if self.paid is None or self.paid.entity != entity_id:
            if value is not None:
                self.paid = Meter(entity_id, value, now.isoformat())
            return None
        added = self.paid.read(value, now, may_fall=True) if value is not None else 0.0
        if settle:
            added += self.paid.confirm(now)
        return added or None

    # ------------------------------------------------------------------- judgement

    def _judge(self, session: Session, now: datetime) -> None:
        charging = (self._power() or 0) >= CHARGING_KW
        clues = {v: self._clues(v, session, charging, now) for v in self.candidates}
        if session.answer is not None:
            return
        if not clues:
            self.verdict = None
            session.guess, session.probability = None, 0.0
            return
        box = Wallbox(charging, session.energy_kwh, session.peak_kw)
        verdict = self.verdict = decide(box, clues, self._habits(session))
        before = session.vehicle
        if before is not None and (
            verdict.vehicle != before or verdict.probability < CERTAIN
        ):
            session.kept = {
                "guess": session.guess,
                "probability": session.probability,
                "reasons": session.reasons,
                "at": now.isoformat(),
            }
        session.guess = verdict.vehicle
        session.probability = verdict.probability
        session.reasons = verdict.reasons
        if session.vehicle != before:
            self.revision += 1

    def _listen(self, now: datetime) -> None:
        """Remember what every car last said and when it changed its mind.

        Only a change is news: "charging" after "not plugged". The same word again,
        or the first word after a silence, may be days old. After a silence we
        assume the change happened when we last heard the car.
        """
        for entity_id in self._spoken:
            state = self.hass.states.get(entity_id)
            usable, known = _usable(state), self.words.get(entity_id)
            if usable is None:
                if known and not known["gone"]:
                    known["gone"] = (state.last_changed if state else now).isoformat()
                continue
            word = _word(usable)
            plug = (word in PLUGGED_WORDS) or (False if word in UNPLUGGED_WORDS else None)
            charge = word in CHARGING_WORDS
            if known is None:
                self.words[entity_id] = {
                    "plug": plug, "plug_at": None,
                    "charge": charge, "charge_at": None, "gone": None,
                }
                continue
            at = known["gone"] or usable.last_changed.isoformat()
            if plug is not None and plug != known["plug"]:
                if known["plug"] is not None:
                    known["plug_at"] = at
                    if not plug:
                        known["plug_off"] = at
                known["plug"] = plug
            if charge != known["charge"]:
                known["charge"], known["charge_at"] = charge, at
                if not charge:
                    known["charge_off"] = at
            if self.hass.data[DOMAIN][SETTLED]:
                known["gone"] = None

    def _news(self, session: Session, vehicle: str, key: str, kind: str) -> tuple:
        """What a car says and whether it said so during this session."""
        entity_id = self.candidates[vehicle].data.get(key)
        known = self.words.get(entity_id or "")
        if not known:
            return None, False
        since, at = session.news_since or session.start, known[f"{kind}_at"]
        fresh = at is not None and at >= since
        # A slow cloud may be talking about the stay before, if that was this car or
        # nobody knows. Unless the car clearly said in between that it was over.
        before = self._before(session)
        if fresh and known[kind] and before and before.vehicle in (None, vehicle):
            over = known.get(f"{kind}_off")
            fresh = (
                before.until is None
                or datetime.fromisoformat(at) >= before.until + LAST_WORD
                or (over is not None and over >= before.start)
            )
        return known[kind], fresh

    def _before(self, session: Session) -> Session | None:
        """The session before, if it delivered anything."""
        index = self.sessions.index(session)
        before = self.sessions[index - 1] if index else None
        return before if before and before.energy_kwh >= EMPTY_KWH else None

    def _battery(self, vehicle: str) -> float | None:
        """Battery level. Zero is what sensors show when they know nothing."""
        soc = self._number(self.candidates[vehicle].data.get(CONF_SOC))
        return soc if soc is not None and 0 < soc <= 100 else None

    def _rise(self, vehicle: str, session: Session, now: datetime) -> float | None:
        """How much the battery rose thanks to this session."""
        if (soc := self._battery(vehicle)) is None:
            return None
        kwh, known = session.energy_kwh, session.soc_end.get(vehicle)
        if vehicle not in session.soc_start or soc < session.soc_start[vehicle]:
            session.soc_start[vehicle] = session.soc_end[vehicle] = soc
            session.soc_kwh[vehicle] = [kwh, kwh]
        elif soc != known:
            if soc > (known or 0) and self._from_before(vehicle, session, soc, now):
                session.soc_start[vehicle] = soc
                session.soc_kwh[vehicle] = [kwh, kwh]
            session.soc_end[vehicle] = soc
            session.soc_kwh[vehicle] = [session.soc_kwh.get(vehicle, [0])[0], kwh]
        return soc - session.soc_start[vehicle]

    def _from_before(
        self, vehicle: str, session: Session, soc: float, now: datetime
    ) -> bool:
        """Whether the car may be telling late about an earlier session."""
        # Such late news often come in several steps.
        if (last := self._late.get(vehicle)) and now - last < LATE_STEPS:
            return True
        level = self.levels.get(vehicle)
        if not level or level["last"] >= soc:
            return False
        heard = datetime.fromisoformat(level["heard"])
        if heard >= session.begin or not any(
            s is not session
            and not s.imported
            and s.energy_kwh >= EMPTY_KWH
            and s.until
            and s.until >= heard
            and s.vehicle in (None, vehicle)
            for s in self.sessions
        ):
            return False
        self._late[vehicle] = now
        return True

    def _clues(
        self, vehicle: str, session: Session, charging: bool, now: datetime
    ) -> Clues:
        data = self.candidates[vehicle].data
        plugged, fresh = self._news(session, vehicle, CONF_CAR_PLUG, "plug")
        stale = plugged is False and not fresh
        if not fresh:
            plugged = None
        now_charging, fresh = self._news(session, vehicle, CONF_CAR_CHARGING, "charge")
        if now_charging and fresh and charging and vehicle not in session.charged:
            session.charged.append(vehicle)
        home = self._at_home(data.get(CONF_TRACKER))
        if plugged is False or home is False:
            if vehicle in session.charged:
                session.charged.remove(vehicle)
            if vehicle not in session.denied:
                session.denied.append(vehicle)
        elif plugged and vehicle in session.denied:
            session.denied.remove(vehicle)
        rise = self._rise(vehicle, session, now)
        first, latest = session.soc_kwh.get(vehicle, [0.0, 0.0])

        def hints(key: str) -> int:
            return sum(
                _word(s) in ("on", "home", "true")
                for e in data.get(key) or []
                if e not in self._own
                if (s := _usable(self.hass.states.get(e)))
            )

        return Clues(
            plugged=plugged,
            charging=vehicle in session.charged,
            home=home,
            stale_denial=stale,
            soc_delta=rise,
            soc_energy=latest - first,
            capacity_kwh=data.get(CONF_CAPACITY),
            max_kw=data.get(CONF_MAX_KW),
            hints_for=hints(CONF_HINTS_FOR),
            hints_against=hints(CONF_HINTS_AGAINST),
        )

    def _at_home(self, entity_id: str | None) -> bool | None:
        """Also true in a small zone within home, like a carport."""
        state = _usable(self.hass.states.get(entity_id)) if entity_id else None
        if state is None:
            return None
        if state.state == STATE_HOME:
            return True
        config, attrs = self.hass.config, state.attributes
        where = attrs.get(ATTR_LATITUDE), attrs.get(ATTR_LONGITUDE)
        if not all(isinstance(v, (int, float)) and isfinite(v) for v in where):
            return False  # trackers without coordinates only know home and away
        meters = distance(config.latitude, config.longitude, *where)
        return meters is not None and meters <= max(config.radius, 100)

    def _habits(self, current: Session) -> dict[str, Habit]:
        """Learn from sessions the user confirmed, never from own guesses."""
        habits = {}
        for vehicle in self.candidates:
            peaks = [
                s.peak_kw
                for s in self.sessions
                if s is not current and s.answer == vehicle and s.peak_kw >= 1
            ][-10:]
            if peaks:
                habits[vehicle] = Habit(len(peaks), median(peaks))
        return habits

    # ------------------------------------------------------------ sleeping batteries

    def _follow_batteries(self, now: datetime) -> None:
        """Notice when a car reports a higher battery level, maybe days later."""
        for vehicle, sub in self.candidates.items():
            entity_id = sub.data.get(CONF_SOC)
            if (soc := self._battery(vehicle)) is None:
                continue
            level = self.levels.get(vehicle)
            if level is None or level.get("entity") != entity_id:
                self.levels[vehicle] = self._level(entity_id, soc, now)
                continue
            level.setdefault("heard", level["since"])
            if soc == level["last"]:
                continue
            if soc < level["last"]:
                self.levels[vehicle] = self._level(entity_id, soc, now)
                continue
            rose = level.get("rose")
            if rose and now - datetime.fromisoformat(rose) > RISE_PAUSE:
                level = self._level(entity_id, level["last"], now)
                level["since"] = rose
                rose = None
            level["rose"], level["last"] = rose or now.isoformat(), soc
            level["heard"] = now.isoformat()
            self.levels[vehicle] = level
            if self._explain(vehicle, level, now):
                self.levels[vehicle] = self._level(entity_id, soc, now)

    @staticmethod
    def _level(entity_id: str | None, soc: float, now: datetime) -> dict[str, Any]:
        at = now.isoformat()
        return {"entity": entity_id, "base": soc, "last": soc, "since": at,
                "heard": at, "rose": None}

    def _explain(self, vehicle: str, level: dict[str, Any], now: datetime) -> bool:
        """Find the one session that explains a rise. Each rise counts only once."""
        rise, since = level["last"] - level["base"], datetime.fromisoformat(level["since"])
        span = [
            s
            for s in self.sessions
            if not s.imported
            and s.begin <= now
            and (s.until or now) >= max(since, now - LATE_SOC)
            and s.energy_kwh >= EMPTY_KWH
        ]
        if any(s.vehicle == vehicle for s in span):
            return True
        data = self.candidates[vehicle].data
        capacity, max_kw = data.get(CONF_CAPACITY), data.get(CONF_MAX_KW)
        matching = [
            s
            for s in span
            if s.end is not None
            and s.vehicle is None
            and vehicle in s.soc_start
            and fits(rise, capacity, s.energy_kwh)
            and possible(capacity, max_kw, s.energy_kwh, s.peak_kw)
        ]
        if len(matching) != 1:
            return False
        session = matching[0]
        session.guess, session.probability = vehicle, 0.95
        why = ["battery_fits"]
        if vehicle in session.denied:
            # It said it was away. Sleeping cars err, but then the user decides.
            session.probability = SUGGESTION
            why = [r for r in session.reasons.get(vehicle, []) if r not in why] + why
        session.reasons = {**session.reasons, vehicle: why}
        session.soc_start[vehicle] = level["base"]
        session.soc_end[vehicle] = level["last"]
        if self.active:
            self.active.soc_start[vehicle] = level["last"]
        self.revision += 1
        return True

    # --------------------------------------------------------------------- signals

    def _fire(self, event: str, session: Session) -> None:
        self.hass.bus.async_fire(event, self.details(session))

    def _announce(self) -> None:
        """Tell the charging logic about news, each piece of news only once."""
        for session in self.sessions:
            if session.imported or session.vehicle in (None, session.told):
                continue
            session.told = session.vehicle
            self.revision += 1
            self._fire(
                EVENT_ASSIGNED if session.finished else EVENT_IDENTIFIED, session
            )
        if (question := self.question) and not question.asked:
            question.asked = True
            self.revision += 1
            self._fire(EVENT_QUESTION, question)

    # --------------------------------------------------------------------- reading

    def _number(self, entity_id: str | None) -> float | None:
        state = _usable(self.hass.states.get(entity_id)) if entity_id else None
        try:
            value = float(state.state) if state else None
        except ValueError:
            return None
        return value if value is not None and isfinite(value) else None

    def _unit(self, entity_id: str) -> str | None:
        state = self.hass.states.get(entity_id)
        return state.attributes.get(ATTR_UNIT_OF_MEASUREMENT) if state else None

    def _convert(self, key: str, converter: Any, unit: str) -> float | None:
        """Without a unit a number means nothing, some appear late after a start."""
        entity_id = self.entry.data[key]
        value, own = self._number(entity_id), self._unit(entity_id)
        if value is None or own is None:
            return None
        try:
            return converter.convert(value, own, unit)
        except HomeAssistantError, TypeError:
            return None

    def _power(self) -> float | None:
        return self._convert(CONF_POWER, PowerConverter, UnitOfPower.KILO_WATT)

    def _energy(self) -> float | None:
        return self._convert(CONF_ENERGY, EnergyConverter, UnitOfEnergy.KILO_WATT_HOUR)

    def _price(self) -> float | None:
        """Price per kWh in the main currency."""
        entity_id = self.entry.data.get(CONF_PRICE)
        if (value := self._number(entity_id)) is None or entity_id is None:
            return None
        unit = str(self._unit(entity_id) or "").lower()
        if unit.startswith(("ct", "cent", "¢")):
            value /= 100
        return value / 1000 if unit.endswith("/mwh") else value


__all__ = ["GUEST", "CarSpotterConfigEntry", "Manager", "Session", "guard_start"]
