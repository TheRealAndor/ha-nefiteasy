"""Tests of the holiday mode of the nefiteasy integration."""

from datetime import datetime, timedelta

from homeassistant.components.datetime import (
    ATTR_DATETIME,
    DOMAIN as DATETIME_DOMAIN,
    SERVICE_SET_VALUE as DATETIME_SET_VALUE,
)
from homeassistant.components.number import (
    ATTR_VALUE,
    DOMAIN as NUMBER_DOMAIN,
    SERVICE_SET_VALUE as NUMBER_SET_VALUE,
)
from homeassistant.components.switch import (
    DOMAIN as SWITCH_DOMAIN,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
)
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest

from custom_components.nefiteasy.datetime import (
    format_holiday_date,
    parse_holiday_date,
)

H = "/heatingCircuits/hc1/holidayMode/"
SWITCH = "switch.nefiteasy_123456789_holiday_mode"
END = "datetime.nefiteasy_123456789_holiday_end"
TEMPERATURE = "number.nefiteasy_123456789_holiday_temperature"


@pytest.fixture
async def nefit_holiday_wrapper(nefit_config, hass):
    """Enable the holiday end and temperature before setup."""
    entity_registry = er.async_get(hass)
    for domain, key, name in (
        ("datetime", "holiday_end", "Holiday end"),
        ("number", "holiday_temperature", "Holiday temperature"),
    ):
        entity_registry.async_get_or_create(
            domain=domain,
            platform="nefiteasy",
            unique_id=f"123456789_{key}",
            config_entry=nefit_config,
            original_name=name,
        )


async def _call(hass: HomeAssistant, domain: str, service: str, data: dict) -> None:
    await hass.services.async_call(domain, service, data, blocking=True)
    await hass.async_block_till_done()


def test_parse_holiday_date():
    """Test the dates of the thermostat are local time, 2000 means none."""
    assert parse_holiday_date("2000-01-01T00:00:00") is None
    assert parse_holiday_date(None) is None
    assert parse_holiday_date("garbage") is None

    moment = parse_holiday_date("2026-11-24T11:00:00")
    assert moment.tzinfo is not None
    assert format_holiday_date(moment) == "2026-11-24T11:00:00"


async def test_holiday_mode_until_turned_off(
    hass: HomeAssistant, nefit_switch_wrapper, nefit_holiday_wrapper, nefit_wrapper
):
    """Test turning on writes the dates and activated, not only status.

    Writing only status ended the holiday after about 30 seconds
    (ksya#173); without an end date in the future the thermostat refuses
    activated.
    """
    client = nefit_wrapper
    assert hass.states.get(SWITCH).state == "off"
    assert hass.states.get(END).state == STATE_UNKNOWN

    before = dt_util.now().replace(second=0, microsecond=0)
    await _call(hass, SWITCH_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: SWITCH})

    assert client.data[H + "activated"]["value"] == "on"
    assert client.data[H + "end"]["value"] == "2099-12-31T23:59:00"
    start = parse_holiday_date(client.data[H + "start"]["value"])
    assert before <= start <= dt_util.now()

    state = hass.states.get(SWITCH)
    assert state.state == "on"
    assert state.attributes["end"].startswith("2099-12-31T23:59:00")

    await _call(hass, SWITCH_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: SWITCH})

    assert client.data[H + "activated"]["value"] == "off"
    assert client.data[H + "status"]["value"] == "off"
    # Like the app, turning off keeps the dates.
    assert client.data[H + "end"]["value"] == "2099-12-31T23:59:00"
    assert hass.states.get(SWITCH).state == "off"


async def test_holiday_mode_until_end_date(
    hass: HomeAssistant, nefit_switch_wrapper, nefit_holiday_wrapper, nefit_wrapper
):
    """Test a future end date set beforehand is kept."""
    client = nefit_wrapper
    end = (dt_util.now() + timedelta(days=3)).replace(second=0, microsecond=0)

    await _call(
        hass,
        DATETIME_DOMAIN,
        DATETIME_SET_VALUE,
        {ATTR_ENTITY_ID: END, ATTR_DATETIME: end},
    )
    assert client.data[H + "end"]["value"] == format_holiday_date(end)
    assert datetime.fromisoformat(hass.states.get(END).state) == end

    await _call(hass, SWITCH_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: SWITCH})

    assert client.data[H + "activated"]["value"] == "on"
    assert client.data[H + "end"]["value"] == format_holiday_date(end)


async def test_holiday_mode_unavailable_in_manual_mode(
    hass: HomeAssistant, nefit_config, nefit_switch_wrapper, nefit_wrapper
):
    """Test the switch is unavailable in the manual mode, like in the app."""
    assert hass.states.get(SWITCH).state == "off"

    nefit_wrapper.set_usermode("manual")
    await nefit_config.runtime_data.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get(SWITCH).state == STATE_UNAVAILABLE


async def test_holiday_temperature(
    hass: HomeAssistant, nefit_holiday_wrapper, nefit_wrapper
):
    """Test the holiday temperature can be read and set."""
    state = hass.states.get(TEMPERATURE)
    assert float(state.state) == 10.0
    assert state.attributes["unit_of_measurement"] == "°C"

    await _call(
        hass,
        NUMBER_DOMAIN,
        NUMBER_SET_VALUE,
        {ATTR_ENTITY_ID: TEMPERATURE, ATTR_VALUE: 12.5},
    )
    assert nefit_wrapper.data[H + "temperature"]["value"] == 12.5
    assert float(hass.states.get(TEMPERATURE).state) == 12.5
