"""Assign many open sessions at once."""
from datetime import timedelta

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from custom_components.carspotter.manager import Session

from .helpers import box, call, status


def old(days, kwh, guess=None, cost=None):
    begin = dt_util.utcnow() - timedelta(days=days)
    return Session(start=begin.isoformat(), end=(begin + timedelta(hours=3)).isoformat(), energy_kwh=kwh, cost=cost, imported=True, finished=True, guess=guess, probability=0.95 if guess else 0)


async def test_only_open_ones_in_the_period(hass, entry):
    m = entry.runtime_data; m.replace_imported([old(40, 9), old(30, 50), old(20, 8, "A"), old(10, 7)])
    box(hass, "on", 11, 105); await hass.async_block_till_done()
    end = dt_util.now() - timedelta(days=25)
    assert await call(hass, "assign_open", vehicle="Beta", end=end, max_kwh=20) == {"count": 1}
    assert [s.vehicle for s in m.sessions] == ["B", None, "A", None, None]
    assert (await call(hass, "assign_open", vehicle="Beta"))["count"] == 2  # not the running one
    assert m.active.vehicle is None and m.sessions[2].vehicle == "A"
    with pytest.raises(ServiceValidationError): await call(hass, "assign_open", vehicle="Nobody")


async def test_card_assigns_a_list(hass, hass_ws_client, entry):
    m = entry.runtime_data; m.replace_imported([old(40, 9), old(30, 8)]); ws = await hass_ws_client(hass)
    for vehicle, ok in (("B", True), ("nobody", False)):
        await ws.send_json_auto_id({"type": "carspotter/assign_open", "entry_id": entry.entry_id, "sessions": [m.sessions[0].start], "vehicle": vehicle})
        assert (await ws.receive_json())["success"] is ok
    assert [s.vehicle for s in m.sessions] == ["B", None]


async def test_import_without_costs_keeps_known_costs(hass, entry):
    m = entry.runtime_data; a, b = old(40, 9, cost=3.0), old(30, 8, cost=2.0); m.replace_imported([a, b])
    again = [Session.load({**s.__dict__, "cost": c}) for s, c in ((a, None), (b, 2.5))]
    m.replace_imported(again); assert [s.cost for s in m.sessions] == [3.0, 2.5]
