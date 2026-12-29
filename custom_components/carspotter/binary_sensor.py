"""Tells automations when to ask the user."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import CarSpotterEntity
from .manager import CarSpotterConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CarSpotterConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the binary sensor."""
    async_add_entities([NeedsAnswer(entry.runtime_data, "needs_answer")])


class NeedsAnswer(CarSpotterEntity, BinarySensorEntity):
    """On while the car is unclear."""

    @property
    def is_on(self) -> bool:
        """Whether an answer is needed."""
        return self.manager.question is not None
