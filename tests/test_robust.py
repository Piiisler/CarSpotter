"""Nothing the house throws at us may stop the integration."""
from datetime import timedelta

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.carspotter.engine import Clues, Wallbox, decide

from .helpers import E, P, W, SEL, answer, box, car, charge, status, val, wait


def last(entry): return entry.runtime_data.last


@pytest.mark.parametrize("silent", range(0, 9))
def test_many_silent_cars_do_not_outvote_a_sign(silent):
    others = {f"B{i}": Clues() for i in range(silent)}
    for sign in ({"plugged": True}, {"charging": True}, {"hints_for": 1}, {"soc_delta": 20, "capacity_kwh": 50, "soc_energy": 11}):
        assert decide(Wallbox(True, 11, 11), {"A": Clues(**sign), **others}, {}).probability >= 0.85


def test_an_objection_forbids_certainty():
    for against in ({"home": False}, {"plugged": False}, {"hints_against": 1, "plugged": True, "charging": True}):
        assert decide(Wallbox(True, 3, 11), {"A": Clues(**{"hints_for": 1, **against})}, {}).probability <= 0.8


async def test_odd_states(hass, entry):
    await car(hass, entry, soc_entity="sensor.a_soc", car_plug_entity="sensor.a_status", car_charging_entity="sensor.a_status", tracker_entity="device_tracker.a", capacity_kwh=80, hints_for=["binary_sensor.gone"])
    box(hass, "on", 11, 101); inf, nan = float("inf"), float("nan")
    for where in ((None, None), ("48", "9"), (nan, 1.0), (inf, 1.0), (999.0, 999.0)):
        hass.states.async_set("device_tracker.a", "x", {"latitude": where[0], "longitude": where[1]})
    for entity in (E, W, "sensor.price"):
        for value, unit in (("abc", "kWh"), ("5", "bananas"), ("5", None), ("5", 7), ("5", [1]), ("1e400", "kWh"), ("-5", "kWh")):
            hass.states.async_set(entity, value, {"unit_of_measurement": unit}); await hass.async_block_till_done()
    for value in ("", "50 %", "-1", "101", "None", "x" * 255):
        hass.states.async_set("sensor.a_soc", value); status(hass, value); await hass.async_block_till_done()


async def test_own_entity_as_hint_does_not_loop(hass, entry, freezer):
    await car(hass, entry, hints_for=[val(hass, "needs_answer").entity_id]); box(hass, "on"); box(hass, kw=11); box(hass, kwh=105)
    await wait(hass, freezer, minutes=11); assert val(hass, "needs_answer").state == "on" and last(entry).vehicle is None


@pytest.mark.parametrize("broken", [{"probability": None}, {"cost": "x"}, {"soc_kwh": None}, {"soc_start": 5}, {"start": "2026-12-28T10:00:00"}, {"kept": {}}, {"reasons": None}, {"peak_kw": "a"}, {"news_since": 5}])
async def test_broken_session_in_the_store(hass, entry, hass_storage, broken):
    key = f"carspotter.{entry.entry_id}"; await hass.config_entries.async_unload(entry.entry_id)
    hass_storage[key] = {"version": 1, "minor_version": 1, "key": key, "data": {"sessions": [{"start": (dt_util.utcnow() - timedelta(hours=2)).isoformat(), "energy_kwh": 3.0, **broken}]}}
    box(hass, "on", 11, 105); assert await hass.config_entries.async_setup(entry.entry_id); box(hass, "off"); await hass.async_block_till_done()


@pytest.mark.parametrize("data", [{"sessions": None}, {"sessions": [5, None]}, {"levels": {"A": {"last": 5}}}, {"words": {"sensor.a_status": {}}}, {"words": 7}, {"seen": "x"}, {"meter": {"entity": E, "value": "x", "at": "y"}}])
async def test_broken_store(hass, entry, hass_storage, data):
    key = f"carspotter.{entry.entry_id}"; await hass.config_entries.async_unload(entry.entry_id)
    hass_storage[key] = {"version": 1, "minor_version": 1, "key": key, "data": data}
    assert await hass.config_entries.async_setup(entry.entry_id); box(hass, "on", 11, 105); await hass.async_block_till_done()


async def test_renamed_wallbox_raises_an_issue(hass, entry, freezer):
    issue = ("carspotter", f"missing_{entry.entry_id}"); hass.states.async_remove(E); await wait(hass, freezer, minutes=2)
    assert issue in ir.async_get(hass).issues
    box(hass, kwh=100); await wait(hass, freezer, minutes=2); assert issue not in ir.async_get(hass).issues


async def test_blinking_plug_keeps_the_session(hass, entry, freezer):
    await wait(hass, freezer, hours=1); box(hass, "on"); status(hass, "charging"); box(hass, kw=11); box(hass, kwh=105); await hass.async_block_till_done()
    box(hass, "off"); await wait(hass, freezer, seconds=2); box(hass, "on"); await wait(hass, freezer, minutes=30); box(hass, kwh=112); await hass.async_block_till_done()
    assert len(entry.runtime_data.sessions) == 1 and last(entry).vehicle == "A" and last(entry).energy_kwh == 12


async def test_question_after_a_long_stay(hass, entry, freezer):
    asked = async_capture_events(hass, "carspotter_question"); await wait(hass, freezer, hours=1); box(hass, "on", 0); await wait(hass, freezer, days=8)
    box(hass, kw=11); box(hass, kwh=120); await wait(hass, freezer, hours=2); box(hass, "off", 0); await wait(hass, freezer, seconds=30)
    assert len(asked) == 1


async def test_late_word_about_a_known_stay(hass, entry, freezer):
    """A was confirmed and left. A minute after B plugged in, A's cloud says "charging"."""
    await wait(hass, freezer, hours=1); box(hass, "on"); box(hass, kw=11); box(hass, kwh=102); await wait(hass, freezer, minutes=11); await answer(hass, "Alpha")
    box(hass, "off", 0); await wait(hass, freezer, seconds=30); box(hass, "on", 11); await wait(hass, freezer, seconds=60)
    status(hass, "charging"); box(hass, kwh=104); await wait(hass, freezer, seconds=30)
    assert len(entry.runtime_data.sessions) == 2 and last(entry).vehicle is None


@pytest.mark.parametrize("first", ["energy", "plug"])
async def test_charged_while_ha_was_down(hass, entry, freezer, first):
    await hass.config_entries.async_unload(entry.entry_id); hass.data["carspotter"].pop("settled"); hass.set_state(CoreState.not_running)
    for entity in (P, W, E): hass.states.async_remove(entity)
    freezer.tick(3600); await hass.config_entries.async_setup(entry.entry_id); await hass.async_block_till_done()
    for step in (("energy", "plug") if first == "energy" else ("plug", "energy")):
        box(hass, kwh=110) if step == "energy" else box(hass, "on", 11)
        await hass.async_block_till_done()
    hass.set_state(CoreState.running); hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED); await wait(hass, freezer, seconds=130)
    assert last(entry).energy_kwh == 10


async def test_sensors_write_little_and_ignore_imports(hass, entry, freezer):
    from custom_components.carspotter.manager import Session
    rows = []; hass.bus.async_listen("state_changed", lambda e: rows.append(e.data["entity_id"]))
    box(hass, "on"); status(hass, "charging"); box(hass, kw=11); await hass.async_block_till_done(); rows.clear()
    for i in range(1, 301): box(hass, kwh=round(100 + i * 0.0076, 4))
    await hass.async_block_till_done()
    assert len([r for r in rows if r not in (E, W, P)]) < 130
    now = dt_util.utcnow(); before = val(hass, "A_energy").state
    entry.runtime_data.replace_imported([Session(start=(now - timedelta(days=5)).isoformat(), end=(now - timedelta(days=5, hours=-3)).isoformat(), energy_kwh=30, imported=True, finished=True, guess="A", probability=0.95)])
    await hass.async_block_till_done(); assert val(hass, "A_energy").state == before


async def test_unplugged_while_home_assistant_was_restarting(hass, entry, freezer):
    """The car says so at once, the wallbox is only believed minutes later. The verdict must survive."""
    box(hass, "on"); status(hass, "charging"); box(hass, kw=11); await wait(hass, freezer, minutes=5); box(hass, kwh=106); await wait(hass, freezer, seconds=30)
    assert entry.runtime_data.active.vehicle == "A"
    await hass.config_entries.async_unload(entry.entry_id); hass.data["carspotter"].pop("settled"); hass.set_state(CoreState.not_running)
    freezer.tick(60); box(hass, "off", kw=0); status(hass, "not_plugged"); await hass.config_entries.async_setup(entry.entry_id); await wait(hass, freezer, seconds=100)
    hass.set_state(CoreState.running); hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED); await hass.async_block_till_done()
    for _ in range(3): await wait(hass, freezer, seconds=61)
    session = entry.runtime_data.last; assert session.end and session.vehicle == "A" and round(session.energy_kwh) == 6
