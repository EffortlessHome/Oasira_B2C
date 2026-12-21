import sys
import types
import unittest
from datetime import datetime, timedelta, timezone


binary_sensor = types.ModuleType("homeassistant.components.binary_sensor")
sensor_const = types.ModuleType("homeassistant.components.sensor.const")
group = types.ModuleType("homeassistant.components.group")
group.DOMAIN = "group"
ha_const = types.ModuleType("homeassistant.const")
ha_core = types.ModuleType("homeassistant.core")
ha_typing = types.ModuleType("homeassistant.helpers.typing")
device_registry = types.ModuleType("homeassistant.helpers.device_registry")
entity_registry = types.ModuleType("homeassistant.helpers.entity_registry")


class BinarySensorDeviceClass:
    pass


class SensorDeviceClass:
    ILLUMINANCE = "illuminance"
    TEMPERATURE = "temperature"
    HUMIDITY = "humidity"


class State:
    def __init__(self, entity_id, state, last_updated=None):
        self.entity_id = entity_id
        self.state = state
        self.last_updated = last_updated or datetime.now(timezone.utc)
        self.attributes = {}


class RegistryEntry:
    def __init__(self, entity_id, area_id=None, device_id=None, disabled=False, domain=None):
        self.entity_id = entity_id
        self.area_id = area_id
        self.device_id = device_id
        self.disabled = disabled
        self.domain = domain or entity_id.split(".", 1)[0]


binary_sensor.BinarySensorDeviceClass = BinarySensorDeviceClass
sensor_const.SensorDeviceClass = SensorDeviceClass
ha_const.STATE_UNAVAILABLE = "unavailable"
ha_const.STATE_UNKNOWN = "unknown"
ha_core.State = State
ha_core.HomeAssistant = object
ha_typing.StateType = object
device_registry.DeviceRegistry = object
entity_registry.EntityRegistry = object
entity_registry.RegistryEntry = RegistryEntry

modules = {
    "homeassistant": types.ModuleType("homeassistant"),
    "homeassistant.components": types.ModuleType("homeassistant.components"),
    "homeassistant.components.binary_sensor": binary_sensor,
    "homeassistant.components.sensor": types.ModuleType("homeassistant.components.sensor"),
    "homeassistant.components.sensor.const": sensor_const,
    "homeassistant.components.group": group,
    "homeassistant.const": ha_const,
    "homeassistant.core": ha_core,
    "homeassistant.helpers": types.ModuleType("homeassistant.helpers"),
    "homeassistant.helpers.typing": ha_typing,
    "homeassistant.helpers.device_registry": device_registry,
    "homeassistant.helpers.entity_registry": entity_registry,
}
sys.modules.update(modules)

from oasira_common.calculations import (
    calculate_last,
    calculate_max,
    calculate_mean,
    calculate_none,
    calculate_one,
)
from oasira_common.ha_helpers import get_area_id, is_valid_entity


class SharedCalculationsTest(unittest.TestCase):
    def test_numeric_calculations(self):
        states = [State("sensor.a", "10"), State("sensor.b", "20")]
        self.assertEqual(calculate_max(states), 20.0)
        self.assertEqual(calculate_mean(states), 15.0)

    def test_boolean_calculations(self):
        states = [State("binary_sensor.a", "on"), State("binary_sensor.b", "off")]
        self.assertTrue(calculate_one(states))
        self.assertFalse(calculate_none(states))

    def test_last_uses_most_recent_update(self):
        now = datetime.now(timezone.utc)
        states = [
            State("sensor.a", "10", now - timedelta(minutes=2)),
            State("sensor.b", "20", now),
        ]
        self.assertEqual(calculate_last(states), "20")


class SharedHaHelpersTest(unittest.TestCase):
    def test_area_inheritance_and_invalid_state(self):
        device = types.SimpleNamespace(area_id="living_room")
        registry = types.SimpleNamespace(async_get=lambda device_id: device)
        entry = RegistryEntry("sensor.a", device_id="device-a")
        hass = types.SimpleNamespace(
            states=types.SimpleNamespace(get=lambda entity_id: State(entity_id, "unavailable"))
        )
        self.assertEqual(get_area_id(entry, registry), "living_room")
        self.assertFalse(is_valid_entity(hass, entry))


if __name__ == "__main__":
    unittest.main()
