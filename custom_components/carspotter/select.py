"""Lets the user answer or correct the guess."""

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import GUEST
from .entity import CarSpotterEntity
from .manager import CarSpotterConfigEntry

AUTOMATIC = "automatic"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CarSpotterConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the select."""
    async_add_entities([AnswerSelect(entry.runtime_data, "answer")])


class AnswerSelect(CarSpotterEntity, SelectEntity):
    """Answer for the session in question, else for the latest one."""

    @property
    def options(self) -> list[str]:
        """Automatic, all cars, guest."""
        cars = dict.fromkeys(self.manager.candidates)
        # An archived car stays selectable as long as it is the current answer.
        subject = self.manager.subject
        if subject and subject.answer in self.manager.vehicles:
            cars[subject.answer] = None
        return [AUTOMATIC, *map(self.manager.name, cars), GUEST]

    @property
    def current_option(self) -> str | None:
        """Current answer."""
        answer = self.manager.subject.answer if self.manager.subject else None
        if answer is None:
            return AUTOMATIC
        return GUEST if answer == GUEST else self.manager.name(answer)

    @property
    def extra_state_attributes(self) -> dict:
        """Tell which session the answer is for."""
        if (subject := self.manager.subject) is None:
            return {}
        return {"session": subject.start, "energy_kwh": round(subject.energy_kwh, 1)}

    async def async_select_option(self, option: str) -> None:
        """Hand the answer to the manager."""
        ids = {self.manager.name(v): v for v in self.manager.vehicles}
        self.manager.answer({AUTOMATIC: None, GUEST: GUEST, **ids}[option])
