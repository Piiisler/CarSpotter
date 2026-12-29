"""The doors for somebody's own charging logic."""
import asyncio
import shutil
from pathlib import Path

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component

from pytest_homeassistant_custom_component.common import async_capture_events

from .helpers import box, call, status, val, wait


async def cap(hass, entry):
    sub = entry.subentries["A"]
    hass.config_entries.async_update_subentry(entry, sub, data={**sub.data, "capacity_kwh": 80, "max_kw": 11}); await hass.async_block_till_done()


async def test_ask_before_charging(hass, entry):
    await cap(hass, entry)
    r = await call(hass, "identify"); assert r["plugged"] is False and r["vehicle"] is None
    box(hass, "on"); hass.states.async_set("sensor.a_status", "charging_error"); await hass.async_block_till_done()
    r = await call(hass, "identify", target_soc=80)
    assert (r["vehicle"], r["certain"], r["soc"], r["max_kw"]) == ("Alpha", True, 40, 11)
    assert r["energy_needed_kwh"] == 35.2  # 40 % of 80 kWh plus losses


async def test_ask_waits_until_certain(hass, entry):
    hass.states.async_set("sensor.a_status", "unknown"); box(hass, "on"); await hass.async_block_till_done()
    task = hass.async_create_task(call(hass, "identify", wait=30))
    await asyncio.sleep(0.05); assert not task.done()
    hass.states.async_set("sensor.a_status", "charging"); box(hass, kw=11)
    r = await asyncio.wait_for(task, 5); assert r["vehicle"] == "Alpha" and r["certain"]


async def test_ask_gives_up_politely(hass, entry):
    hass.states.async_set("sensor.a_status", "unknown"); box(hass, "on"); await hass.async_block_till_done()
    r = await asyncio.wait_for(call(hass, "identify", wait=1), 5)
    assert r["plugged"] and not r["certain"]


async def test_report_after_charging(hass, entry, freezer):
    box(hass, "on"); hass.states.async_set("sensor.a_status", "charging"); box(hass, kw=11); box(hass, kwh=110); await hass.async_block_till_done()
    r = await call(hass, "report", energy_kwh=10.02, cost=1.99)
    assert r["vehicle"] == "Alpha" and r["energy_kwh"] == 10.02 and r["price_per_kwh"] == 0.1986
    assert float(val(hass, "A_cost").state) == 1.99
    r = await call(hass, "report", vehicle="beta"); assert r["vehicle"] == "Beta" and r["confirmed"]
    with pytest.raises(ServiceValidationError): await call(hass, "report", vehicle="Nobody")
    r = await call(hass, "get_sessions"); assert r["count"] == 1 and r["cost"] == 1.99
    assert (await call(hass, "get_sessions", vehicle="Alpha"))["count"] == 0


async def test_late_report_hits_the_right_session(hass, entry, freezer):
    box(hass, "on"); status(hass, "charging"); box(hass, kw=11); box(hass, kwh=110); await hass.async_block_till_done()
    first = (await call(hass, "identify"))["session"]
    box(hass, "off"); await wait(hass, freezer, seconds=30); box(hass, "on"); await hass.async_block_till_done()
    # the report of the old session arrives when the next cable is plugged in already
    r = await call(hass, "report", cost=1.99); assert r["session"] == first
    await wait(hass, freezer, seconds=20); box(hass, kwh=112); await hass.async_block_till_done()
    r = await call(hass, "report", energy_kwh=9.9, session=first); assert r["session"] == first
    assert [s.energy_kwh for s in entry.runtime_data.sessions] == [9.9, 2]
    with pytest.raises(ServiceValidationError): await call(hass, "report", cost=1, session="2020-01-01T00:00:00+00:00")


async def test_nothing_running_nothing_to_report(hass, entry, freezer):
    box(hass, "on"); box(hass, kw=11); box(hass, kwh=110); box(hass, "off"); await wait(hass, freezer, minutes=30)
    r = await call(hass, "report", cost=1); assert r["vehicle"] is None and entry.runtime_data.last.cost == 3


async def test_ask_survives_a_changed_car(hass, entry):
    box(hass, "on"); await hass.async_block_till_done()
    task = hass.async_create_task(call(hass, "identify", wait=30)); await asyncio.sleep(0.05)
    await hass.config_entries.async_reload(entry.entry_id); await asyncio.sleep(0.05); assert not task.done()
    status(hass, "charging"); box(hass, kw=11)
    r = await asyncio.wait_for(task, 5); assert r["vehicle"] == "Alpha" and r["certain"]


async def test_signals_come_once_and_in_order(hass, entry, freezer):
    seen = {n: async_capture_events(hass, f"carspotter_{n}") for n in ("identified", "question", "finished", "assigned")}
    n = lambda: {k: len(v) for k, v in seen.items()}
    box(hass, "on"); hass.states.async_set("sensor.a_status", "charging"); box(hass, kw=11)
    for k in (102, 104, 106): box(hass, kwh=k); await hass.async_block_till_done()
    assert n() == {"identified": 1, "question": 0, "finished": 0, "assigned": 0}
    await hass.config_entries.async_reload(entry.entry_id); await hass.async_block_till_done()
    box(hass, "off"); await hass.async_block_till_done(); assert n()["finished"] == 0  # the meter may still be late
    await wait(hass, freezer, seconds=30)
    assert n() == {"identified": 1, "question": 0, "finished": 1, "assigned": 0}
    assert seen["finished"][0].data["energy_kwh"] == 6 and seen["finished"][0].data["vehicle"] == "Alpha"
    await wait(hass, freezer, hours=1); box(hass, "on"); box(hass, kwh=108); await hass.async_block_till_done(); box(hass, "off"); await wait(hass, freezer, seconds=30)
    assert n() == {"identified": 1, "question": 1, "finished": 2, "assigned": 0}
    entry.runtime_data.answer("B"); await hass.async_block_till_done()
    assert n()["assigned"] == 1 and seen["assigned"][0].data["vehicle"] == "Beta"


async def test_blueprint(hass, entry, freezer):
    target = Path(hass.config.path("blueprints/automation/carspotter")); target.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copy(Path(__file__).parents[1] / "blueprints/automation/carspotter/vor_und_nach_dem_laden.yaml", target)
        fire = lambda name: [{"event": name, "event_data": {"auto": "{{ auto }}", "akku": "{{ akku }}", "kwh": "{{ geladen_kwh }}"}}]
        assert await async_setup_component(hass, "automation", {"automation": {"use_blueprint": {"path": "carspotter/vor_und_nach_dem_laden.yaml", "input": {"vorher": fire("vor"), "nachher": fire("nach")}}}})
        await hass.async_block_till_done()
        before, after = async_capture_events(hass, "vor"), async_capture_events(hass, "nach")
        box(hass, "on"); hass.states.async_set("sensor.a_status", "charging"); box(hass, kw=11); box(hass, kwh=107); await hass.async_block_till_done()
        box(hass, "off"); await wait(hass, freezer, seconds=30)
        assert [e.data["auto"] for e in before] == ["Alpha"] and before[0].data["akku"] == 40
        assert after[0].data == {"auto": "Alpha", "akku": 40, "kwh": 7}
    finally:
        shutil.rmtree(target)
