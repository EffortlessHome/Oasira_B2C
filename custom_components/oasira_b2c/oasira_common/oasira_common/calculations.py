"""Perform calculations based on Home Assistant entity states."""

from __future__ import annotations

from collections.abc import Callable
from statistics import mean, median

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor.const import SensorDeviceClass
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import State
from homeassistant.helpers.typing import StateType

CALCULATE_MAX = "max"
CALCULATE_MIN = "min"
CALCULATE_MEAN = "mean"
CALCULATE_MEDIAN = "median"
CALCULATE_LAST = "last"
CALCULATE_ALL = "all"
CALCULATE_ONE = "one"
CALCULATE_NONE = "none"


def is_float(state: State) -> bool:
    """Check if a state contains a numeric value."""
    try:
        float(state.state)
        return True
    except (TypeError, ValueError):
        return False


def is_bool(state: State) -> bool:
    """Check if a state contains a boolean value."""
    if isinstance(state.state, bool):
        return True
    return state.state in ("on", "yes", "true", "1", True, 1)


def calculate_max(states: list[State]) -> StateType:
    values = [float(state.state) for state in states if is_float(state)]
    return max(values) if values else STATE_UNKNOWN


def calculate_min(states: list[State]) -> StateType:
    values = [float(state.state) for state in states if is_float(state)]
    return min(values) if values else STATE_UNKNOWN


def calculate_mean(states: list[State]) -> StateType:
    values = [float(state.state) for state in states if is_float(state)]
    return mean(values) if values else STATE_UNKNOWN


def calculate_median(states: list[State]) -> StateType:
    values = [float(state.state) for state in states if is_float(state)]
    return median(values) if values else STATE_UNKNOWN


def calculate_all(states: list[State]) -> StateType:
    values = [state.state for state in states if is_bool(state)]
    if not values:
        return STATE_UNKNOWN
    return len([value for value in values if not value]) == 0


def calculate_one(states: list[State]) -> StateType:
    values = [state.state for state in states if is_bool(state)]
    if not values:
        return STATE_UNKNOWN
    return len([value for value in values if value]) > 0


def calculate_none(states: list[State]) -> StateType:
    values = [state.state for state in states if is_bool(state)]
    if not values:
        return STATE_UNKNOWN
    return len([value for value in values if value]) == 0


def calculate_last(states: list[State]) -> StateType:
    values = [
        state
        for state in states
        if state.state is not None
        and state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE)
    ]
    if not values:
        return STATE_UNKNOWN
    return sorted(values, key=lambda value: value.last_updated, reverse=True)[0].state


CALCULATE = {
    CALCULATE_MAX: calculate_max,
    CALCULATE_MEAN: calculate_mean,
    CALCULATE_MIN: calculate_min,
    CALCULATE_MEDIAN: calculate_median,
    CALCULATE_ALL: calculate_all,
    CALCULATE_ONE: calculate_one,
    CALCULATE_NONE: calculate_none,
    CALCULATE_LAST: calculate_last,
}

DEFAULT_CALCULATION_ILLUMINANCE = CALCULATE_LAST
DEFAULT_CALCULATION_TEMPERATURE = CALCULATE_MEAN
DEFAULT_CALCULATION_HUMIDITY = CALCULATE_MAX


def get_calculation(
    sensor_type: SensorDeviceClass | BinarySensorDeviceClass,
) -> Callable[[list[State]], StateType] | None:
    """Get the configured calculation for a sensor device class."""
    if sensor_type == SensorDeviceClass.ILLUMINANCE:
        return CALCULATE.get(DEFAULT_CALCULATION_ILLUMINANCE)
    if sensor_type == SensorDeviceClass.TEMPERATURE:
        return CALCULATE.get(DEFAULT_CALCULATION_TEMPERATURE)
    if sensor_type == SensorDeviceClass.HUMIDITY:
        return CALCULATE.get(DEFAULT_CALCULATION_HUMIDITY)
    return None
