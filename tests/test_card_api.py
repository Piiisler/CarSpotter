"""Everything the card can do, through the same door the card uses."""
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.carspotter.discover import find_wallboxes

from .helpers import SEL, box, call, charge, status, val, wait


class Card:
    def __init__(self, ws, entry_id): self.ws, self.entry_id, self.last = ws, entry_id, None

    async def open(self):
        await self.ws.send_json_auto_id({"type": "carspotter/subscribe"})
        assert (await self.ws.receive_json())["success"]
        return await self.news()

    async def news(self):
        msg = await self.ws.receive_json(); assert msg["type"] == "event", msg
        return self.take(msg["event"])

    def take(self, event):
        """Merge like the card does."""
        if "patch" in event:
            rows = self.last["sessions"]; patch = event["patch"]
            self.last["sessions"] = [r for r in rows if r["start"] != patch["start"]] + [patch]
        else: self.last = event
        return self.last

    async def call(self, what, **data):
        await self.ws.send_json_auto_id({"type": f"carspotter/{what}", "entry_id": self.entry_id, **data})
        while (msg := await self.ws.receive_json())["type"] == "event": self.take(msg["event"])
        return msg


async def fresh(hass, hass_ws_client, entry):
    card = Card(await hass_ws_client(hass), entry.entry_id); await card.open(); return card


async def test_add_change_archive_restore(hass, hass_ws_client, entry):
    card = await fresh(hass, hass_ws_client, entry)
    assert [v["name"] for v in card.last["vehicles"]] == ["Alpha", "Beta"]
    assert (await card.call("vehicle/save", data={"name": "Gamma", "capacity_kwh": 60, "soc_entity": None}))["success"]
    await hass.async_block_till_done()
    card = await fresh(hass, hass_ws_client, entry)
    gamma = card.last["vehicles"][2]
    assert gamma["name"] == "Gamma" and gamma["color"].startswith("#") and gamma["capacity_kwh"] == 60
    assert (await card.call("vehicle/save", data={"name": "ALPHA"}))["error"]["code"] == "name_taken"
    assert (await card.call("vehicle/archive", vehicle_id="B", archived=True))["success"]
    await hass.async_block_till_done()
    assert "Beta" not in hass.states.get(SEL(hass)).attributes["options"]
    # changing an archived car must not wake it up
    await card.call("vehicle/save", vehicle_id="B", data={"name": "Beta old"}); await hass.async_block_till_done()
    card = await fresh(hass, hass_ws_client, entry)
    assert [(v["name"], v["archived"]) for v in card.last["vehicles"]] == [("Alpha", False), ("Beta old", True), ("Gamma", False)]
    await card.call("vehicle/archive", vehicle_id="B", archived=False); await hass.async_block_till_done()
    assert "Beta old" in hass.states.get(SEL(hass)).attributes["options"]


async def test_new_car_reaches_the_open_card(hass, hass_ws_client, entry):
    """Saving reloads the entry, the open card must see the result by itself."""
    card = await fresh(hass, hass_ws_client, entry)
    await card.call("vehicle/save", data={"name": "Gamma"}); await hass.async_block_till_done()
    while len(card.last["vehicles"]) < 3: await card.news()
    assert card.last["vehicles"][2]["name"] == "Gamma"


async def test_running_session_comes_in_small_pieces(hass, hass_ws_client, entry, freezer):
    box(hass, "on"); status(hass, "charging"); box(hass, kw=11); box(hass, kwh=101); await hass.async_block_till_done()
    card = await fresh(hass, hass_ws_client, entry); box(hass, kwh=102); await hass.async_block_till_done()
    msg = await card.ws.receive_json(); assert msg["event"]["patch"]["kwh"] == 2 and "vehicles" not in msg["event"]


async def test_archived_car_keeps_history_and_is_never_guessed(hass, hass_ws_client, entry, freezer):
    await charge(hass, freezer, 110, "charging")
    card = await fresh(hass, hass_ws_client, entry)
    await card.call("vehicle/archive", vehicle_id="A", archived=True); await hass.async_block_till_done()
    assert float(val(hass, "A_energy").state) == 10
    status(hass, "completed"); await wait(hass, freezer, minutes=5); await charge(hass, freezer, 112, "charging")
    assert entry.runtime_data.last.vehicle != "A" and len(entry.runtime_data.sessions) == 2


async def test_assign_any_session(hass, hass_ws_client, entry, freezer):
    for kwh in (105, 111):
        await wait(hass, freezer, minutes=9); await charge(hass, freezer, kwh)
    card = await fresh(hass, hass_ws_client, entry)
    first, second = card.last["sessions"]
    assert first["vehicle"] is None and first["kwh"] == 5 and first["cost"] == 1.5
    assert (await card.call("assign", start=first["start"], vehicle="B"))["success"]
    assert float(val(hass, "B_energy").state) == 5
    assert not (await card.call("assign", start=first["start"], vehicle="nobody"))["success"]
    await card.call("assign", start=first["start"], vehicle=None)
    assert float(val(hass, "unassigned_energy").state) == 11


async def test_own_hint_decides(hass, hass_ws_client, entry, freezer):
    card = await fresh(hass, hass_ws_client, entry)
    hass.states.async_set("input_boolean.b_here", "on")
    await card.call("vehicle/save", vehicle_id="B", data={"name": "Beta", "hints_for": ["input_boolean.b_here"]}); await hass.async_block_till_done()
    assert not (await card.call("vehicle/save", vehicle_id="B", data={"name": "Beta", "hints_for": [None]}))["success"]
    await wait(hass, freezer, hours=1); box(hass, "on"); box(hass, kw=11); box(hass, kwh=105); await hass.async_block_till_done()
    assert val(hass, "_vehicle").state == "Beta" and float(val(hass, "_probability").state) > 85


async def test_finds_cars_among_devices(hass, hass_ws_client, entry):
    other = MockConfigEntry(domain="demo"); other.add_to_hass(hass)
    devices, entities = dr.async_get(hass), er.async_get(hass)
    def device(name, platform, items):
        d = devices.async_get_or_create(config_entry_id=other.entry_id, identifiers={(platform, name)}, name=name)
        for domain, key, state, attrs in items:
            e = entities.async_get_or_create(domain, platform, f"{name}{key}", suggested_object_id=f"{name}_{key}", device_id=d.id, config_entry=other)
            hass.states.async_set(e.entity_id, state, attrs)
    pct = {"unit_of_measurement": "%", "device_class": "battery"}
    device("neo", "carbrand", [("sensor", "state_of_charge", 55, pct), ("sensor", "target_soc", 80, pct), ("sensor", "charging_status", "charging", {}), ("binary_sensor", "plug", "on", {"device_class": "plug"}), ("device_tracker", "position", "home", {})])
    device("phone", "mobile_app", [("sensor", "battery_level", 50, pct), ("binary_sensor", "charging", "on", {"device_class": "plug"}), ("device_tracker", "gps", "home", {})])
    device("remote", "zigbee", [("sensor", "battery", 90, pct)])
    # a provider that shows the car's battery at its own wallbox device
    device("Home | Wallbox", "provider", [("sensor", "wallbox_ladestand", 50, pct), ("binary_sensor", "wallbox_eingesteckt", "on", {"device_class": "plug"})])
    # German ids of a brand with many similar entities
    kwh, kw = {"unit_of_measurement": "kWh", "device_class": "energy"}, {"unit_of_measurement": "kW", "device_class": "power"}
    device("Car | Mio", "bavaria", [("sensor", "ladezustand_vorhergesagt", 90, pct), ("sensor", "ladestatus_der_hochvoltbatterie", 91, pct), ("sensor", "ladestatus", "chargingended", {"device_class": "enum"}),
        ("sensor", "status_der_ladesteckverbindung", "connected", {"device_class": "enum"}), ("binary_sensor", "ladekabel", "on", {"device_class": "plug"}), ("binary_sensor", "ladestrombegrenzung", "off", {}),
        ("sensor", "geladene_energie_gesamt", 160, kwh), ("sensor", "nebenverbraucher", 0.2, kw), ("device_tracker", "ort", "home", {})])
    ws = await hass_ws_client(hass); await ws.send_json_auto_id({"type": "carspotter/find_cars"})
    result = (await ws.receive_json())["result"]
    assert [c["name"] for c in result] == ["Mio", "neo"]
    mio = result.pop(0)
    for key, end in (("soc_entity", "mio_ladestatus_der_hochvoltbatterie"), ("car_plug_entity", "mio_ladekabel"), ("car_charging_entity", "mio_ladestatus")):
        assert mio[key].endswith(end)
    assert find_wallboxes(hass) == []  # a car is no wallbox
    assert result[0]["soc_entity"] == "sensor.neo_state_of_charge"
    assert result[0]["car_plug_entity"] == "binary_sensor.neo_plug"
    assert result[0]["car_charging_entity"] == "sensor.neo_charging_status"
    assert result[0]["tracker_entity"] == "device_tracker.neo_position"
