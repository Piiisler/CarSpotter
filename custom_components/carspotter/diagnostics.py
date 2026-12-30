"""Data that helps to find a mistake, without names."""

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from .const import CONF_ARCHIVED, CONF_CAPACITY, CONF_MAX_KW
from .manager import CarSpotterConfigEntry

NUMBERS = (CONF_CAPACITY, CONF_MAX_KW, CONF_ARCHIVED)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: CarSpotterConfigEntry
) -> dict[str, Any]:
    """Settings, the end of the book and what CarSpotter makes of it.

    Names of cars and entities stay at home, cars are called car_1, car_2 and so on.
    """
    m = entry.runtime_data
    cars = {sub_id: f"car_{i}" for i, sub_id in enumerate(m.vehicles, 1)}

    def hide(value: Any) -> Any:
        """Put car numbers in the place of internal ids."""
        if isinstance(value, dict):
            return {cars.get(k, k): hide(v) for k, v in value.items()}
        if isinstance(value, list):
            return [hide(v) for v in value]
        return cars.get(value, value) if isinstance(value, str) else value

    return {
        "wallbox": sorted(k for k, v in entry.data.items() if v and k.endswith("_entity")),
        "cars": {
            cars[sub_id]: {k: sub.data[k] for k in NUMBERS if k in sub.data}
            | {"knows": sorted(k for k, v in sub.data.items() if v and k not in (*NUMBERS, "name", "color"))}
            for sub_id, sub in m.vehicles.items()
        },
        "readings": {
            "power": m._power(),
            "energy": m._energy(),
            "price": m._price(),
            "missing_entities": len(m._missing),
        },
        "verdict": hide(asdict(m.verdict)) if m.verdict else None,
        "hit_rate": m.hit_rate,
        "sessions": {"count": len(m.sessions), "last": [hide(asdict(s)) for s in m.sessions[-10:]]},
    }
