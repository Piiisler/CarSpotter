"""Import from hourly statistics. Shapes as seen in reality, numbers invented."""
import time

from custom_components.carspotter.history import assign, async_import, blocks, rises
from custom_components.carspotter.manager import Session

H = 3600
SIZE = {"big": 80, "small": 40}


def energy(*pairs): return [{"start": h * H, "change": k} for h, k in pairs]


def soc(levels, until=200):
    """levels: {hour: value from then on}"""
    out, now = [], None
    for h in range(until):
        new = levels.get(h, now); old = now if now is not None else new
        if new is not None: out.append({"start": h * H, "min": min(old, new), "max": max(old, new)})
        now = new
    return out


def owners(e, **levels): return [s.vehicle for s in assign(blocks(e), {v: soc(x) for v, x in levels.items()}, SIZE)]


def test_blocks_split_on_idle_hour_and_estimate_edges():
    b = blocks(energy((10, 5.5), (11, 11), (12, 2.75), (13, 0.0), (14, 4)), [{"start": 10 * H, "change": 1.1}, {"start": 11 * H, "change": 2.2}])
    assert [round(x.kwh, 2) for x in b] == [19.25, 4]
    assert b[0].start == 10.5 * H and b[0].end == 12.25 * H and round(b[0].cost, 1) == 3.3 and b[1].cost is None


def test_big_car_reports_two_days_late_small_car_at_once():
    e = blocks(energy((30, 11), (31, 11), (32, 11), (33, 7)) + energy((100, 10), (101, 10), (102, 3)))
    s = assign(e, {"big": soc({0: 45, 85: 85}), "small": soc({0: 35, 102: 85, 150: 60})}, SIZE)
    assert [x.vehicle for x in s] == ["big", "small"]
    assert s[0].soc_start["big"] == 45 and s[0].soc_end["big"] == 85 and "battery_fits" in s[0].reasons["big"]


def test_what_does_not_fit_stays_open():
    e = energy((30, 11), (31, 11))
    assert owners(e, big={0: 64}, small={0: 90}) == [None]
    assert owners(e, big={0: 64}) == [None]  # the only car, but no sign of it
    assert owners(e, big={0: 64, 40: 50, 60: 90}) == [None]  # driven, then charged elsewhere
    # two cars after each other without an idle hour: 11 kWh each, neither explains 22
    assert owners(e, big={0: 40, 30: 51}, small={0: 20, 31: 55}) == [None]


def test_one_late_rise_explains_one_block():
    e = energy((30, 11), (50, 11))
    assert owners(e, big={0: 40, 60: 51}) == [None, None]
    assert owners(energy((30, 11), (50, 33)), big={0: 40, 60: 51}) == ["big", None]


def test_rise_in_steps_is_one_rise():
    assert [(r.low, r.high) for r in rises(soc({0: 40, 60: 45, 61: 50, 80: 30, 90: 60}))] == [(40, 50), (30, 60)]


def test_years_of_data_are_quick():
    rows = energy(*((h, 8 if h % 48 < 4 else 0) for h in range(24 * 1500)))
    levels = [{"start": h * H, "min": 40 + h % 48, "max": 41 + h % 48} for h in range(24 * 1500)]
    start = time.perf_counter(); assign(blocks(rows), {"big": levels, "small": levels}, SIZE)
    assert time.perf_counter() - start < 2


async def test_import_again_loses_nothing(hass, entry):
    def s(day, vehicle=None, **more): return Session(start=f"2026-0{day}-01T10:00:00+00:00", end=f"2026-0{day}-01T12:00:00+00:00", energy_kwh=9, imported=True, finished=True, guess=vehicle, probability=0.95 if vehicle else 0, **more)
    m = entry.runtime_data
    m.replace_imported([s(1, "A"), s(2), s(3)]); m.answer("B", s(2).start)
    m.replace_imported([s(2), s(3, "A")])  # a shorter period
    assert [x.vehicle for x in m.sessions] == ["A", "B", "A"]
    m.replace_imported([]); assert len(m.sessions) == 3


async def test_import_with_empty_statistics(hass, entry):
    assert await async_import(hass, entry.runtime_data, 30) == 0
