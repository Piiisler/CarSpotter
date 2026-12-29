"""Mistakes an independent review once proved. Each must never come back."""
from datetime import datetime, timedelta, UTC
import pytest
from homeassistant.core import CoreState
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import async_capture_events
from custom_components.carspotter.engine import Clues, Wallbox, decide
from custom_components.carspotter.history import assign, blocks
from custom_components.carspotter.manager import Session
from custom_components.carspotter.meter import Meter
from .helpers import E, P, answer, box, call, car, charge, status, val, wait
from .test_history import SIZE, energy, soc, H

STAT = dict(car_plug_entity="sensor.a_status", car_charging_entity="sensor.a_status", soc_entity="sensor.a_soc", capacity_kwh=80)
def last(entry): return entry.runtime_data.last
def why(s): return (s.vehicle, round(s.probability, 2), s.energy_kwh, s.reasons)

# (1) wrong car
async def test_1a_swap_late_status_word(hass, entry, freezer):
    "A: charging. Swap to B. A's slow cloud now delivers the 'completed' from BEFORE the unplugging."
    await wait(hass, freezer, hours=1); box(hass, "on"); status(hass, "charging"); box(hass, kw=11); box(hass, kwh=110); await wait(hass, freezer, minutes=50)
    box(hass, kw=0); box(hass, "off"); await wait(hass, freezer, seconds=14); box(hass, "on"); await wait(hass, freezer, seconds=40)
    status(hass, "completed"); box(hass, kw=11); box(hass, kwh=125); await wait(hass, freezer, seconds=40)
    assert last(entry).vehicle != "A", why(last(entry))
async def test_1b_parked_elsewhere_status_word(hass, entry, freezer):
    "A plugged in at work for hours (no tracker), finishes while B charges at home"
    status(hass, "charging"); await wait(hass, freezer, hours=3); box(hass, "on"); box(hass, kw=11); await wait(hass, freezer, minutes=20)
    status(hass, "completed"); box(hass, kwh=105); await wait(hass, freezer, seconds=5)
    assert last(entry).vehicle != "A", why(last(entry))
async def test_1c_late_rise_of_earlier_session(hass, entry, freezer):
    "A charged 10 kWh in the morning (booked), its battery level arrives while B charges in the evening"
    await car(hass, entry, **STAT); await wait(hass, freezer, hours=1); await charge(hass, freezer, 110, "charging")
    assert last(entry).vehicle == "A"; await wait(hass, freezer, hours=8)
    box(hass, "on"); box(hass, kw=11); box(hass, kwh=119); await wait(hass, freezer, minutes=50)
    hass.states.async_set("sensor.a_soc", 50); await wait(hass, freezer, seconds=5)
    assert last(entry).vehicle != "A", why(last(entry))
def test_1d_tiny_rise_is_no_match():
    "20 kWh delivered, A shows +2 % (1.9 kWh)"
    v = decide(Wallbox(True, 20, 11), {"A": Clues(soc_delta=2, capacity_kwh=80), "B": Clues(capacity_kwh=60)}, {})
    assert v.probability < .85, v
async def test_1d2_tiny_rise_whole_session(hass, entry, freezer):
    "A only has a battery sensor"
    await car(hass, entry, soc_entity="sensor.a_soc", capacity_kwh=80); await wait(hass, freezer, hours=1); box(hass, "on"); box(hass, kw=11); box(hass, kwh=120); await wait(hass, freezer, hours=1)
    hass.states.async_set("sensor.a_soc", 42); await wait(hass, freezer, hours=1); box(hass, kwh=140); box(hass, "off"); await wait(hass, freezer, seconds=30)
    assert last(entry).vehicle != "A", why(last(entry))
async def test_1e_binary_plug_unavailable_at_start(hass, entry, freezer):
    "A's plug sensor is stale 'on', the integration hiccups while B is plugged in"
    hass.states.async_set("binary_sensor.a_plug", "on"); await car(hass, entry, car_plug_entity="binary_sensor.a_plug"); await wait(hass, freezer, hours=5)
    hass.states.async_set("binary_sensor.a_plug", "unavailable"); box(hass, "on"); box(hass, kw=11); await wait(hass, freezer, seconds=40)
    hass.states.async_set("binary_sensor.a_plug", "on"); box(hass, kwh=110); await wait(hass, freezer, seconds=5)
    assert last(entry).vehicle != "A", why(last(entry))
async def test_1f_restart_car_integration_loads_later(hass, entry, freezer):
    "HA restarts, B plugged in meanwhile; A's integration loads after CarSpotter with its old 'charging'"
    from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
    status(hass, "charging"); await wait(hass, freezer, hours=5); await hass.config_entries.async_unload(entry.entry_id)
    hass.states.async_remove("sensor.a_status"); hass.data["carspotter"].pop("settled", None); hass.data["carspotter"].pop("stable_since", None)
    hass.set_state(CoreState.not_running); freezer.tick(60); box(hass, "on"); await hass.config_entries.async_setup(entry.entry_id); await hass.async_block_till_done()
    status(hass, "charging"); await hass.async_block_till_done()
    hass.set_state(CoreState.running); hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED); await hass.async_block_till_done()
    await wait(hass, freezer, seconds=130); box(hass, kw=11); box(hass, kwh=110); await wait(hass, freezer, seconds=5)
    assert last(entry).vehicle != "A", why(last(entry))
async def test_1g_soc_glitch(hass, entry, freezer):
    "A's battery sensor shows 0 for a moment while B charges"
    await car(hass, entry, soc_entity="sensor.a_soc", capacity_kwh=40); box(hass, "on"); box(hass, kw=11); box(hass, kwh=112); await wait(hass, freezer, hours=1)
    hass.states.async_set("sensor.a_soc", 0); await wait(hass, freezer, seconds=5); hass.states.async_set("sensor.a_soc", 40); await wait(hass, freezer, seconds=5)
    assert last(entry).vehicle != "A", why(last(entry))
def test_1h_import_car_drives_away():
    "B plugs in at hour 30 and charges 21 kWh, A leaves in the same hour: 60 -> 40 %"
    s = assign(blocks(energy((30, 11), (31, 10))), {"big": soc({0: 60, 30: 40}), "small": []}, SIZE)
    assert s[0].vehicle is None, (s[0].vehicle, s[0].soc_start, s[0].soc_end)
def test_1i_import_late_rise_during_other_block():
    s = assign(blocks(energy((10, 10.5), (30, 10.5))), {"big": soc({0: 40, 30: 50}), "small": []}, SIZE)
    assert s[1].vehicle is None, [x.vehicle for x in s]

# (2) kWh, cost
async def test_2a_standby_zero(hass, entry, freezer):
    "meter below 100 kWh (new wallbox, monthly meter) says 0 while the box sleeps"
    box(hass, kwh=80); await charge(hass, freezer, 85); box(hass, kwh=0); await wait(hass, freezer, seconds=61); box(hass, "unavailable"); box(hass, "off"); await wait(hass, freezer, hours=3)
    box(hass, "on"); box(hass, kwh=85); box(hass, kwh=86); await wait(hass, freezer, seconds=5)
    assert last(entry).energy_kwh <= 1, last(entry).energy_kwh
def test_2a2_meter_zero_two_minutes():
    t = datetime(2026, 1, 1, tzinfo=UTC); m = Meter("x", 80, t.isoformat()); got = 0
    for s, v in ((10, 0), (75, 0), (130, 80.2)): got += m.read(v, t + timedelta(seconds=s))
    assert got < 1, got
def test_2b_negative_cost_balance():
    "monthly cost meter in a sunny month: 0, -0.3 ... falling 0.10 every 2 minutes"
    t = datetime(2026, 5, 1, tzinfo=UTC); m = Meter("x", -0.3, t.isoformat()); got = 0
    for i in range(1, 11): got += m.read(round(-0.3 - i / 10, 2), t + timedelta(minutes=2 * i), may_fall=True)
    got += m.confirm(t + timedelta(minutes=21)); assert round(got, 2) == -1.0, round(got, 2)
def test_2b2_negative_cost_balance_wobble():
    t = datetime(2026, 5, 1, tzinfo=UTC); m = Meter("x", -5, t.isoformat()); got = 0
    for i, v in enumerate((-5.1, -5.05, -5.15, -5.1)): got += m.read(v, t + timedelta(minutes=2 * i + 2), may_fall=True)
    assert abs(got) < .5, round(got, 2)
async def test_2c_finished_too_early_on_swap(hass, entry, freezer):
    fin = async_capture_events(hass, "carspotter_finished"); box(hass, "on"); box(hass, kw=11); box(hass, kwh=105); await hass.async_block_till_done()
    box(hass, "off"); await wait(hass, freezer, seconds=10); box(hass, "on"); await wait(hass, freezer, seconds=3); box(hass, kwh=106.5); await wait(hass, freezer, seconds=40)
    a = entry.runtime_data.sessions[0]; assert fin[0].data["energy_kwh"] == a.energy_kwh, (fin[0].data["energy_kwh"], a.energy_kwh, len(fin))
async def test_2d_spike_counts_twice(hass, entry, freezer):
    box(hass, "on"); box(hass, kw=11); box(hass, kw=50); hass.states.async_set("sensor.a_soc", 41); box(hass, kw=11); await hass.async_block_till_done()
    assert last(entry).peak_kw < 12, last(entry).peak_kw
def test_2e_session_meter_fast():
    t = datetime(2026, 1, 1, tzinfo=UTC); m = Meter("x", 5, t.isoformat()); got = 0
    for s, v in ((5, 0), (50, 3), (900, 6), (1800, 9)): got += m.read(v, t + timedelta(seconds=s))
    assert got == 9, got
def test_2f_glitch_up_small_meter():
    t = datetime(2026, 1, 1, tzinfo=UTC); m = Meter("x", 60, t.isoformat()); got = 0
    for s, v in ((10, 9999), (20, 60), (40, 60.1), (60, 60.2)): got += m.read(v, t + timedelta(seconds=s))
    assert got < 1, got

# (3) sessions, answers, events
def I(h0, n, a=None):
    t = datetime(2026, 1, 1, tzinfo=UTC); return Session(start=(t + timedelta(hours=h0)).isoformat(), end=(t + timedelta(hours=h0 + n)).isoformat(), energy_kwh=11 * n, imported=True, answer=a)
async def test_3a_window_edge_double(hass, entry):
    m = entry.runtime_data; m.replace_imported([I(10, 4), I(60, 2)]); m.replace_imported([I(12, 2), I(60, 2)])
    assert sum(s.energy_kwh for s in m.sessions) == 66, [(s.start, s.energy_kwh) for s in m.sessions]
async def test_3b_shutdown_flicker(hass, entry, freezer):
    await wait(hass, freezer, hours=1); box(hass, "on"); status(hass, "charging"); box(hass, kw=11); box(hass, kwh=105); await hass.async_block_till_done()
    hass.set_state(CoreState.stopping); box(hass, "off"); await hass.async_block_till_done(); a = entry.runtime_data.active; hass.set_state(CoreState.running)
    assert a is not None
async def test_3c_report_after_finished_dead_meter(hass, entry, freezer):
    "our meter delivers nothing, the user's logic knows the energy and reports it on `finished`"
    fin = async_capture_events(hass, "carspotter_finished"); hass.states.async_set(E, "unavailable"); await wait(hass, freezer, hours=1)
    box(hass, "on"); status(hass, "charging"); box(hass, kw=11); await wait(hass, freezer, hours=1); box(hass, "off"); await wait(hass, freezer, seconds=30)
    assert len(fin) == 1
    r = await call(hass, "report", session=fin[0].data["session"], energy_kwh=10); assert r["energy_kwh"] == 10

async def test_5a_card_previous_session_stale(hass, hass_ws_client, entry, freezer):
    from custom_components.carspotter.api import _snapshot
    m = entry.runtime_data; box(hass, "on"); box(hass, kw=11); box(hass, kwh=105); await hass.async_block_till_done(); box(hass, "off"); await wait(hass, freezer, seconds=10)
    box(hass, "on"); await wait(hass, freezer, seconds=3); rev, kwh = m.revision, m.sessions[0].energy_kwh; box(hass, kwh=106.5); await hass.async_block_till_done()
    assert m.sessions[0].energy_kwh == kwh or m.revision != rev, (kwh, m.sessions[0].energy_kwh, "revision unchanged, so the card is not told")


@pytest.mark.parametrize("seed", range(10))
async def test_4_fuzz(hass, entry, freezer, seed):
    "random states, reloads, reports: nothing may raise, events once, energy never exceeds the meter"
    import random; r = random.Random(seed); await car(hass, entry, **STAT); k = 1000.0; box(hass, kwh=k); m = entry.runtime_data; m.update(); base = k
    ids, fin = (async_capture_events(hass, "carspotter_" + x) for x in ("identified", "finished"))
    for _ in range(150):
        freezer.tick(0.01)
        x = r.random()
        if x < .2: box(hass, r.choice(["on", "on", "off", "unavailable", "unknown"]))
        elif x < .4: status(hass, r.choice(["charging", "completed", "not_plugged", "unavailable", "weird"]))
        elif x < .5: hass.states.async_set("sensor.a_soc", r.choice([40, 41, 50, 90, 0, "unavailable", "nan", "x"]))
        elif x < .7: k += r.random() * 3; box(hass, kwh=round(k, 2))
        elif x < .75: hass.states.async_set(E, r.choice(["unavailable", "nan", "abc"]), {"unit_of_measurement": "kWh"})
        elif x < .8: box(hass, kw=r.choice([0, 3, 11]))
        elif x < .83: assert await hass.config_entries.async_reload(entry.entry_id)
        elif x < .86: entry.runtime_data.answer(r.choice(["A", "B", "guest", None]))
        else: await wait(hass, freezer, seconds=r.choice([1, 15, 21, 600, 7200]))
        entry.runtime_data.update(); await hass.async_block_till_done()
    m = entry.runtime_data; total = sum(s.energy_kwh for s in m.sessions)
    assert -.01 <= total <= k - base + .01, (total, k - base)
    starts = [e.data["session"] for e in fin]; assert len(starts) == len(set(starts)), "finished twice"
    assert len({s.start for s in m.sessions}) == len(m.sessions), "duplicate start"
    assert all(s.begin <= (s.until or s.begin) for s in m.sessions) and sum(s.end is None for s in m.sessions) <= 1


async def test_car_wakes_up_during_restart(hass, entry, freezer):
    """The running session goes on, the car plugs in its news while HA restarts."""
    from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
    await wait(hass, freezer, hours=1); box(hass, "on"); box(hass, kw=11); box(hass, kwh=105); await wait(hass, freezer, minutes=2)
    assert last(entry).vehicle is None
    await hass.config_entries.async_unload(entry.entry_id); hass.data["carspotter"].pop("settled"); hass.set_state(CoreState.not_running); freezer.tick(60)
    status(hass, "charging"); await hass.config_entries.async_setup(entry.entry_id); hass.set_state(CoreState.running); hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await wait(hass, freezer, seconds=130)
    assert last(entry).vehicle == "A" and len(entry.runtime_data.sessions) == 1


async def test_late_news_of_an_unknown_short_stay(hass, entry, freezer):
    """A charged for a moment, B follows, only then A's cloud says "charging"."""
    await wait(hass, freezer, hours=1); await charge(hass, freezer, 101); box(hass, "on"); box(hass, kw=11); await wait(hass, freezer, seconds=30)
    status(hass, "charging"); box(hass, kwh=103); await wait(hass, freezer, seconds=30)
    assert last(entry).vehicle is None


async def test_battery_alone_is_enough_when_it_fits(hass, entry, freezer):
    await car(hass, entry, soc_entity="sensor.a_soc", capacity_kwh=80); await wait(hass, freezer, hours=1); box(hass, "on"); box(hass, kw=11)
    for hour, soc_now in ((1, 50), (2, 60)):
        await wait(hass, freezer, hours=1); box(hass, kwh=100 + 11 * hour); hass.states.async_set("sensor.a_soc", soc_now); await wait(hass, freezer, seconds=5)
        assert last(entry).vehicle == "A", why(last(entry))
    box(hass, kwh=128); await wait(hass, freezer, minutes=40)  # more energy, battery news follow later
    assert last(entry).vehicle == "A", why(last(entry))


async def test_cost_meter_restarts_small(hass):
    t = datetime(2026, 5, 1, tzinfo=UTC); m = Meter("x", 0.8, t.isoformat())
    got = [m.read(v, t + timedelta(minutes=i + 1), may_fall=True) for i, v in enumerate((0.9, 0, 0, 0.2, 0.15, 0.5))]
    assert round(sum(got), 2) == 0.6, got
