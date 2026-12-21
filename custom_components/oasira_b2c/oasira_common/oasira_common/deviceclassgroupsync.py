"""Synchronize Home Assistant entities by device class into groups."""

import logging

from homeassistant.components.group import DOMAIN as GROUP_DOMAIN
from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


class DeviceClassGroupSync:
    """Synchronize matching entities into a Home Assistant group."""

    def __init__(self, hass: HomeAssistant, group_name: str, device_class: str) -> None:
        self.hass = hass
        self.group_name = group_name
        self.device_class = device_class

    async def find_and_sync_devices(self) -> None:
        """Find matching entities and update the group."""
        matching_entities = [
            state.entity_id
            for state in self.hass.states.async_all()
            if state.attributes.get("device_class") == self.device_class
            and "group_sensor" not in state.entity_id
        ]

        await self.hass.services.async_call(
            GROUP_DOMAIN,
            "set",
            {
                "object_id": self.group_name,
                "name": f"{self.device_class} Group",
                "entities": matching_entities,
            },
        )

        _LOGGER.debug(
            "Synced %d entities to group %s",
            len(matching_entities),
            self.group_name,
        )


async def async_setup_devicegroup(hass: HomeAssistant) -> bool:
    """Create the standard Oasira device-class groups."""
    groups = (
        ("smokealarm_sensors_group", "smoke"),
        ("carbon_monoxide_sensors_group", "carbon_monoxide"),
        ("door_sensors_group", "door"),
        ("window_sensors_group", "window"),
        ("moisture_sensors_group", "moisture"),
        ("sound_sensors_group", "sound"),
        ("vibration_sensors_group", "vibration"),
        ("humidity_sensors_group", "humidity"),
        ("temperature_sensors_group", "temperature"),
    )

    for group_name, device_class in groups:
        await DeviceClassGroupSync(hass, group_name, device_class).find_and_sync_devices()

    return True
