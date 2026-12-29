"""Sensors: who is charging, how sure are we, energy and cost per car."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import GUEST
from .entity import CarSpotterEntity
from .manager import Manager, CarSpotterConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CarSpotterConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the sensors."""
    manager = entry.runtime_data
    async_add_entities(
        [
            VehicleSensor(manager, "vehicle"),
            ProbabilitySensor(manager, "probability"),
            HitRateSensor(manager, "hit_rate"),
            EnergySensor(manager, "unassigned_energy"),
        ]
    )
    for vehicle in manager.vehicles:
        async_add_entities(
            [
                EnergySensor(manager, "energy", vehicle),
                CostSensor(manager, "cost", vehicle),
            ],
            config_subentry_id=vehicle,
        )


class VehicleSensor(CarSpotterEntity, SensorEntity):
    """Name of the car at the wallbox."""

    @property
    def native_value(self) -> str | None:
        """Confirmed car, else the best guess."""
        session = self.manager.active
        if session is None:
            return "none"
        who = session.answer or session.guess
        return "guest" if who == GUEST else self.manager.name(who)

    @property
    def extra_state_attributes(self) -> dict:
        """Explain the verdict."""
        session, verdict = self.manager.active, self.manager.verdict
        if session is None or verdict is None:
            return {}
        return {
            "confirmed": session.answer is not None,
            "certain": session.vehicle is not None,
            "candidates": {
                self.manager.name(v) or "guest": round(100 * share)
                for v, share in sorted(verdict.all.items(), key=lambda i: -i[1])
            },
            "reasons": {
                self.manager.name(v): why
                for v, why in verdict.reasons.items()
                if v != GUEST
            },
        }


class ProbabilitySensor(CarSpotterEntity, SensorEntity):
    """How sure we are."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float | None:
        """Probability of the guess, 100 once confirmed."""
        if (session := self.manager.active) is None:
            return None
        return 100 if session.answer else round(100 * session.probability, 1)


class HitRateSensor(CarSpotterEntity, SensorEntity):
    """How often the guess was right."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float | None:
        """Hit rate over all answered sessions."""
        return self.manager.hit_rate


class EnergySensor(CarSpotterEntity, SensorEntity):
    """Energy charged by one car. A correction may lower it, hence TOTAL.

    Imported sessions stay out: months of energy at once would look like a gigantic
    charge in the statistics. The card shows them.
    """

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 1

    @property
    def native_value(self) -> float:
        """Sum over all sessions of this car."""
        total = 0.0
        for s in self.manager.booked(self.vehicle):
            # The running session in coarse steps, else every reading of the
            # wallbox would fill the database.
            if not s.imported:
                total += s.energy_kwh if s.end else round(s.energy_kwh, 1)
        return round(total, 3)


class CostSensor(CarSpotterEntity, SensorEntity):
    """Money spent on one car."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 2

    def __init__(self, manager: Manager, key: str, vehicle: str) -> None:
        super().__init__(manager, key, vehicle)
        self._attr_native_unit_of_measurement = manager.hass.config.currency

    @property
    def native_value(self) -> float:
        """Sum over all sessions of this car."""
        booked = self.manager.booked(self.vehicle)
        return round(sum(s.cost or 0 for s in booked if not s.imported), 2)
