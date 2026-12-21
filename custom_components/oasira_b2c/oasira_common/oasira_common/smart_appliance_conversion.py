from __future__ import annotations

from functools import cached_property
import logging

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.helpers.typing import UndefinedType
from homeassistant.helpers.restore_state import RestoreEntity
_LOGGER: logging.Logger = logging.getLogger(__package__)


class SmartApplianceConversionSwitch(SwitchEntity, RestoreEntity):
    """Set up a SmartApplianceConversionSwitch."""

    _attr_should_poll = False

    def __init__(
        self,
        name,
        domain: str | None = None,
        integration_name: str | None = None,
    ) -> None:
        """Initialize SmartApplianceConversionSwitch."""

        self._is_on: bool = False
        self.name = name
        self._domain = domain
        self._integration_name = integration_name

    @property
    def device_info(self):
        """Return information about the device."""
        if self._domain is None or self._integration_name is None:
            return None
        return {
            "identifiers": {(self._domain, self._integration_name)},
            "name": self._integration_name,
            "manufacturer": self._integration_name,
        }

    @cached_property
    def name(self) -> str | UndefinedType | None:
        """Return the name of the entity."""
        return self.name

    @cached_property
    def device_class(self) -> SwitchDeviceClass | None:
        """Return device class."""
        return SwitchDeviceClass.SWITCH

    @cached_property
    def unique_id(self) -> str | None:
        """Return a unique ID."""
        return f"{self.name}_switch"

    @property
    def is_on(self) -> bool | None:
        """Return the state of the switch."""
        return self._is_on

    def turn_on(self, **kwargs) -> None:
        """Turn on switch."""
        self._is_on = True
        self.schedule_update_ha_state()

    def turn_off(self, **kwargs):
        """Turn off switch."""
        self._is_on = False
        self.schedule_update_ha_state()

    async def async_added_to_hass(self):
        """Restore previous state when entity is added."""
        await super().async_added_to_hass()

        if (last_state := await self.async_get_last_state()) is not None:
            self._is_on = last_state.state == "on"
