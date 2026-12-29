import logging
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigSubentryData
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_component

from custom_components.carspotter.const import DOMAIN

from .helpers import E, P, W, box


class _Errors(logging.Handler):
    """Home Assistant swallows exceptions in listeners. Tests must not."""

    def __init__(self):
        super().__init__(logging.ERROR)
        self.found = []

    def emit(self, record):
        # Refusing a wrong request is right, everything else is not.
        if "Error handling message" not in record.getMessage():
            self.found.append(self.format(record))


@pytest.fixture(autouse=True)
def _no_hidden_errors():
    handler = _Errors(); logging.getLogger().addHandler(handler)
    yield
    logging.getLogger().removeHandler(handler)
    assert not handler.found, handler.found[0]


@pytest.fixture(autouse=True)
def _custom(recorder_mock, enable_custom_integrations, hass):
    mock_component(hass, "frontend")
    with patch("custom_components.carspotter.add_extra_js_url"):
        yield


@pytest.fixture
async def entry(hass):
    box(hass, "off", 0, 100)
    hass.states.async_set("sensor.price", 30, {"unit_of_measurement": "ct/kWh"})
    hass.states.async_set("sensor.a_status", "not_plugged")
    hass.states.async_set("sensor.a_soc", 40)
    e = MockConfigEntry(domain=DOMAIN, title="Box",
        data={"plug_entity": P, "power_entity": W, "energy_entity": E, "price_entity": "sensor.price"},
        subentries_data=[
            ConfigSubentryData(subentry_id="A", subentry_type="vehicle", title="Alpha", unique_id=None,
                data={"name": "Alpha", "car_plug_entity": "sensor.a_status", "car_charging_entity": "sensor.a_status", "soc_entity": "sensor.a_soc"}),
            ConfigSubentryData(subentry_id="B", subentry_type="vehicle", title="Beta", unique_id=None, data={"name": "Beta"})])
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    return e
