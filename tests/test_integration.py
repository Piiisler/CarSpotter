"""Sessions, energy and money."""
import asyncio
from datetime import timedelta
from unittest.mock import patch

from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState

from custom_components.carspotter.const import DOMAIN

from .helpers import E, answer, box, car, charge, status, val, wait


async def test_talking_car(hass, entry, freezer):
    assert val(hass, "_vehicle").state == "none"
    box(hass, "on"); status(hass, "charging"); box(hass, kw=11)
    box(hass, kwh=110); hass.states.async_set("sensor.a_soc", 50); await hass.async_block_till_done()
    assert val(hass, "_vehicle").state == "Alpha" and float(val(hass, "_probability").state) > 95
    box(hass, kw=0); status(hass, "completed"); box(hass, "off"); await wait(hass, freezer, seconds=30)
    assert float(val(hass, "A_energy").state) == 10 and float(val(hass, "A_cost").state) == 3 and float(val(hass, "B_energy").state) == 0


async def test_silent_car_leads_to_a_question_after_a_while(hass, entry, freezer):
    box(hass, "on"); box(hass, kw=11); box(hass, kwh=110); await hass.async_block_till_done()
    assert val(hass, "needs_answer").state == "off"  # give the cars time to report
    await wait(hass, freezer, minutes=11)
    assert val(hass, "needs_answer").state == "on" and float(val(hass, "unassigned_energy").state) == 10
    await answer(hass, "Beta")
    assert val(hass, "needs_answer").state == "off" and val(hass, "_vehicle").state == "Beta"
    assert float(val(hass, "B_energy").state) == 10 and float(val(hass, "unassigned_energy").state) == 0


async def test_correction_moves_energy(hass, entry, freezer):
    await charge(hass, freezer, 105, "charging")
    assert float(val(hass, "A_energy").state) == 5
    await answer(hass, "guest")
    assert float(val(hass, "A_energy").state) == 0 and float(val(hass, "hit_rate").state) == 0


async def test_sleeping_car_repeating_itself_never_helps_the_other(hass, entry, freezer):
    """Polling reports the old "not plugged" again and again, a restart does it too."""
    await wait(hass, freezer, hours=5); box(hass, "on"); box(hass, kw=11)
    for i in range(1, 7):
        await wait(hass, freezer, minutes=5); status(hass, "not_plugged"); box(hass, kwh=100 + i)
    await hass.config_entries.async_unload(entry.entry_id); hass.states.async_remove("sensor.a_status"); freezer.tick(60)
    status(hass, "not_plugged"); await hass.config_entries.async_setup(entry.entry_id); box(hass, kwh=112); await hass.async_block_till_done()
    assert entry.runtime_data.active.vehicle is None


async def test_swap_within_14_seconds(hass, entry, freezer):
    await wait(hass, freezer, hours=1); box(hass, "on"); status(hass, "charging"); box(hass, kw=11); box(hass, kwh=110); await hass.async_block_till_done()
    await wait(hass, freezer, minutes=30); status(hass, "completed"); box(hass, kw=0); await wait(hass, freezer, minutes=1)
    box(hass, "off"); await wait(hass, freezer, seconds=14); box(hass, "on"); await hass.async_block_till_done()
    box(hass, kwh=110.5); await wait(hass, freezer, seconds=20)  # last reading of the car before
    box(hass, kw=11); box(hass, kwh=130); await wait(hass, freezer, minutes=11)
    a, b = entry.runtime_data.sessions
    assert (a.vehicle, a.energy_kwh) == ("A", 10.5) and (b.vehicle, b.energy_kwh) == (None, 19.5)
    # the answer is meant for the session in question, even if another cable follows
    box(hass, "off"); await wait(hass, freezer, seconds=5); box(hass, "on"); await answer(hass, "Beta")
    assert [s.answer for s in entry.runtime_data.sessions] == [None, "B", None]


async def test_contradiction_counts_at_once(hass, entry, freezer):
    await wait(hass, freezer, hours=1); status(hass, "completed"); await wait(hass, freezer, minutes=1); box(hass, "on"); await hass.async_block_till_done()
    assert entry.runtime_data.active.vehicle == "A"
    await wait(hass, freezer, minutes=2); status(hass, "not_plugged"); await hass.async_block_till_done()
    assert entry.runtime_data.active.vehicle is None


async def test_car_notices_unplugging_before_the_wallbox(hass, entry, freezer):
    box(hass, "on"); status(hass, "charging"); box(hass, kw=11); box(hass, kwh=110); await wait(hass, freezer, hours=1)
    status(hass, "not_plugged"); await wait(hass, freezer, seconds=9); box(hass, "off"); await wait(hass, freezer, seconds=30)
    assert entry.runtime_data.last.vehicle == "A"


async def test_archiving_the_charging_car_does_not_move_its_energy(hass, entry, freezer):
    box(hass, "on"); status(hass, "charging"); box(hass, kw=11); box(hass, kwh=110); await hass.async_block_till_done()
    hass.config_entries.async_update_subentry(entry, entry.subentries["A"], data={**entry.subentries["A"].data, "archived": True}); await hass.async_block_till_done()
    box(hass, kwh=111); await hass.async_block_till_done()
    assert entry.runtime_data.active.vehicle != "B"


async def test_ramp_up_and_learned_power_do_not_decide(hass, entry, freezer):
    n = 100
    for name, kw in (("Alpha", 11), ("Beta", 7.2)) * 2:
        await wait(hass, freezer, hours=5); n += 4; await charge(hass, freezer, n, kw=kw); await answer(hass, name)
    await wait(hass, freezer, hours=5); box(hass, "on")
    for kw in (3, 7.1, 11):
        box(hass, kw=kw); await wait(hass, freezer, seconds=61)
    assert entry.runtime_data.active.vehicle is None and entry.runtime_data.active.guess == "A"


# ------------------------------------------------------------------ battery, days later

async def test_wakes_up_two_days_later(hass, entry, freezer):
    await car(hass, entry, soc_entity="sensor.a_soc", capacity_kwh=80)
    await charge(hass, freezer, 140); assert val(hass, "needs_answer").state == "on"
    await wait(hass, freezer, days=2); hass.states.async_set("sensor.a_soc", 60); await hass.async_block_till_done()
    assert entry.runtime_data.last.vehicle is None
    await wait(hass, freezer, minutes=1); hass.states.async_set("sensor.a_soc", 76); await hass.async_block_till_done()  # in two steps
    assert val(hass, "needs_answer").state == "off" and float(val(hass, "A_energy").state) == 40


async def test_one_rise_never_explains_two_sessions(hass, entry, freezer):
    await car(hass, entry, soc_entity="sensor.a_soc", capacity_kwh=80)
    for k in (110.5, 121):
        await wait(hass, freezer, days=1); await charge(hass, freezer, k)
    await wait(hass, freezer, hours=9); hass.states.async_set("sensor.a_soc", 50); await hass.async_block_till_done()
    assert [s.vehicle for s in entry.runtime_data.sessions] == [None, None]


async def test_rise_after_a_drive_is_no_proof(hass, entry, freezer):
    await car(hass, entry, soc_entity="sensor.a_soc", capacity_kwh=80)
    await charge(hass, freezer, 140); await wait(hass, freezer, hours=9)
    for soc in (30, 68):  # driven, then charged elsewhere
        hass.states.async_set("sensor.a_soc", soc); await wait(hass, freezer, hours=3)
    assert entry.runtime_data.last.vehicle is None


async def test_car_that_was_away_gets_nothing_later(hass, entry, freezer):
    await car(hass, entry, soc_entity="sensor.a_soc", capacity_kwh=80, tracker_entity="device_tracker.a")
    hass.states.async_set("device_tracker.a", "Work"); await charge(hass, freezer, 140)
    await wait(hass, freezer, hours=4); hass.states.async_set("sensor.a_soc", 78); await hass.async_block_till_done()
    assert entry.runtime_data.last.vehicle is None
    # but it becomes the suggestion, because sleeping cars tell old positions, too
    assert entry.runtime_data.last.guess == "A" and entry.runtime_data.last.probability == 0.8 and entry.runtime_data.question


# ------------------------------------------------------------------------ meters

async def test_meter_noise_glitch_nan_and_reset(hass, entry, freezer):
    box(hass, kwh=5000); box(hass, "on", 11)
    for v in (5001, 5000.9, 5001.5, 0, 5002, "nan", "unavailable", 5003): box(hass, kwh=v); await hass.async_block_till_done()
    assert round(entry.runtime_data.active.energy_kwh, 3) == 3
    for v in (0, 0.4, 2): box(hass, kwh=v); await hass.async_block_till_done()  # really restarted
    assert round(entry.runtime_data.active.energy_kwh, 3) == 5
    assert await hass.config_entries.async_reload(entry.entry_id); await hass.async_block_till_done()
    assert round(entry.runtime_data.active.energy_kwh, 3) == 5


async def test_units(hass, entry):
    box(hass, "on", 11); box(hass, kwh=101)
    hass.states.async_set(E, 102000, {"unit_of_measurement": "Wh"}); await hass.async_block_till_done()
    hass.states.async_set(E, 103000); await hass.async_block_till_done()  # unit not there yet
    hass.states.async_set(E, 103500, {"unit_of_measurement": "Wh"}); await hass.async_block_till_done()
    assert entry.runtime_data.active.energy_kwh == 3.5


async def test_last_reading_after_unplugging(hass, entry, freezer):
    box(hass, "on", 11); box(hass, kwh=105); box(hass, "off"); await wait(hass, freezer, seconds=5); box(hass, kwh=106.5); await wait(hass, freezer, seconds=30)
    box(hass, kwh=107); await hass.async_block_till_done()
    assert entry.runtime_data.last.energy_kwh == 6.5


async def test_other_meter_during_session(hass, entry):
    box(hass, "on", 11); box(hass, kwh=103); await hass.async_block_till_done()
    hass.states.async_set("sensor.other", 9000, {"unit_of_measurement": "kWh"})
    hass.config_entries.async_update_entry(entry, data={**entry.data, "energy_entity": "sensor.other"}); await hass.async_block_till_done()
    hass.states.async_set("sensor.other", 9002, {"unit_of_measurement": "kWh"}); await hass.async_block_till_done()
    assert entry.runtime_data.active.energy_kwh == 5


async def test_money(hass, entry, freezer):
    m = entry.runtime_data
    hass.states.async_set("sensor.price", 300, {"unit_of_measurement": "EUR/MWh"}); box(hass, "on", 11); box(hass, kwh=110); await hass.async_block_till_done()
    assert m.active.cost == 3
    hass.states.async_set("sensor.price", "unavailable"); box(hass, kwh=120); await hass.async_block_till_done()
    assert m.active.cost == 6  # last known price
    box(hass, "off"); await wait(hass, freezer, seconds=30)
    hass.config_entries.async_update_entry(entry, data={k: v for k, v in entry.data.items() if k != "price_entity"}); await hass.async_block_till_done()
    entry.runtime_data.price = None; await charge(hass, freezer, 130)
    assert entry.runtime_data.last.cost is None  # unknown is not free


async def test_own_cost_meter(hass, entry, freezer):
    hass.states.async_set("sensor.euro", 50)
    hass.config_entries.async_update_entry(entry, data={**entry.data, "cost_entity": "sensor.euro"}); await hass.async_block_till_done()
    box(hass, "on"); status(hass, "charging"); box(hass, kw=11); box(hass, kwh=110)
    for v in (52.5, 52.45, 0, 52.5): hass.states.async_set("sensor.euro", v); await hass.async_block_till_done()  # negative price, glitch
    assert round(entry.runtime_data.active.cost, 2) == 2.5
    hass.states.async_set("sensor.euro", 0.5); box(hass, "off"); await wait(hass, freezer, seconds=30)  # new month
    assert float(val(hass, "A_cost").state) == 3


# -------------------------------------------------------------- restarts and storage

async def test_unavailable_wallbox_does_not_split_session(hass, entry):
    box(hass, "on", 11, 102); box(hass, "unavailable"); hass.states.async_set(E, "unavailable"); box(hass, "on", 11, 104); await hass.async_block_till_done()
    assert len(entry.runtime_data.sessions) == 1 and entry.runtime_data.active.energy_kwh == 2


async def test_restart_while_charging(hass, entry):
    box(hass, "on", 11); box(hass, kwh=103); await answer(hass, "Beta")
    assert await hass.config_entries.async_unload(entry.entry_id); box(hass, kwh=108)
    assert await hass.config_entries.async_setup(entry.entry_id); await hass.async_block_till_done()
    assert len(entry.runtime_data.sessions) == 1 and float(val(hass, "B_energy").state) == 8


async def test_wallbox_flickers_while_ha_starts(hass, entry, freezer):
    box(hass, "on", 11); box(hass, kwh=103); await hass.async_block_till_done()
    await hass.config_entries.async_unload(entry.entry_id); hass.set_state(CoreState.starting); box(hass, "off")
    await hass.config_entries.async_setup(entry.entry_id); await hass.async_block_till_done()
    hass.set_state(CoreState.running); hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED); await hass.async_block_till_done()
    await wait(hass, freezer, seconds=5); await hass.config_entries.async_reload(entry.entry_id); await hass.async_block_till_done()  # even with a reload
    box(hass, "on"); await hass.async_block_till_done(); box(hass, "off"); await hass.async_block_till_done()
    assert len(entry.runtime_data.sessions) == 1 and entry.runtime_data.active
    await wait(hass, freezer, seconds=130)
    assert entry.runtime_data.active is None


async def test_two_weeks_offline(hass, entry, freezer):
    box(hass, "on", 11); box(hass, kwh=103); await answer(hass, "Beta")
    await hass.config_entries.async_unload(entry.entry_id); freezer.tick(timedelta(days=14)); box(hass, "off", 0, 400)
    await hass.config_entries.async_setup(entry.entry_id); await wait(hass, freezer, seconds=30)
    assert [s.energy_kwh for s in entry.runtime_data.sessions] == [3] and entry.runtime_data.active is None


async def test_power_loss_while_charging(hass, entry, freezer, hass_storage):
    """Nothing is written at the end, yet nothing important is lost."""
    box(hass, "on"); status(hass, "charging"); box(hass, kw=11); box(hass, kwh=120); await hass.async_block_till_done()
    async def nothing(self): self.closed = True
    with patch("custom_components.carspotter.manager.Manager.async_stop", nothing): await hass.config_entries.async_unload(entry.entry_id)
    await hass.config_entries.async_setup(entry.entry_id); await hass.async_block_till_done()
    assert (entry.runtime_data.active.told, entry.runtime_data.active.energy_kwh) == ("A", 20)


async def test_measurements_are_saved_at_a_steady_pace(hass, entry, freezer, hass_storage):
    key = f"{DOMAIN}.{entry.entry_id}"; box(hass, "on", 11); await hass.async_block_till_done(); writes = 0
    real = entry.runtime_data._data
    def count():
        nonlocal writes
        writes += 1
        return real()
    entry.runtime_data._data = count
    for i in range(120):
        box(hass, kw=11 + i % 2 / 10, kwh=100 + i / 60); await wait(hass, freezer, seconds=5)
    await asyncio.sleep(0)
    assert 1 <= writes <= 4 and hass_storage[key]["data"]["sessions"][0]["energy_kwh"] > 0.5


async def test_broken_book_does_not_stop_the_start(hass, entry, freezer, hass_storage):
    await charge(hass, freezer, 110); key = f"{DOMAIN}.{entry.entry_id}"
    await hass.config_entries.async_unload(entry.entry_id)
    data = hass_storage[key]["data"]; data["sessions"] += [{"start": "nonsense"}, {"nothing": 1}, None, {**data["sessions"][0], "energy_kwh": None, "future": 1}]; data["meter"] = {"x": 1}
    assert await hass.config_entries.async_setup(entry.entry_id); await hass.async_block_till_done()
    assert [s.energy_kwh for s in entry.runtime_data.sessions] == [10]


async def test_deleting_the_wallbox_deletes_the_book(hass, entry, hass_storage):
    box(hass, "on", 11); box(hass, kwh=103); await hass.async_block_till_done()
    await hass.config_entries.async_remove(entry.entry_id); await hass.async_block_till_done()
    assert f"{DOMAIN}.{entry.entry_id}" not in hass_storage


async def test_plugging_without_charging_leaves_no_trace(hass, entry, freezer):
    box(hass, "on"); await hass.async_block_till_done(); box(hass, "off"); await wait(hass, freezer, seconds=30)
    assert entry.runtime_data.sessions == []
