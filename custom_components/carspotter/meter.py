"""Read counters that may stumble: glitches, resets, new devices, long gaps."""

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import Any, Self

# More than this cannot happen between two readings, even after a night offline.
MAX_KW = 50
JUMP, JUMP_AFTER_HOURS = 50, 100
# Slower than any home wallbox: a bigger step back up is the old counter.
HOME_KW = 22
CONFIRM = timedelta(seconds=60)
LONG_DIP = timedelta(hours=1)
SAME = 0.2


@dataclass
class Meter:
    """A counter and its last trustworthy reading."""

    entity: str
    value: float
    at: str
    low: float | None = None  # possible restart from zero, waiting for proof
    low_at: str | None = None
    old: float | None = None  # reading before the last restart or jump ...
    extra: float = 0.0  # ... and what was booked since, in case it was a mistake

    @classmethod
    def load(cls, data: Any) -> Self | None:
        """Tolerant loading: a broken entry simply starts afresh."""
        try:
            meter = cls(**data)
            datetime.fromisoformat(meter.at)
            float(meter.value)
            return meter
        except KeyError, TypeError, ValueError:
            return None

    def dump(self) -> dict:
        """Data for the store."""
        return asdict(self)

    def _take(self, value: float, now: datetime, added: float = 0.0) -> float:
        self.value, self.at, self.low, self.low_at = value, now.isoformat(), None, None
        self.extra += added
        return added

    def _restart(self, value: float, now: datetime, added: float = 0.0) -> float:
        """Go on from another reading, but remember the one before."""
        self.old, self.extra = self.value, 0.0
        return self._take(value, now, added)

    def _is_back(self, value: float, hours: float) -> bool:
        """Whether the counter shows its old reading again after a mistake."""
        if self.old is None or abs(value - self.value) <= max(1, abs(self.old) / 2):
            return False
        if abs(value - self.old) <= SAME:
            return True
        faster_than_possible = value - self.value > HOME_KW * hours + 1
        return self.value < self.old < value and faster_than_possible

    def read(self, value: float, now: datetime, *, may_fall: bool = False) -> float:
        """Return what was added since the last trustworthy reading."""
        hours = (now - datetime.fromisoformat(self.at)).total_seconds() / 3600
        added = value - self.value
        if self.old is not None and self._is_back(value, hours):
            added = value - self.old - self.extra
            self.old = None
            return self._take(value, now, added if may_fall else max(0.0, added))
        # A cost meter shrinks a little with negative prices and may be below zero.
        zero = abs(value) < 0.005 and abs(self.value) > 0.05
        if may_fall and not zero and abs(added) <= 1:
            return self._take(value, now, added)
        if added >= 0 and not (may_fall and zero):
            allowed = MAX_KW * max(hours, 0) + (JUMP_AFTER_HOURS if hours > 1 else JUMP)
            if added <= allowed:
                return self._take(value, now, added)
            return self._restart(value, now)
        if self.low is None or value < self.low:
            self.low, self.low_at = value, now.isoformat()
            return 0.0
        waited = now - datetime.fromisoformat(self.low_at or now.isoformat())
        from_zero = abs(self.low) <= 0.02 * abs(self.value) and value > self.low
        if value >= self.value / 2 and (not from_zero or value >= 0.98 * self.value):
            # Noise. Only if it stays that way the meter was really corrected.
            if waited >= LONG_DIP:
                self._restart(value, now)
            return 0.0
        if value > self.low or waited >= CONFIRM:
            return self.confirm(now, value)
        return 0.0

    def confirm(self, now: datetime, value: float | None = None) -> float:
        """The counter really restarted: everything since zero is new."""
        if self.low is None or (self.value > 0 and self.low >= self.value / 2):
            return 0.0
        value = self.low if value is None else value
        added = value if value <= JUMP_AFTER_HOURS else value - self.low
        return self._restart(value, now, max(0.0, added))
