"""Actions for the user's own charging logic: ask before, report after."""

import asyncio
from datetime import datetime
from typing import Any

import voluptuous as vol

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from .const import DOMAIN, EMPTY_KWH, GUEST
from .manager import Manager

ENTRY = {vol.Optional("entry_id"): cv.string}
IDENTIFY = vol.Schema(
    {
        **ENTRY,
        vol.Optional("wait", default=0): vol.All(vol.Coerce(int), vol.Range(0, 600)),
        vol.Optional("target_soc", default=100): vol.All(
            vol.Coerce(float), vol.Range(1, 100)
        ),
    }
)
REPORT = vol.Schema(
    {
        **ENTRY,
        vol.Optional("session"): vol.Any(None, cv.string),
        vol.Optional("vehicle"): vol.Any(None, cv.string),
        vol.Optional("energy_kwh"): vol.All(vol.Coerce(float), vol.Range(0, 500)),
        vol.Optional("cost"): vol.All(vol.Coerce(float), vol.Range(-1000, 1000)),
    }
)
SESSIONS = vol.Schema(
    {
        **ENTRY,
        vol.Optional("vehicle"): cv.string,
        vol.Optional("start"): cv.datetime,
        vol.Optional("end"): cv.datetime,
    }
)
ASSIGN = vol.Schema(
    {
        **ENTRY,
        vol.Required("vehicle"): cv.string,
        vol.Optional("start"): cv.datetime,
        vol.Optional("end"): cv.datetime,
        vol.Optional("max_kwh"): vol.All(vol.Coerce(float), vol.Range(0, 500)),
    }
)
NOTHING = dict.fromkeys(
    (
        "session", "vehicle", "vehicle_id", "soc", "capacity_kwh", "max_kw",
        "energy_needed_kwh", "energy_kwh", "cost", "price_per_kwh",
    )
) | {"plugged": False, "certain": False, "confirmed": False, "probability": 0}


def _error(key: str) -> ServiceValidationError:
    return ServiceValidationError(translation_domain=DOMAIN, translation_key=key)


@callback
def async_setup(hass: HomeAssistant) -> None:
    """Register the actions."""

    def manager_of(call: ServiceCall) -> Manager:
        managers = hass.data[DOMAIN]["managers"]
        if entry_id := call.data.get("entry_id"):
            found = [managers[entry_id]] if entry_id in managers else []
        elif session := call.data.get("session"):
            found = [m for m in managers.values() if m.find(session)]
            if managers and not found:
                raise _error("unknown_session")
        else:
            found = list(managers.values())
        if len(found) != 1:
            raise _error("several_wallboxes" if found else "no_wallbox")
        return found[0]

    def vehicle_id(manager: Manager, name: str | None) -> str | None:
        """Accept the name or the id of a car."""
        if not name:
            return None
        if name.casefold() in (GUEST, "gast"):
            return GUEST
        for key, sub in manager.vehicles.items():
            if name in (key, sub.title) or name.casefold() == sub.title.casefold():
                return key
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="unknown_car",
            translation_placeholders={"vehicle": name},
        )

    async def identify(call: ServiceCall) -> ServiceResponse:
        """Which car is it? Optionally wait until we are certain."""
        # A changed car reloads the entry, so always ask for the current manager.
        news, signal = asyncio.Event(), manager_of(call).signal

        @callback
        def wake() -> None:
            news.set()

        def certain() -> bool:
            for manager in hass.data[DOMAIN]["managers"].values():
                if manager.signal == signal and manager.active:
                    return manager.active.vehicle is not None
            return False

        stop = async_dispatcher_connect(hass, signal, wake)
        try:
            if call.data["wait"]:
                async with asyncio.timeout(call.data["wait"]):
                    while not certain():
                        news.clear()
                        await news.wait()
        except TimeoutError:
            pass
        finally:
            stop()
        manager = manager_of(call)
        if manager.active is None:
            return {**NOTHING, "wallbox": manager.entry.title}
        return manager.details(manager.active, call.data["target_soc"])

    async def report(call: ServiceCall) -> ServiceResponse:
        """Take over verified values and return the finished session."""
        manager = manager_of(call)
        session = manager.report(
            vehicle_id(manager, call.data.get("vehicle")),
            call.data.get("energy_kwh"),
            call.data.get("cost"),
            call.data.get("session"),
        )
        if session is None and call.data.get("session"):
            raise _error("unknown_session")
        if session is None:
            return {**NOTHING, "wallbox": manager.entry.title}
        return manager.details(session)

    async def assign_open(call: ServiceCall) -> ServiceResponse:
        """Assign all open sessions of a period to one car."""
        manager = manager_of(call)
        start, end = call.data.get("start"), call.data.get("end")
        count = manager.answer_open(
            vehicle_id(manager, call.data["vehicle"]),
            dt_util.as_utc(start) if start else None,
            dt_util.as_utc(end) if end else None,
            call.data.get("max_kwh"),
        )
        return {"count": count}

    async def get_sessions(call: ServiceCall) -> ServiceResponse:
        """Sessions and totals of a period, by default the current month."""
        manager = manager_of(call)
        first = dt_util.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        start = dt_util.as_utc(call.data.get("start") or first)
        end = dt_util.as_utc(call.data.get("end") or dt_util.now())
        wanted = vehicle_id(manager, call.data.get("vehicle"))
        rows: list[dict[str, Any]] = [
            {
                "start": s.start,
                "end": s.end,
                "vehicle": GUEST if s.vehicle == GUEST else manager.name(s.vehicle),
                "energy_kwh": round(s.energy_kwh, 3),
                "cost": None if s.cost is None else round(s.cost, 2),
            }
            for s in manager.sessions
            if start <= datetime.fromisoformat(s.start) <= end
            and s.energy_kwh >= EMPTY_KWH
            and wanted in (None, s.vehicle)
        ]
        return {
            "sessions": rows,
            "count": len(rows),
            "energy_kwh": round(sum(r["energy_kwh"] for r in rows), 3),
            "cost": round(sum(r["cost"] or 0 for r in rows), 2),
        }

    for name, handler, schema, mode in (
        ("identify", identify, IDENTIFY, SupportsResponse.ONLY),
        ("report", report, REPORT, SupportsResponse.OPTIONAL),
        ("assign_open", assign_open, ASSIGN, SupportsResponse.OPTIONAL),
        ("get_sessions", get_sessions, SESSIONS, SupportsResponse.ONLY),
    ):
        hass.services.async_register(
            DOMAIN, name, handler, schema, supports_response=mode
        )
