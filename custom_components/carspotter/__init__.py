"""CarSpotter finds out which car is charging at the wallbox."""

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from . import api, services
from .const import CARD_URL, DOMAIN
from .manager import CarSpotterConfigEntry, Manager, guard_start

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.SELECT, Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Offer the dashboard card and its interface."""
    hass.data.setdefault(DOMAIN, {})["managers"] = {}
    api.async_setup(hass)
    services.async_setup(hass)
    card = Path(__file__).parent / "www" / "carspotter-card.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(card), False)]
    )
    version = (await async_get_integration(hass, DOMAIN)).version
    add_extra_js_url(hass, f"{CARD_URL}?v={version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CarSpotterConfigEntry) -> bool:
    """Set up one wallbox."""
    guard_start(hass)
    manager = entry.runtime_data = Manager(hass, entry)
    await manager.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    # From here on the card and the actions find this manager.
    hass.data[DOMAIN]["managers"][entry.entry_id] = manager
    async_dispatcher_send(hass, manager.signal)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CarSpotterConfigEntry) -> bool:
    """Unload one wallbox."""
    hass.data[DOMAIN]["managers"].pop(entry.entry_id, None)
    await entry.runtime_data.async_stop()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: CarSpotterConfigEntry) -> None:
    """Delete the session book together with the wallbox."""
    await Manager(hass, entry).async_remove()


async def _async_reload(hass: HomeAssistant, entry: CarSpotterConfigEntry) -> None:
    """Reload after vehicles were added, changed or removed."""
    await hass.config_entries.async_reload(entry.entry_id)
