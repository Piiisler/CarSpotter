"""Guided setup: pick the wallbox, then add cars one by one.

Both work the same way: choose a device that another integration brought along,
check what CarSpotter found there, save. Everything can be entered by hand too.
"""

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    NumberSelector,
    SelectSelector,
    TextSelector,
)

from .const import (
    CONF_ARCHIVED,
    CONF_CAPACITY,
    CONF_CAR_CHARGING,
    CONF_CAR_PLUG,
    CONF_COLOR,
    CONF_COST,
    CONF_ENERGY,
    CONF_HINTS_AGAINST,
    CONF_HINTS_FOR,
    CONF_MAX_KW,
    CONF_PLUG,
    CONF_POWER,
    CONF_PRICE,
    CONF_SOC,
    CONF_TRACKER,
    DOMAIN,
    RESERVED_NAMES,
    SUBENTRY_VEHICLE,
)
from .discover import find_cars, find_wallboxes

CONF_DEVICE = "device"
MANUAL = "manual"
BASICS, REPORTS, HINTS = "basics", "reports", "hints"


def _entity(domain: str | list[str], device_class: str | None = None) -> EntitySelector:
    entity_filter: dict[str, Any] = {"domain": domain}
    if device_class:
        entity_filter["device_class"] = device_class
    return EntitySelector({"filter": entity_filter})


def _number(unit: str, low: float, high: float) -> NumberSelector:
    return NumberSelector(
        {
            "min": low,
            "max": high,
            "step": "any",
            "mode": "box",
            "unit_of_measurement": unit,
        }
    )


def _pick(devices: list[dict[str, Any]]) -> vol.Schema:
    """List of found devices plus the manual way."""
    options = [
        {"value": d["device_id"], "label": f"{d['name']} ({d['integration']})"}
        for d in devices
    ]
    return vol.Schema(
        {
            vol.Required(CONF_DEVICE): SelectSelector(
                {
                    "options": [*options, {"value": MANUAL, "label": MANUAL}],
                    "mode": "list",
                    "translation_key": CONF_DEVICE,
                }
            )
        }
    )


def _values(hass: HomeAssistant, found: Mapping[str, Any]) -> str:
    """Show what the found entities say right now, so mistakes are easy to spot."""
    lines = []
    for value in found.values():
        if isinstance(value, str) and (state := hass.states.get(value)):
            unit = state.attributes.get("unit_of_measurement", "")
            lines.append(f"- {state.name}: **{f'{state.state} {unit}'.strip()}**")
    return "\n".join(lines) or "–"


HINT = EntitySelector(
    {
        "multiple": True,
        "filter": {
            "domain": ["binary_sensor", "input_boolean", "person", "device_tracker"]
        },
    }
)
WALLBOX = vol.Schema(
    {
        vol.Required(CONF_NAME): TextSelector(),
        vol.Required(CONF_PLUG): _entity(["binary_sensor", "input_boolean"]),
        vol.Required(CONF_POWER): _entity("sensor", "power"),
        vol.Required(CONF_ENERGY): _entity("sensor", "energy"),
        vol.Optional(CONF_PRICE): _entity(["sensor", "input_number"]),
        vol.Optional(CONF_COST): _entity("sensor"),
    }
)
SECTIONS = {
    BASICS: {
        vol.Required(CONF_NAME): TextSelector(),
        vol.Optional(CONF_CAPACITY): _number("kWh", 5, 250),
        vol.Optional(CONF_MAX_KW): _number("kW", 1, 50),
    },
    REPORTS: {
        vol.Optional(CONF_SOC): _entity("sensor", "battery"),
        vol.Optional(CONF_CAR_PLUG): _entity(["binary_sensor", "sensor"]),
        vol.Optional(CONF_CAR_CHARGING): _entity(["binary_sensor", "sensor"]),
        vol.Optional(CONF_TRACKER): _entity("device_tracker"),
    },
    HINTS: {
        vol.Optional(CONF_HINTS_FOR): HINT,
        vol.Optional(CONF_HINTS_AGAINST): HINT,
    },
}


def _vehicle_schema(known: Mapping[str, Any], archivable: bool) -> vol.Schema:
    """Three groups: the car itself, what it reports, own hints."""
    fields: dict[Any, Any] = {}
    for name, content in SECTIONS.items():
        filled = {
            type(key)(key.schema, description={"suggested_value": known.get(key.schema)}): value
            for key, value in content.items()
        }
        closed = name == HINTS and not any(known.get(k.schema) for k in content)
        fields[vol.Required(name)] = section(vol.Schema(filled), {"collapsed": closed})
    if archivable:
        fields[
            vol.Optional(CONF_ARCHIVED, default=bool(known.get(CONF_ARCHIVED)))
        ] = BooleanSelector()
    return vol.Schema(fields)


def _flat(user_input: Mapping[str, Any]) -> dict[str, Any]:
    """Undo the grouping and drop everything left empty."""
    flat: dict[str, Any] = {}
    for key, value in user_input.items():
        flat.update(value if key in SECTIONS else {key: value})
    flat[CONF_NAME] = (flat.get(CONF_NAME) or "").strip()
    return {k: v for k, v in flat.items() if v not in (None, "", [], False)}


class CarSpotterConfigFlow(ConfigFlow, domain=DOMAIN):
    """Wallbox."""

    VERSION = 1

    def __init__(self) -> None:
        """Nothing found yet."""
        self._found: dict[str, Any] = {}

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Cars are subentries of the wallbox."""
        return {SUBENTRY_VEHICLE: VehicleFlow}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer the wallboxes Home Assistant already knows."""
        boxes = find_wallboxes(self.hass)
        if user_input is None and boxes:
            return self.async_show_form(step_id="user", data_schema=_pick(boxes))
        if user_input is not None:
            chosen = user_input[CONF_DEVICE]
            self._found = next((b for b in boxes if b["device_id"] == chosen), {})
        return await self.async_step_wallbox()

    async def async_step_wallbox(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Check the entities of the wallbox."""
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_PLUG])
            self._abort_if_unique_id_configured()
            title = user_input.pop(CONF_NAME)
            return self.async_create_entry(title=title, data=user_input)
        return self.async_show_form(
            step_id="wallbox",
            # The wallbox itself has its own device already, so use our own name.
            data_schema=self.add_suggested_values_to_schema(
                WALLBOX, {**self._found, CONF_NAME: "CarSpotter"}
            ),
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the wallbox entities, all sessions stay."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            title = user_input.pop(CONF_NAME)
            if any(
                other.unique_id == user_input[CONF_PLUG]
                for other in self._async_current_entries()
                if other.entry_id != entry.entry_id
            ):
                return self.async_abort(reason="already_configured")
            return self.async_update_and_abort(
                entry, title=title, data=user_input, unique_id=user_input[CONF_PLUG]
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                WALLBOX, {CONF_NAME: entry.title, **entry.data}
            ),
        )


class VehicleFlow(ConfigSubentryFlow):
    """One car."""

    def __init__(self) -> None:
        """Nothing found yet."""
        self._found: dict[str, Any] = {}

    def _name_taken(self, name: str, own_id: str | None = None) -> bool:
        return name.casefold() in RESERVED_NAMES or any(
            sub.title.casefold() == name.casefold()
            for sub_id, sub in self._get_entry().subentries.items()
            if sub_id != own_id
        )

    def _free_cars(self) -> list[dict[str, Any]]:
        """Cars that are not set up yet."""
        used = {s.data.get(CONF_SOC) for s in self._get_entry().subentries.values()}
        return [c for c in find_cars(self.hass) if c[CONF_SOC] not in used]

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Offer the cars other integrations brought along."""
        cars = self._free_cars()
        if user_input is None and cars:
            return self.async_show_form(step_id="user", data_schema=_pick(cars))
        if user_input is not None:
            chosen = user_input[CONF_DEVICE]
            self._found = next((c for c in cars if c["device_id"] == chosen), {})
        return await self.async_step_vehicle()

    async def async_step_vehicle(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Check the entities and add the car."""
        errors, known = {}, self._found
        if user_input is not None:
            known = _flat(user_input)
            name = known.get(CONF_NAME, "")
            if name and not self._name_taken(name):
                return self.async_create_entry(title=name, data=known)
            errors["base"] = "name_taken" if name else "name_missing"
        return self.async_show_form(
            step_id="vehicle",
            data_schema=_vehicle_schema(known, archivable=False),
            errors=errors,
            description_placeholders={
                "found": _values(
                    self.hass, {k: known.get(k.schema) for k in SECTIONS[REPORTS]}
                )
            },
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change, archive or bring back a car."""
        subentry = self._get_reconfigure_subentry()
        errors, known = {}, dict(subentry.data)
        if user_input is not None:
            known = _flat(user_input)
            # The colour is chosen in the card and must survive.
            if color := subentry.data.get(CONF_COLOR):
                known[CONF_COLOR] = color
            name = known.get(CONF_NAME, "")
            if name and not self._name_taken(name, subentry.subentry_id):
                return self.async_update_and_abort(
                    self._get_entry(), subentry, title=name, data=known
                )
            errors["base"] = "name_taken" if name else "name_missing"
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_vehicle_schema(known, archivable=True),
            errors=errors,
            description_placeholders={
                "found": _values(
                    self.hass, {k: known.get(k.schema) for k in SECTIONS[REPORTS]}
                )
            },
        )
