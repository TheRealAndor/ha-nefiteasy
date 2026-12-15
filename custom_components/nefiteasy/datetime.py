"""Date and time entities of the Nefit Easy: the end of the holiday."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DATETIMES, HOLIDAY_DATE_FORMAT
from .coordinator import NefitEasyConfigEntry
from .entity import NefitEntity
from .models import NefitDateTimeEntityDescription

# The thermostat stores 2000-01-01T00:00:00 when no date was ever set.
NO_DATE_BEFORE = datetime(2001, 1, 1)


def parse_holiday_date(value: object) -> datetime | None:
    """Return a date of the thermostat (local time) as an aware datetime."""
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None
    if moment < NO_DATE_BEFORE:
        return None
    return moment.replace(tzinfo=dt_util.get_default_time_zone())


def format_holiday_date(moment: datetime) -> str:
    """Return a datetime in the format and local time of the thermostat."""
    return dt_util.as_local(moment).strftime(HOLIDAY_DATE_FORMAT)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: NefitEasyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Date and time setup for nefit easy."""
    client = config_entry.runtime_data
    async_add_entities(
        NefitDateTime(description, client, config_entry.data)
        for description in DATETIMES
    )


class NefitDateTime(NefitEntity, DateTimeEntity):
    """A date and time of the thermostat, such as the end of the holiday."""

    entity_description: NefitDateTimeEntityDescription

    @property
    def native_value(self) -> datetime | None:
        """Return the date and time."""
        return parse_holiday_date(
            self.coordinator.data.get(self.entity_description.key)
        )

    async def async_set_value(self, value: datetime) -> None:
        """Write the date and time, then read it back."""
        self._client.nefit.put_value(self.get_endpoint(), format_holiday_date(value))
        self._client.nefit.get(self.get_endpoint())
