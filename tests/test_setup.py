"""Guided setup."""
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.carspotter.const import DOMAIN

from .helpers import SEL, E, P, W, box


async def test_setup_dialog_by_hand(hass):
    box(hass, "off", 0, 0)
    flow = hass.config_entries.flow
    r = await flow.async_init(DOMAIN, context={"source": "user"})
    assert r["step_id"] == "wallbox"  # nothing found, so straight to the form
    r = await flow.async_configure(r["flow_id"], {"name": "Garage", "plug_entity": P, "power_entity": W, "energy_entity": E})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    e, sub = r["result"], hass.config_entries.subentries
    for name, ok in (("Gamma", True), ("gamma", False)):
        s = await sub.async_init((e.entry_id, "vehicle"), context={"source": "user"})
        s = await sub.async_configure(s["flow_id"], {"basics": {"name": name, "capacity_kwh": 50}, "reports": {}, "hints": {}})
        assert (s["type"] is FlowResultType.CREATE_ENTRY) is ok
        await hass.async_block_till_done()
    assert "Gamma" in hass.states.get(SEL(hass)).attributes["options"]
    car = next(iter(e.subentries.values()))
    assert car.data == {"name": "Gamma", "capacity_kwh": 50}
    # archive in Home Assistant's own dialog
    s = await sub.async_init((e.entry_id, "vehicle"), context={"source": "reconfigure", "subentry_id": car.subentry_id})
    s = await sub.async_configure(s["flow_id"], {"basics": {"name": "Gamma"}, "reports": {}, "hints": {}, "archived": True})
    assert s["reason"] == "reconfigure_successful"; await hass.async_block_till_done()
    assert next(iter(e.subentries.values())).data == {"name": "Gamma", "archived": True}


async def test_setup_dialog_with_found_devices(hass):
    from homeassistant.helpers import device_registry as dr, entity_registry as er
    other = MockConfigEntry(domain="brand"); other.add_to_hass(hass)
    def device(name, items):
        d = dr.async_get(hass).async_get_or_create(config_entry_id=other.entry_id, identifiers={("brand", name)}, name=name)
        for domain, key, state, attrs in items:
            x = er.async_get(hass).async_get_or_create(domain, "brand", name + key, suggested_object_id=f"{name}_{key}".lower(), device_id=d.id, config_entry=other)
            hass.states.async_set(x.entity_id, state, attrs)
        return d.id
    kw, kwh, pct = {"device_class": "power", "unit_of_measurement": "W"}, {"device_class": "energy", "unit_of_measurement": "kWh"}, {"device_class": "battery", "unit_of_measurement": "%"}
    bid = device("Box", [("binary_sensor", "car_connected", "off", {}), ("sensor", "power_l1", 0, kw), ("sensor", "max_power", 0, kw), ("sensor", "charging_power", 0, kw), ("sensor", "session_energy", 1, kwh), ("sensor", "total_energy", 900, kwh)])
    cid = device("Neo", [("sensor", "target_soc", 80, pct), ("sensor", "state_of_charge", 55, pct), ("sensor", "charging_status", "not_plugged", {}), ("device_tracker", "position", "home", {})])
    flow, sub = hass.config_entries.flow, hass.config_entries.subentries
    r = await flow.async_init(DOMAIN, context={"source": "user"}); assert r["step_id"] == "user"
    r = await flow.async_configure(r["flow_id"], {"device": bid}); assert r["step_id"] == "wallbox"
    hint = {str(k): (k.description or {}).get("suggested_value") for k in r["data_schema"].schema}
    assert hint["plug_entity"] == "binary_sensor.box_car_connected" and hint["power_entity"] == "sensor.box_charging_power" and hint["energy_entity"] == "sensor.box_total_energy"
    r = await flow.async_configure(r["flow_id"], {k: v for k, v in hint.items() if v}); await hass.async_block_till_done()
    e = r["result"]
    s = await sub.async_init((e.entry_id, "vehicle"), context={"source": "user"}); assert s["step_id"] == "user"
    s = await sub.async_configure(s["flow_id"], {"device": cid})
    assert "55 %" in s["description_placeholders"]["found"]
    reports = {str(k): k.description["suggested_value"] for k in s["data_schema"].schema["reports"].schema.schema}
    assert reports == {"soc_entity": "sensor.neo_state_of_charge", "car_plug_entity": "sensor.neo_charging_status", "car_charging_entity": "sensor.neo_charging_status", "tracker_entity": "device_tracker.neo_position"}
    s = await sub.async_configure(s["flow_id"], {"basics": {"name": "Neo"}, "reports": reports, "hints": {}}); assert s["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    s = await sub.async_init((e.entry_id, "vehicle"), context={"source": "user"}); assert s["step_id"] == "vehicle"  # already used


async def test_change_wallbox_keeps_cars(hass, entry):
    f = hass.config_entries.flow
    r = await f.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
    r = await f.async_configure(r["flow_id"], {"name": "Box2", "plug_entity": P, "power_entity": W, "energy_entity": E})
    await hass.async_block_till_done()
    assert r["reason"] == "reconfigure_successful" and entry.title == "Box2" and entry.state.value == "loaded" and len(entry.subentries) == 2


async def test_change_car_can_clear_fields_and_needs_a_name(hass, entry):
    sub = hass.config_entries.subentries
    hass.config_entries.async_update_subentry(entry, entry.subentries["A"], data={**entry.subentries["A"].data, "color": "#0091ff", "capacity_kwh": 80})
    await hass.async_block_till_done()
    s = await sub.async_init((entry.entry_id, "vehicle"), context={"source": "reconfigure", "subentry_id": "A"})
    s = await sub.async_configure(s["flow_id"], {"basics": {"name": "  "}, "reports": {}, "hints": {}, "archived": False})
    assert s["errors"] == {"base": "name_missing"}
    s = await sub.async_configure(s["flow_id"], {"basics": {"name": "Alpha"}, "reports": {"soc_entity": "sensor.a_soc"}, "hints": {}, "archived": False})
    await hass.async_block_till_done()
    assert entry.subentries["A"].data == {"name": "Alpha", "soc_entity": "sensor.a_soc", "color": "#0091ff"}


async def test_diagnostics_hide_names(hass, entry, freezer):
    import json

    from custom_components.carspotter.diagnostics import async_get_config_entry_diagnostics

    from .helpers import charge
    await charge(hass, freezer, 110, "charging")
    d = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(d)
    assert d["sessions"]["count"] == 1 and d["sessions"]["last"][0]["guess"] == "car_1"
    assert "energy_entity" in d["wallbox"]
    for name in ("Alpha", "Beta", "sensor.", "binary_sensor.", "Box"):
        assert name not in text, name
