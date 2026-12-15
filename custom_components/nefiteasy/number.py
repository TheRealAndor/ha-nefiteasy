"""Support for Bosch home thermostats."""

from __future__ import annotations

import logging
from types import MappingProxyType
from typing import Any

from homeassistant.components.number import NumberEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import NUMBERS
from .coordinator import NefitEasy, NefitEasyConfigEntry
from .entity import NefitEntity
from .models import NefitNumberEntityDescription

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: NefitEasyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Switch setup for nefit easy."""
    entities: list[NefitEntity] = []

    client = config_entry.runtime_data
    data = config_entry.data

    for description in NUMBERS:
        entities.append(NefitNumber(description, client, data))

    async_add_entities(entities, True)


class NefitNumber(NefitEntity, NumberEntity):
    """Representation of a NefitSwitch entity."""

    entity_description: NefitNumberEntityDescription

    def __init__(
        self,
        entity_description: NefitNumberEntityDescription,
        client: NefitEasy,
        data: MappingProxyType[str, Any],
    ) -> None:
        """Init Nefit Switch."""
        super().__init__(entity_description, client, data)

        if entity_description.native_min_value is not None:
            self._attr_native_min_value = entity_description.native_min_value
        if entity_description.native_max_value is not None:
            self._attr_native_max_value = entity_description.native_max_value
        if entity_description.native_step is not None:
            self._attr_native_step = entity_description.native_step
        if entity_description.unit is not None:
            self._attr_native_unit_of_measurement = entity_description.unit

    @property
    def native_value(self) -> float | None:
        """Return the entity value to represent the entity state."""
        return self.coordinator.data.get(self.entity_description.key)

    async def async_set_native_value(self, value: float) -> None:
        """Update the current value."""
        self._client.nefit.put_value(self.get_endpoint(), value)
        # Read it back, so the new value shows before the next poll.
        self._client.nefit.get(self.get_endpoint())
