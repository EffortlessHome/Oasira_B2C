"""Virtual power sensors for approximating device/home power usage."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from random import uniform
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN, NAME

ENERGY_UPDATE_INTERVAL = timedelta(minutes=1)


def _sanitize_unique_id(value: str) -> str:
    """Normalize a string for unique ID usage."""
    return "_".join(
        filter(None, [
            char if char.isalnum() or char == "_" else "_"
            for char in value.lower()
        ])
    ).strip("_")

_LOGGER = logging.getLogger(__name__)


def _is_entity_active(entity_id: str, state: Any) -> bool:
    """Return whether a source entity is actively consuming estimated power."""
    state_value = str(state.state).lower()
    if entity_id.startswith("media_player."):
        return state_value == "playing"
    if entity_id.startswith("vacuum."):
        return state_value == "cleaning"
    if entity_id.startswith("climate."):
        hvac_action = state.attributes.get("hvac_action", "")
        return str(hvac_action).lower() in {"heating", "cooling"}

    return state_value not in {
        "off",
        "idle",
        "standby",
        "unknown",
        "unavailable",
        "not_home",
        "none",
    }


class VirtualPowerSensor(SensorEntity, RestoreEntity):
    """Representation of a Virtual Power Sensor."""

    # Device Type	Approx. Wattage
    # LED Bulb	5 - 15 W
    # Incandescent Bulb	40 - 100 W
    # Smart Plug (idle)	1 - 2 W
    # Ceiling Fan	50 - 75 W
    # Laptop Charger	30 - 60 W
    # Desktop Computer	100 - 250 W
    # TV (LED/LCD)	50 - 150 W
    # Refrigerator	100 - 800 W
    # Air Conditioner	1,000 - 2,500 W
    # Heater	1,000 - 1,500 W
    # Router	5 - 15

    _attr_should_poll = False
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = "measurement"

    def __init__(
        self,
        hass: HomeAssistant,
        entity_id: str,
        watts: float,
        profile_name: str | None = None,
        profile_key: str | None = None,
        wattage_override: float | None = None,
    ):
        self.hass = hass
        self._entity_id = entity_id

        self._attr_device_class = SensorDeviceClass.POWER

        name = profile_name or entity_id.split(".")[-1]
        unique_source = profile_key or entity_id
        self._attr_name = f"{name}_virtual_power"
        self._attr_unique_id = f"virtual_power_{_sanitize_unique_id(unique_source)}"
        self._state = 0.0  # Default power usage in watts
        # Use override if provided, otherwise use the configured wattage
        self._watts = float(wattage_override) if wattage_override is not None else float(watts)

    @property
    def name(self):
        """Return the name of the sensor."""
        return self._attr_name

    @property
    def unique_id(self):
        """Return a unique ID."""
        return self._attr_unique_id

    @property
    def state(self):
        """Return the state of the sensor."""
        return self._state

    @property
    def device_info(self):
        """Return information about the device."""
        return {
            "identifiers": {(DOMAIN, NAME)},
            "name": NAME,
            "manufacturer": NAME,
        }

    @property
    def unit_of_measurement(self):
        """Return the unit of measurement."""
        return "W"

    async def async_update_virtual_power(self):
        """Update the power consumption based on the linked entity's state."""
        state = self.hass.states.get(self._entity_id)

        if state:
            active = _is_entity_active(self._entity_id, state)
            _LOGGER.info(
                "[VirtualPowerSensor] Entity: %s, State: %s, Active: %s, Configured Watts: %s",
                self._entity_id,
                state.state,
                active,
                self._watts,
            )
            self._state = self._watts if active else 0.0
            _LOGGER.debug(
                "[VirtualPowerSensor] Setting power for %s to %sW (entity state: %s)",
                self._entity_id,
                self._state,
                state.state,
            )
        else:
            _LOGGER.warning(
                "[VirtualPowerSensor] No state found for entity: %s. Setting power to 0W.",
                self._entity_id,
            )
            self._state = 0.0

        self.async_write_ha_state()

    async def async_added_to_hass(self):
        """Register callbacks when the sensor is added to Home Assistant and restore state."""
        await super().async_added_to_hass()

        # Restore previous state if available
        if (last_state := await self.async_get_last_state()) is not None:
            try:
                self._state = float(last_state.state)
            except (TypeError, ValueError):
                self._state = 0.0

        _LOGGER.info(
            "[VirtualPowerSensor] Registering state change callback for entity: %s",
            self._entity_id,
        )
        self._unsubscribe = async_track_state_change_event(
            self.hass,
            [self._entity_id],
            lambda *_: self.hass.loop.call_soon_threadsafe(
                lambda: self.hass.async_create_task(self.async_update_virtual_power())
            ),
        )
        await self.async_update_virtual_power()

    async def async_will_remove_from_hass(self):
        """Clean up callbacks when the entity is removed."""
        if hasattr(self, '_unsubscribe') and self._unsubscribe:
            self._unsubscribe()
        await super().async_will_remove_from_hass()


class VirtualPowerSensorAlwaysOn(SensorEntity, RestoreEntity):
    """Representation of a Virtual Power Sensor."""

    _attr_should_poll = False
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = "measurement"

    def __init__(
        self,
        hass: HomeAssistant,
        entity_id: str,
        watts: float,
        profile_key: str | None = None,
        wattage_override: float | None = None,
    ):
        self.hass = hass
        self._entity_id = entity_id
        unique_source = profile_key or entity_id
        safe_name = entity_id.lower().replace(" ", "_")
        self._attr_name = f"{entity_id}_virtual_power"
        self._attr_unique_id = f"virtual_power_{_sanitize_unique_id(unique_source)}"
        self._state = float(wattage_override) if wattage_override is not None else float(watts)
        self._watts = float(wattage_override) if wattage_override is not None else float(watts)

    @property
    def name(self):
        """Return the name of the sensor."""
        return self._attr_name

    @property
    def unique_id(self):
        """Return a unique ID."""
        return self._attr_unique_id

    @property
    def device_info(self):
        """Return information about the device."""
        return {
            "identifiers": {(DOMAIN, NAME)},
            "name": NAME,
            "manufacturer": NAME,
        }

    @property
    def state(self):
        """Return the state of the sensor."""
        return self._state

    @property
    def unit_of_measurement(self):
        """Return the unit of measurement."""
        return "W"

    @callback
    def update_virtual_power(self):
        """Update the power consumption based on the linked entity's state."""
        self._state = self._watts
        self.async_write_ha_state()

    async def async_added_to_hass(self):
        """Register callbacks when the sensor is added to Home Assistant and restore state."""
        await super().async_added_to_hass()

        # Restore previous state if available
        if (last_state := await self.async_get_last_state()) is not None:
            try:
                self._state = float(last_state.state)
            except (TypeError, ValueError):
                self._state = self._watts

        self.update_virtual_power()

    async def async_will_remove_from_hass(self):
        """Clean up callbacks when the entity is removed."""
        await super().async_will_remove_from_hass()


class VirtualEnergySensor(SensorEntity, RestoreEntity):
    """Track estimated energy consumption for one virtual power profile."""

    _attr_should_poll = False
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = "total_increasing"

    def __init__(
        self,
        hass: HomeAssistant,
        name: str,
        watts: float,
        profile_key: str,
        entity_id: str | None = None,
        always_on: bool = False,
    ) -> None:
        """Initialize the profile energy sensor."""
        self.hass = hass
        self._watts = float(watts)
        self._entity_id = entity_id
        self._always_on = always_on
        self._active = always_on
        self._state = 0.0
        self._last_update: datetime | None = None
        self._unsubscribers: list[Any] = []
        self._attr_name = f"{name}_virtual_energy"
        self._attr_unique_id = (
            f"virtual_energy_{_sanitize_unique_id(profile_key)}"
        )

    @property
    def native_value(self) -> float:
        """Return accumulated energy in kWh."""
        return self._state

    @property
    def native_unit_of_measurement(self) -> str:
        """Return the energy unit."""
        return "kWh"

    @property
    def device_info(self) -> dict[str, Any]:
        """Group virtual energy sensors under the Oasira device."""
        return {
            "identifiers": {(DOMAIN, NAME)},
            "name": NAME,
            "manufacturer": NAME,
        }

    def _async_accumulate(self, now: datetime) -> None:
        """Integrate estimated watts over the elapsed interval."""
        if self._last_update is not None and self._active:
            elapsed_seconds = max((now - self._last_update).total_seconds(), 0)
            self._state += self._watts * elapsed_seconds / 3_600_000
        self._last_update = now

    @callback
    def _async_update_energy(self, now: datetime) -> None:
        """Update energy on a timer tick."""
        self._async_accumulate(now)
        self.async_write_ha_state()

    @callback
    def _async_source_state_changed(self, event) -> None:
        """Integrate to a source state change and update whether it is active."""
        self._async_accumulate(dt_util.utcnow())
        new_state = event.data.get("new_state")
        self._active = bool(
            new_state
            and _is_entity_active(self._entity_id, new_state)
        )
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Restore accumulated energy and start tracking this profile."""
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is not None:
            try:
                self._state = max(float(last_state.state), 0.0)
            except (TypeError, ValueError):
                self._state = 0.0

        self._last_update = dt_util.utcnow()
        if self._always_on:
            self._active = True
        elif self._entity_id:
            source_state = self.hass.states.get(self._entity_id)
            self._active = bool(
                source_state
                and _is_entity_active(self._entity_id, source_state)
            )
            self._unsubscribers.append(
                async_track_state_change_event(
                    self.hass,
                    [self._entity_id],
                    self._async_source_state_changed,
                )
            )

        self._unsubscribers.append(
            async_track_time_interval(
                self.hass,
                self._async_update_energy,
                ENERGY_UPDATE_INTERVAL,
            )
        )
        self.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        """Remove state and timer listeners."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers.clear()
        await super().async_will_remove_from_hass()


class FakeDeviceVirtualPowerSensor(SensorEntity, RestoreEntity):
    """Representation of a fake device virtual power sensor."""

    def __init__(self, device_type: str, min_wattage: float, max_wattage: float):
        """Initialize the virtual power sensor."""
        self._device_type = device_type
        self._min_wattage = min_wattage
        self._max_wattage = max_wattage
        entity_id = f"sensor.{device_type.lower().replace(' ', '_')}_power"
        self._entity_id = entity_id
        self._attr_name = f"{entity_id}_virtual_power"
        self._attr_unique_id = f"virtual_power_{_sanitize_unique_id(entity_id)}"
        self._state = None

    @property
    def name(self):
        """Return the name of the sensor."""
        return f"{self._device_type} Power"

    @property
    def unique_id(self):
        """Return a unique ID."""
        return self._attr_unique_id

    @property
    def device_info(self):
        """Return information about the device."""
        return {
            "identifiers": {(DOMAIN, NAME)},
            "name": NAME,
            "manufacturer": NAME,
        }

    @property
    def state(self):
        """Return the current power usage."""
        return self._state

    @property
    def unit_of_measurement(self):
        """Return the unit of measurement."""
        return "W"

    def update(self):
        """Simulate a power usage value."""
        self._state = round(uniform(self._min_wattage, self._max_wattage), 2)

    async def async_added_to_hass(self):
        """Restore previous state when entity is added."""
        await super().async_added_to_hass()

        if (last_state := await self.async_get_last_state()) is not None:
            try:
                self._state = float(last_state.state)
            except (TypeError, ValueError):
                self._state = None
