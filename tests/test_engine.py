"""The decision itself. Names are invented, the patterns come from real wallboxes."""
from custom_components.carspotter.engine import GUEST, Clues, Habit, Wallbox, decide, fits

BOX = Wallbox(charging=True, energy_kwh=3, peak_kw=11)


def sure(box, clues, habits=None):
    v = decide(box, clues, habits or {})
    return v.vehicle if v.probability >= 0.85 else None


def test_own_sign_makes_certain():
    assert sure(BOX, {"a": Clues(plugged=True), "b": Clues()}) == "a"
    assert sure(BOX, {"a": Clues(charging=True), "b": Clues()}) == "a"
    assert sure(BOX, {"a": Clues(hints_for=1), "b": Clues()}) == "a"
    assert sure(Wallbox(True, 10, 11), {"a": Clues(soc_delta=10, capacity_kwh=80), "b": Clues()}) == "a"


def test_exclusion_is_a_suggestion_but_never_proof():
    v = decide(BOX, {"a": Clues(plugged=False), "b": Clues()}, {})
    assert v.vehicle == "b" and 0.5 < v.probability <= 0.8
    assert sure(BOX, {"a": Clues(plugged=False), "b": Clues(home=False), "c": Clues()}) is None
    assert sure(BOX, {"only": Clues()}) is None
    assert sure(BOX, {"a": Clues(home=False), "b": Clues(home=False)}) is None  # maybe a guest


def test_charging_somewhere_else():
    away = Clues(plugged=True, charging=True, home=False, soc_delta=20)
    assert sure(BOX, {"a": away, "b": Clues()}) != "a"
    assert sure(Wallbox(True, 6, 11), {"a": away, "b": Clues(plugged=True)}) == "b"


def test_two_cars_claim_the_cable():
    assert sure(BOX, {"a": Clues(plugged=True), "b": Clues(plugged=True)}) is None


def test_power_alone_never_decides():
    habits = {"big": Habit(9, 10.8), "small": Habit(6, 9.8)}
    silent = {"big": Clues(), "small": Clues()}
    v = decide(Wallbox(True, 2, 10.8), silent, habits)
    assert v.vehicle == "big" and v.probability <= 0.8
    # a new car nobody knows yet must not lose against the well known ones
    v = decide(Wallbox(True, 2, 10.8), {**silent, "new": Clues()}, habits)
    assert max(v.all.values()) - v.all["new"] < 0.01
    # solar charging throttles the big car to the power of a small one
    assert sure(Wallbox(True, 5, 7.2), silent, {"big": Habit(3, 11.0), "small": Habit(3, 7.2)}) is None


def test_impossible_rise_is_old_news():
    clues = {"big": Clues(soc_delta=40, capacity_kwh=80), "small": Clues(capacity_kwh=40)}
    assert sure(Wallbox(True, 1.5, 11), clues) is None


def test_physics():
    clues = {"big": Clues(capacity_kwh=80), "small": Clues(plugged=True, capacity_kwh=40)}
    assert sure(Wallbox(True, 60, 11), clues) is None
    v = decide(BOX, {"slow": Clues(plugged=True, max_kw=7.4), "b": Clues()}, {})
    assert v.vehicle == "b" and v.probability <= 0.8


def test_battery_rise_must_match_the_energy():
    # charging losses differ, small batteries balance for a while at 100 %
    for rise, size, kwh in ((50, 80, 45), (25, 80, 21), (12, 80, 10.5), (60, 40, 27), (20, 40, 8.6), (35, 40, 15.5), (10, 40, 4.2)):
        assert fits(rise, size, kwh), (rise, size, kwh)
    for rise, size, kwh in ((1, 80, 1.5), (10, 80, 20), (50, 80, 1.5), (50, 80, 25), (None, 80, 5), (10, None, 5)):
        assert not fits(rise, size, kwh), (rise, size, kwh)
