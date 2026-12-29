"""Find cars and wallboxes among the devices other integrations brought along.

Every car brand names its entities differently. We look at the kind of an entity
first (battery, plug, power) and at typical words in its id second.
"""

import re
from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import (
    CONF_CAR_CHARGING,
    CONF_CAR_PLUG,
    CONF_ENERGY,
    CONF_PLUG,
    CONF_POWER,
    CONF_SOC,
    CONF_TRACKER,
    DOMAIN,
)

type Offer = Callable[[str, int], None]
# Values of the wrong kind: goals and forecasts instead of the present.
NOT_NOW = r"target|ziel|limit|predict|vorherges|prognos|forecast|min_|max_|_max|_min"


def _car_scores(domain: str, kind: str | None, unit: str | None, text: str) -> dict:
    """How well one entity fits each clue of a car. Zero means not at all."""
    out: dict[str, int] = {}
    if domain == "device_tracker":
        out[CONF_TRACKER] = 5
    elif domain == "sensor" and unit == "%" and kind == "battery":
        score = 5
        if re.search(r"state_of_charge|soc|ladestatus|ladezustand|battery_level", text):
            score += 3
        if re.search(NOT_NOW, text):
            score -= 4
        out[CONF_SOC] = max(score, 1)
    elif domain == "binary_sensor":
        if kind == "plug":
            out[CONF_CAR_PLUG] = 7
        elif re.search(r"plug|stecker|ladekabel|cable|charg\w*_connect", text):
            out[CONF_CAR_PLUG] = 5
        if kind == "battery_charging":
            out[CONF_CAR_CHARGING] = 8
        elif kind != "plug" and re.search(r"(is_)?charging$|laedt$|ladt$", text):
            out[CONF_CAR_CHARGING] = 5
    elif domain == "sensor" and not unit and not re.search(NOT_NOW, text):
        if re.search(r"charging_stat(e|us)$|ladestatus$|charge_status$", text):
            out[CONF_CAR_CHARGING] = 6
            out[CONF_CAR_PLUG] = 3
        elif re.search(r"plug_stat|steckverbindung|ladestecker", text):
            out[CONF_CAR_PLUG] = 4
    return out


def _box_scores(domain: str, kind: str | None, unit: str | None, text: str) -> dict:
    """How well one entity fits each value of a wallbox."""
    single_phase = re.search(r"_l?[123]$|phase", text)
    if domain == "binary_sensor":
        if re.search(r"(fahrzeug|auto|car|vehicle|ev|cable|kabel|plug)\w*(verbunden|connect|eingesteckt|plugged)", text):
            return {CONF_PLUG: 8}
        if kind == "plug":
            return {CONF_PLUG: 6}
    if domain == "sensor" and kind == "power" and not single_phase:
        score = 5 + 2 * bool(re.search(r"ladeleistung$|charging_power$|power$", text))
        return {CONF_POWER: score - 4 * bool(re.search(NOT_NOW + "|standby", text))}
    if domain == "sensor" and kind == "energy" and unit in ("kWh", "Wh", "MWh"):
        score = 4 + 3 * bool(re.search(r"gesamt|total|lifetime|eto", text))
        score -= 2 * bool(re.search(r"session|sitzung|standby|monat|month|tag|day", text))
        return {CONF_ENERGY: score}
    return {}


@callback
def _best(hass: HomeAssistant, entities: list, scores: Callable) -> dict[str, str]:
    found: dict[str, tuple[int, str]] = {}
    for entry in entities:
        state = hass.states.get(entry.entity_id)
        attrs = state.attributes if state else {}
        kind = (
            attrs.get("device_class") or entry.device_class or entry.original_device_class
        )
        unit = attrs.get("unit_of_measurement") or entry.unit_of_measurement
        for key, score in scores(entry.domain, kind, unit, entry.entity_id).items():
            if score > found.get(key, (0, ""))[0]:
                found[key] = (score, entry.entity_id)
    return {key: entity_id for key, (_, entity_id) in found.items()}


@callback
def _devices(hass: HomeAssistant, scores: Callable) -> list[dict[str, Any]]:
    devices, entities = dr.async_get(hass), er.async_get(hass)
    out = []
    ids = {e.device_id: None for e in entities.entities.values() if e.device_id}
    for device in filter(None, map(devices.async_get, ids)):
        own = [
            e
            for e in er.async_entries_for_device(entities, device.id)
            if e.platform != DOMAIN
        ]
        # Phones have a battery and a location too, but nobody plugs them in here.
        if not own or any(e.platform == "mobile_app" for e in own):
            continue
        out.append(
            {
                "device_id": device.id,
                # Some people name devices "Area | Thing", the last part is the thing.
                "name": (device.name_by_user or device.name or "").split("|")[-1].strip(),
                "ids": " ".join(e.entity_id for e in own),
                "integration": own[0].platform,
                **_best(hass, own, scores),
            }
        )
    return out


@callback
def find_cars(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Devices with a battery level that can also be plugged in."""
    cars = []
    for device in _devices(hass, _car_scores):
        ids = device.pop("ids")
        if CONF_SOC not in device or not device.keys() & {
            CONF_CAR_PLUG,
            CONF_CAR_CHARGING,
        }:
            continue
        # Smart wallboxes know the battery level too. Only cars move around.
        if CONF_TRACKER not in device and re.search(r"wallbox|charger|evse", ids):
            continue
        cars.append(device)
    return sorted(cars, key=lambda c: (CONF_TRACKER not in c, c["name"].casefold()))


@callback
def find_wallboxes(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Devices that measure power and energy and know about a cable."""
    boxes = []
    for device in _devices(hass, _box_scores):
        # Cars count energy as well, but a wallbox never drives away.
        if "device_tracker." in device.pop("ids"):
            continue
        if device.keys() >= {CONF_PLUG, CONF_POWER, CONF_ENERGY}:
            boxes.append(device)
    return sorted(boxes, key=lambda b: b["name"].casefold())
