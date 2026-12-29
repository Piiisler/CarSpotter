"""Decide which vehicle is charging. Pure Python, knows nothing about Home Assistant.

Every clue adds or subtracts points. The points of all candidates are then turned
into probabilities that add up to 100 % (a softmax, the same idea as betting odds).

One rule stands above all points: a car is only certain if it gave a sign of its own
during this session. That the other cars do not match is a suggestion, never proof,
because sleeping cars keep telling old news for days.
"""

from dataclasses import dataclass, field
from math import exp

GUEST = "guest"
GUEST_POINTS = -2.5
# Clues that speak for a car by themselves, not just against the others.
POSITIVE = {"plugged", "charging", "battery_rises", "battery_fits", "own_hint"}
# Highest probability without such a clue. Must stay below the certainty limit.
SUGGESTION = 0.8
# Clues that forbid certainty, whatever else speaks for the car.
OBJECTIONS = {"away", "not_plugged", "own_hint_against"}
# Silent cars prove nothing, so ten of them must not outvote a car with a sign.
SILENT_WEIGHT = 1.5

# Cable, charger and battery care: the wallbox counts more than the battery gains.
LOSS_MIN, LOSS_MAX = 0.95, 1.35


@dataclass(frozen=True, slots=True)
class Clues:
    """What we know about one vehicle right now."""

    plugged: bool | None = None  # only if reported during this session
    charging: bool = False  # reported charging while the wallbox did
    home: bool | None = None
    stale_denial: bool = False  # says "not plugged", but did so before already
    soc_delta: float | None = None  # battery change since plug-in, percent points
    soc_energy: float | None = None  # kWh delivered when the battery said so
    capacity_kwh: float | None = None  # usable battery size
    max_kw: float | None = None  # highest power the car can draw
    hints_for: int = 0  # own helpers that speak for this car
    hints_against: int = 0


@dataclass(frozen=True, slots=True)
class Habit:
    """What earlier, confirmed sessions taught us about one vehicle."""

    sessions: int = 0
    peak_kw: float | None = None


@dataclass(frozen=True, slots=True)
class Wallbox:
    """What the wallbox itself reports for the running session."""

    charging: bool = False
    energy_kwh: float = 0.0
    peak_kw: float = 0.0


@dataclass(frozen=True, slots=True)
class Verdict:
    """Result: best candidate, its probability, all probabilities, reasons."""

    vehicle: str
    probability: float
    all: dict[str, float] = field(default_factory=dict)
    reasons: dict[str, list[str]] = field(default_factory=dict)


def fits(rise: float | None, capacity_kwh: float | None, energy_kwh: float) -> bool:
    """Whether a battery rise explains the energy the wallbox delivered."""
    if not rise or not capacity_kwh or rise < 3 or energy_kwh < 2:
        return False
    # Displays show full percent, so the real rise may be one point off.
    low = (rise - 1) / 100 * capacity_kwh * LOSS_MIN
    high = (rise + 1) / 100 * capacity_kwh * LOSS_MAX + 0.5
    return low <= energy_kwh <= high


def possible(
    capacity_kwh: float | None, max_kw: float | None, energy_kwh: float, peak_kw: float
) -> bool:
    """Whether the car could physically have taken this charge."""
    if capacity_kwh and energy_kwh > capacity_kwh * LOSS_MAX:
        return False
    return not (max_kw and peak_kw > max_kw * 1.15)


def _points(
    box: Wallbox, clues: Clues, habit: Habit | None
) -> tuple[float, list[str]]:
    points, reasons = 0.0, []

    def add(value: float, reason: str) -> None:
        nonlocal points
        points += value
        reasons.append(reason)

    # A car that is somewhere else may well be plugged in and charging: there.
    if clues.home is False:
        add(-3, "away")
    elif clues.plugged is False:
        add(-3, "not_plugged")
    else:
        if clues.plugged:
            add(3, "plugged")
        if clues.charging:
            add(3, "charging")
        rise = clues.soc_delta or 0
        if rise >= 2 and box.energy_kwh >= 1:
            energy = box.energy_kwh if clues.soc_energy is None else clues.soc_energy
            if fits(rise, clues.capacity_kwh, energy):
                add(3, "battery_rises")
            elif not clues.capacity_kwh or rise / 100 * clues.capacity_kwh <= energy:
                add(1.5, "battery_may_rise")
            # Too big a rise is news from an earlier charge, so it says nothing.
        elif clues.soc_delta is not None and rise < 1 and box.energy_kwh >= 5:
            add(-1, "battery_flat")
        if clues.stale_denial and not clues.plugged and not clues.charging:
            add(-1.5, "old_denial")
    if clues.hints_for:
        add(2.5, "own_hint")
    if clues.hints_against:
        add(-2.5, "own_hint_against")
    if clues.capacity_kwh and box.energy_kwh > clues.capacity_kwh * LOSS_MAX:
        add(-10, "too_much_energy")
    if clues.max_kw and box.peak_kw > clues.max_kw * 1.15:
        add(-10, "too_much_power")
    if habit and habit.peak_kw and box.peak_kw >= 1:
        # Two "11 kW" cars differ by less than a tenth, but very reliably.
        deviation = abs(box.peak_kw - habit.peak_kw) / habit.peak_kw
        if deviation <= 0.03:
            add(1.5, "usual_power")
        elif deviation > 0.06:
            add(-1, "unusual_power")
    return points, reasons


def decide(
    box: Wallbox, clues: dict[str, Clues], habits: dict[str, Habit]
) -> Verdict:
    """Weigh all vehicles against each other."""
    points: dict[str, float] = {GUEST: GUEST_POINTS}
    reasons: dict[str, list[str]] = {GUEST: []}
    # The usual power only helps if we know it for every car. Otherwise the cars
    # we know best would win against each new one.
    known = all(v in habits and habits[v].sessions >= 2 for v in clues)
    for vehicle, clue in clues.items():
        habit = habits[vehicle] if known else None
        points[vehicle], reasons[vehicle] = _points(box, clue, habit)
    top = max(points.values())
    weights = {v: exp(p - top) for v, p in points.items()}
    signs = {v for v, why in reasons.items() if POSITIVE.intersection(why)}
    if signs:
        silent = sum(w for v, w in weights.items() if v not in signs)
        scale = min(1.0, SILENT_WEIGHT * exp(-top) / silent)
        weights = {v: w if v in signs else w * scale for v, w in weights.items()}
    total = sum(weights.values())
    shares = {v: w / total for v, w in weights.items()}
    best = max(shares, key=lambda v: shares[v])
    probability = shares[best]
    if best not in signs or OBJECTIONS.intersection(reasons[best]):
        probability = min(probability, SUGGESTION)
    return Verdict(best, probability, shares, reasons)
