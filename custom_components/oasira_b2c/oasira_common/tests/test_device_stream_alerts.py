import importlib.util
import sys
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch


def load_device_stream():
    """Load the streamer with lightweight Home Assistant stubs."""
    module_names = [
        "aiohttp",
        "homeassistant",
        "homeassistant.const",
        "homeassistant.core",
        "homeassistant.helpers",
        "homeassistant.helpers.area_registry",
        "homeassistant.helpers.device_registry",
        "homeassistant.helpers.entity_registry",
        "homeassistant.helpers.storage",
        "homeassistant.helpers.aiohttp_client",
        "homeassistant.helpers.event",
        "homeassistant.util",
        "homeassistant.util.dt",
    ]
    modules = {name: types.ModuleType(name) for name in module_names}
    modules["aiohttp"].ClientTimeout = lambda **kwargs: None
    constants = modules["homeassistant.const"]
    constants.ATTR_DEVICE_CLASS = "device_class"
    constants.ATTR_FRIENDLY_NAME = "friendly_name"
    constants.ATTR_UNIT_OF_MEASUREMENT = "unit_of_measurement"
    constants.EVENT_STATE_CHANGED = "state_changed"
    constants.STATE_UNAVAILABLE = "unavailable"
    constants.STATE_UNKNOWN = "unknown"
    core = modules["homeassistant.core"]
    core.Event = core.HomeAssistant = core.State = object
    modules["homeassistant.helpers.aiohttp_client"].async_get_clientsession = lambda hass: None
    modules["homeassistant.helpers.event"].async_track_time_interval = lambda *args: None
    modules["homeassistant.util.dt"].utcnow = lambda: datetime.now(timezone.utc)
    path = Path(__file__).resolve().parents[1] / "oasira_common" / "device_stream.py"
    spec = importlib.util.spec_from_file_location("_test_device_stream", path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(module)
    return module


device_stream = load_device_stream()


class DeviceStreamAlertsTest(unittest.TestCase):
    def setUp(self):
        self.stream = device_stream.OasiraHomeDeviceStreamer.__new__(
            device_stream.OasiraHomeDeviceStreamer
        )
        self.stream._alerts = []
        self.stream._active_alerts = {}
        self.stream._readings = {}
        self.stream._last_sent = {}
        self.stream._node_id = "node"
        self.stream._home_id = "home"
        self.stream._area_name = lambda entity_id: "Kitchen"

    def state(self, device_class, value):
        return types.SimpleNamespace(
            entity_id=f"binary_sensor.{device_class}",
            state=value,
            attributes={"device_class": device_class, "friendly_name": device_class},
            last_changed=datetime(2026, 12, 21, tzinfo=timezone.utc),
        )

    def test_removed_alert_classes_still_stream_telemetry(self):
        for device_class in (
            "door", "window", "opening", "vibration", "tamper", "motion", "occupancy"
        ):
            with self.subTest(device_class=device_class):
                state = self.state(device_class, "on")
                self.stream._process_state(state, initial=False)
                self.assertIn(state.entity_id, self.stream._readings)
                self.assertTrue(self.stream._readings[state.entity_id]["value"])
        self.assertEqual(self.stream._alerts, [])
        self.assertEqual(self.stream._active_alerts, {})

    def test_remaining_alerts_activate_and_resolve(self):
        for device_class in ("smoke", "gas", "heat", "moisture", "water", "safety", "problem"):
            with self.subTest(device_class=device_class):
                on = self.state(device_class, "on")
                self.stream._process_state(on, initial=False)
                alert = self.stream._alerts[-1]
                self.assertEqual(alert["type"], device_class)
                self.assertEqual(alert["status"], "active")
                self.assertEqual(alert["severity"], "medium" if device_class == "problem" else "critical")
                self.stream._process_state(self.state(device_class, "off"), initial=False)
                resolved = self.stream._alerts[-1]
                self.assertEqual(resolved["status"], "resolved")
                self.assertEqual(resolved["external_id"], alert["external_id"])
        self.assertEqual(len(self.stream._alerts), 14)

    def test_initial_snapshot_does_not_create_alerts(self):
        self.stream._process_state(self.state("smoke", "on"), initial=True)
        self.assertEqual(self.stream._alerts, [])
        self.assertIn("binary_sensor.smoke", self.stream._readings)


if __name__ == "__main__":
    unittest.main()
