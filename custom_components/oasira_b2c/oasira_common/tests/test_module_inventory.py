import ast
import unittest
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "oasira_common"

B2C_RUNTIME_MODULES = {
    "__init__.py",
    "b2c.py",
    "alarm_control_panel.py",
    "area_manager.py",
    "auto_area.py",
    "auto_entity.py",
    "binary_sensor.py",
    "button.py",
    "config_flow.py",
    "const.py",
    "conversation.py",
    "device_stream.py",
    "device_tracker.py",
    "event.py",
    "humidity.py",
    "sensor.py",
    "sleep_mode.py",
    "smart_appliance_conversion.py",
    "switch.py",
    "virtualpowersensor.py",
}


class ModuleInventoryTest(unittest.TestCase):
    def test_complete_b2c_runtime_inventory_is_present(self):
        present = {path.name for path in PACKAGE_ROOT.glob("*.py")}
        missing = B2C_RUNTIME_MODULES - present
        self.assertFalse(missing, f"Missing shared modules: {sorted(missing)}")

    def test_package_root_only_reexports_shared_utilities(self):
        root = (PACKAGE_ROOT / "__init__.py").read_text()
        tree = ast.parse(root)

        imports = {
            node.module
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.level == 1
        }
        self.assertEqual(
            imports,
            {"calculations", "ha_helpers", "deviceclassgroupsync"},
        )

        forbidden = ("aiohttp", "voluptuous", "homeassistant")
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                self.assertFalse(any(alias.name.startswith(forbidden) for alias in node.names))
            if isinstance(node, ast.ImportFrom):
                self.assertFalse(
                    node.module is not None
                    and node.module.startswith(forbidden)
                )


if __name__ == "__main__":
    unittest.main()
