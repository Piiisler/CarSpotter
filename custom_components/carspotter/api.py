"""Everything the dashboard card needs: read, assign, manage cars."""

from types import MappingProxyType
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.websocket_api import ActiveConnection
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import (
    COLORS,
    CONF_ARCHIVED,
    CONF_CAPACITY,
    CONF_CAR_CHARGING,
    CONF_CAR_PLUG,
    CONF_COLOR,
    CONF_HINTS_AGAINST,
    CONF_HINTS_FOR,
    CONF_MAX_KW,
    CONF_SOC,
    CONF_TRACKER,
    DOMAIN,
    EMPTY_KWH,
    GUEST,
    RESERVED_NAMES,
    SUBENTRY_VEHICLE,
)
from .discover import find_cars
from .history import async_import
from .manager import Manager, Session
from .report import ReportError, async_report, goe_entry

ENTITY_ID = vol.All(str, vol.Match(r"^[a-z_0-9]+\.[a-z_0-9]+$"))
ENTITY = vol.Any(None, ENTITY_ID)
VEHICLE = vol.Schema(
    {
        vol.Required(CONF_NAME): vol.All(str, vol.Strip, vol.Length(min=1, max=40)),
        vol.Optional(CONF_COLOR): vol.Any(None, vol.Match(r"^#[0-9a-fA-F]{6}$")),
        vol.Optional(CONF_CAPACITY): vol.Any(None, vol.All(vol.Coerce(float), vol.Range(5, 250))),
        vol.Optional(CONF_MAX_KW): vol.Any(None, vol.All(vol.Coerce(float), vol.Range(1, 50))),
        vol.Optional(CONF_SOC): ENTITY,
        vol.Optional(CONF_CAR_PLUG): ENTITY,
        vol.Optional(CONF_CAR_CHARGING): ENTITY,
        vol.Optional(CONF_TRACKER): ENTITY,
        vol.Optional(CONF_HINTS_FOR): [ENTITY_ID],
        vol.Optional(CONF_HINTS_AGAINST): [ENTITY_ID],
    }
)


@callback
def async_setup(hass: HomeAssistant) -> None:
    """Register all commands."""
    for command in (
        ws_subscribe, ws_assign, ws_assign_open, ws_save, ws_archive, ws_find, ws_import,
        ws_report,
    ):
        websocket_api.async_register_command(hass, command)


def _manager(hass: HomeAssistant, entry_id: str | None) -> Manager | None:
    """The wanted wallbox, or simply the first one."""
    for key, manager in hass.data[DOMAIN]["managers"].items():
        if entry_id in (None, key):
            return manager
    return None


def _session(s: Session) -> dict[str, Any]:
    return {
        "start": s.start,
        "end": s.end,
        "kwh": round(s.energy_kwh, 3),
        "cost": None if s.cost is None else round(s.cost, 4),
        "vehicle": s.vehicle,
        "guess": s.guess,
        "probability": round(s.probability, 3),
        "answered": s.answer is not None,
        "imported": s.imported,
        "soc": {
            v: [low, s.soc_end[v]]
            for v, low in s.soc_start.items()
            if s.soc_end.get(v, low) > low
        },
        "reasons": s.reasons.get(s.vehicle or s.guess or "", []),
    }


def _snapshot(manager: Manager) -> dict[str, Any]:
    return {
        "entry_id": manager.entry.entry_id,
        "name": manager.entry.title,
        "currency": manager.hass.config.currency,
        "hit_rate": manager.hit_rate,
        "report": goe_entry(manager) is not None,
        "active": manager.active.start if manager.active else None,
        "vehicles": [
            {**sub.data, "id": sub_id, CONF_ARCHIVED: bool(sub.data.get(CONF_ARCHIVED)),
             CONF_COLOR: sub.data.get(CONF_COLOR) or COLORS[i % len(COLORS)]}
            for i, (sub_id, sub) in enumerate(manager.vehicles.items())
        ],
        "sessions": [
            _session(s)
            for s in manager.sessions
            if s.end is None or s.answer or s.energy_kwh >= EMPTY_KWH
        ],
    }


@websocket_api.websocket_command(
    {vol.Required("type"): "carspotter/subscribe", vol.Optional("entry_id"): str}
)
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send everything now and again after each change."""
    manager = _manager(hass, msg.get("entry_id"))
    if manager is None:
        connection.send_error(msg["id"], "not_found", "No wallbox set up")
        return
    entry_id = manager.entry.entry_id
    sent: dict[str, Any] = {"by": None, "revision": None, "patch": None}

    @callback
    def send() -> None:
        # Changing a car reloads the entry, so always ask for the current manager.
        if (current := _manager(hass, entry_id)) is None:
            return
        if (sent["by"], sent["revision"]) != (current, current.revision):
            sent.update(by=current, revision=current.revision, patch=None)
            connection.send_event(msg["id"], _snapshot(current))
        elif current.last and (patch := _session(current.last)) != sent["patch"]:
            # While charging only the running session changes.
            sent["patch"] = patch
            connection.send_event(msg["id"], {"patch": patch})

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, manager.signal, send
    )
    connection.send_result(msg["id"])
    send()


@websocket_api.websocket_command(
    {
        vol.Required("type"): "carspotter/assign",
        vol.Required("entry_id"): str,
        vol.Required("start"): str,
        vol.Required("vehicle"): vol.Any(None, str),
    }
)
@callback
def ws_assign(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Correct one session."""
    manager = _manager(hass, msg["entry_id"])
    known = manager and (msg["vehicle"] in (None, GUEST, *manager.vehicles))
    if not known or not manager.answer(msg["vehicle"], msg["start"]):
        connection.send_error(msg["id"], "not_found", "Unknown session or car")
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): "carspotter/assign_open",
        vol.Required("entry_id"): str,
        vol.Required("sessions"): [str],
        vol.Required("vehicle"): str,
    }
)
@callback
def ws_assign_open(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Assign several open sessions at once."""
    manager = _manager(hass, msg["entry_id"])
    if manager is None or msg["vehicle"] not in (GUEST, *manager.vehicles):
        connection.send_error(msg["id"], "not_found", "Unknown car")
        return
    count = manager.answer_open(msg["vehicle"], only=msg["sessions"])
    connection.send_result(msg["id"], {"count": count})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "carspotter/vehicle/save",
        vol.Required("entry_id"): str,
        vol.Optional("vehicle_id"): vol.Any(None, str),
        vol.Required("data"): VEHICLE,
    }
)
@callback
def ws_save(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Add a car or change one."""
    if (manager := _manager(hass, msg["entry_id"])) is None:
        connection.send_error(msg["id"], "not_found", "No wallbox set up")
        return
    vehicle_id = msg.get("vehicle_id")
    data = {k: v for k, v in msg["data"].items() if v not in (None, [])}
    name = data[CONF_NAME]
    others = [s for i, s in manager.vehicles.items() if i != vehicle_id]
    if name.casefold() in RESERVED_NAMES | {s.title.casefold() for s in others}:
        connection.send_error(msg["id"], "name_taken", "Name already in use")
        return
    if vehicle_id is None:
        used = {s.data.get(CONF_COLOR) for s in others}
        data.setdefault(CONF_COLOR, next((c for c in COLORS if c not in used), COLORS[0]))
        hass.config_entries.async_add_subentry(
            manager.entry,
            ConfigSubentry(
                data=MappingProxyType(data),
                subentry_type=SUBENTRY_VEHICLE,
                title=name,
                unique_id=None,
            ),
        )
    elif subentry := manager.vehicles.get(vehicle_id):
        if subentry.data.get(CONF_ARCHIVED):
            data[CONF_ARCHIVED] = True
        hass.config_entries.async_update_subentry(
            manager.entry, subentry, title=name, data=data
        )
    else:
        connection.send_error(msg["id"], "not_found", "Unknown car")
        return
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "carspotter/vehicle/archive",
        vol.Required("entry_id"): str,
        vol.Required("vehicle_id"): str,
        vol.Required("archived"): bool,
    }
)
@callback
def ws_archive(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Retire a car or bring it back. Its history always stays."""
    manager = _manager(hass, msg["entry_id"])
    if manager is None or (sub := manager.vehicles.get(msg["vehicle_id"])) is None:
        connection.send_error(msg["id"], "not_found", "Unknown car")
        return
    hass.config_entries.async_update_subentry(
        manager.entry, sub, data={**sub.data, CONF_ARCHIVED: msg["archived"]}
    )
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "carspotter/find_cars"})
@callback
def ws_find(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """List devices that look like an electric car, with matching entities."""
    connection.send_result(msg["id"], find_cars(hass))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "carspotter/import",
        vol.Required("entry_id"): str,
        vol.Optional("days", default=365): vol.All(int, vol.Range(1, 1500)),
        vol.Optional("cost_entity"): ENTITY,
    }
)
@websocket_api.async_response
async def ws_import(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Rebuild earlier sessions from the statistics."""
    if (manager := _manager(hass, msg["entry_id"])) is None:
        connection.send_error(msg["id"], "not_found", "No wallbox set up")
        return
    count = await async_import(hass, manager, msg["days"], msg.get("cost_entity"))
    connection.send_result(msg["id"], {"count": count})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): "carspotter/report", vol.Required("entry_id"): str}
)
@websocket_api.async_response
async def ws_report(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Load the wallbox's own report about earlier sessions."""
    if (manager := _manager(hass, msg["entry_id"])) is None:
        connection.send_error(msg["id"], "not_found", "No wallbox set up")
        return
    try:
        result = await async_report(hass, manager)
    except ReportError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], result)
