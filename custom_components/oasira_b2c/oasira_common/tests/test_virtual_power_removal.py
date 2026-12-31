import ast
import logging
import types
import unittest
from pathlib import Path


class HomeAssistantError(Exception):
    pass


def sanitize_unique_id(value):
    return "_".join(
        filter(None, [
            char if char.isalnum() or char == "_" else "_"
            for char in value.lower()
        ])
    ).strip("_")


def load_remove_service(hass):
    source = Path(__file__).resolve().parents[1] / "oasira_common" / "b2c.py"
    tree = ast.parse(source.read_text())
    handler = next(
        node for node in tree.body
        if isinstance(node, ast.AsyncFunctionDef)
        and node.name == "remove_virtual_power_device"
    )
    module = ast.fix_missing_locations(ast.Module(body=[handler], type_ignores=[]))
    namespace = {
        "DOMAIN": "oasira_b2c",
        "ServiceCall": object,
        "HASSComponent": types.SimpleNamespace(get_hass=lambda: hass),
        "er": types.SimpleNamespace(async_get=lambda _: hass.entity_registry),
        "_sanitize_unique_id": sanitize_unique_id,
        "_LOGGER": logging.getLogger(__name__),
    }

    async def save_profiles(_):
        hass.saved_profiles = list(hass.data["oasira_b2c"]["virtual_power_profiles"])

    async def reload_entry(_):
        hass.reload_count += 1

    namespace["_save_virtual_power_profiles"] = save_profiles
    namespace["_reload_oasira_entry"] = reload_entry
    exec(compile(module, str(source), "exec"), namespace)
    return namespace["remove_virtual_power_device"]


def load_update_service(hass):
    source = Path(__file__).resolve().parents[1] / "oasira_common" / "b2c.py"
    tree = ast.parse(source.read_text())
    handler = next(
        node for node in tree.body
        if isinstance(node, ast.AsyncFunctionDef)
        and node.name == "update_virtual_power_device"
    )
    module = ast.fix_missing_locations(ast.Module(body=[handler], type_ignores=[]))
    namespace = {
        "DOMAIN": "oasira_b2c",
        "ServiceCall": object,
        "HASSComponent": types.SimpleNamespace(get_hass=lambda: hass),
        "HomeAssistantError": HomeAssistantError,
        "_LOGGER": logging.getLogger(__name__),
    }

    async def save_profiles(_):
        hass.saved_profiles = list(hass.data["oasira_b2c"]["virtual_power_profiles"])

    async def reload_entry(_):
        hass.reload_count += 1

    namespace["_save_virtual_power_profiles"] = save_profiles
    namespace["_reload_oasira_entry"] = reload_entry
    exec(compile(module, str(source), "exec"), namespace)
    return namespace["update_virtual_power_device"]


class VirtualPowerRemovalTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.profile = {
            "key": "light.garage_floodlight_2",
            "entity_id": "light.garage_floodlight_2",
            "name": "Garage Floodlight 2",
            "wattage": 10,
            "always_on": False,
        }
        self.hass = types.SimpleNamespace(
            data={"oasira_b2c": {"virtual_power_profiles": [self.profile]}},
            entity_registry=types.SimpleNamespace(async_get=lambda _: None),
            saved_profiles=None,
            reload_count=0,
        )
        self.remove_service = load_remove_service(self.hass)

    async def test_removes_profile_by_generated_power_sensor_entity(self):
        self.hass.entity_registry.async_get = lambda _: types.SimpleNamespace(
            platform="oasira_b2c",
            unique_id=f"virtual_power_{sanitize_unique_id(self.profile['key'])}",
        )

        await self.remove_service(
            types.SimpleNamespace(
                data={
                    "entity_id":
                        "sensor.oasira_home_light_garage_floodlight_2_virtual_power_virtual_power"
                }
            )
        )

        self.assertEqual(self.hass.data["oasira_b2c"]["virtual_power_profiles"], [])
        self.assertEqual(self.hass.saved_profiles, [])
        self.assertEqual(self.hass.reload_count, 1)

    async def test_removes_profile_by_generated_energy_sensor_entity(self):
        self.hass.entity_registry.async_get = lambda _: types.SimpleNamespace(
            platform="oasira_b2c",
            unique_id=f"virtual_energy_{sanitize_unique_id(self.profile['key'])}",
        )

        await self.remove_service(
            types.SimpleNamespace(data={"entity_id": "sensor.garage_floodlight_energy"})
        )

        self.assertEqual(self.hass.data["oasira_b2c"]["virtual_power_profiles"], [])
        self.assertEqual(self.hass.reload_count, 1)

    async def test_removes_profile_by_source_entity(self):
        await self.remove_service(
            types.SimpleNamespace(
                data={"entity_id": "light.garage_floodlight_2"}
            )
        )

        self.assertEqual(self.hass.data["oasira_b2c"]["virtual_power_profiles"], [])
        self.assertEqual(self.hass.reload_count, 1)

    async def test_unrelated_entity_does_not_remove_profile(self):
        self.hass.entity_registry.async_get = lambda _: types.SimpleNamespace(
            platform="another_integration",
            unique_id="virtual_power_light_garage_floodlight_2",
        )

        await self.remove_service(
            types.SimpleNamespace(data={"entity_id": "sensor.not_oasira"})
        )

        self.assertEqual(
            self.hass.data["oasira_b2c"]["virtual_power_profiles"], [self.profile]
        )
        self.assertIsNone(self.hass.saved_profiles)
        self.assertEqual(self.hass.reload_count, 0)


class VirtualPowerUpdateTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.profile = {
            "key": "light.garage_floodlight_2",
            "entity_id": "light.garage_floodlight_2",
            "name": "Garage Floodlight 2",
            "wattage": 10,
            "always_on": False,
        }
        self.hass = types.SimpleNamespace(
            data={"oasira_b2c": {"virtual_power_profiles": [self.profile.copy()]}},
            saved_profiles=None,
            reload_count=0,
        )
        self.update_service = load_update_service(self.hass)

    async def test_updates_supplied_fields_and_preserves_omitted_fields(self):
        await self.update_service(
            types.SimpleNamespace(
                data={"entity_id": "light.garage_floodlight_2", "wattage": 25}
            )
        )

        updated = self.hass.data["oasira_b2c"]["virtual_power_profiles"][0]
        self.assertEqual(updated["wattage"], 25)
        self.assertEqual(updated["name"], self.profile["name"])
        self.assertEqual(updated["always_on"], self.profile["always_on"])
        self.assertEqual(self.hass.saved_profiles, [updated])
        self.assertEqual(self.hass.reload_count, 1)

    async def test_updates_multiple_profile_details(self):
        await self.update_service(
            types.SimpleNamespace(
                data={
                    "entity_id": "light.garage_floodlight_2",
                    "name": "Garage Floodlights",
                    "wattage": 25,
                    "always_on": True,
                }
            )
        )

        updated = self.hass.data["oasira_b2c"]["virtual_power_profiles"][0]
        self.assertEqual(updated["name"], "Garage Floodlights")
        self.assertEqual(updated["wattage"], 25)
        self.assertTrue(updated["always_on"])
        self.assertEqual(updated["key"], self.profile["key"])
        self.assertEqual(self.hass.reload_count, 1)

    async def test_missing_source_profile_raises_without_saving(self):
        with self.assertRaisesRegex(HomeAssistantError, "No virtual power profile"):
            await self.update_service(
                types.SimpleNamespace(
                    data={"entity_id": "light.unknown", "wattage": 25}
                )
            )

        self.assertIsNone(self.hass.saved_profiles)
        self.assertEqual(self.hass.reload_count, 0)

    async def test_empty_update_raises_without_saving(self):
        with self.assertRaisesRegex(HomeAssistantError, "at least one profile field"):
            await self.update_service(
                types.SimpleNamespace(data={"entity_id": "light.garage_floodlight_2"})
            )

        self.assertIsNone(self.hass.saved_profiles)
        self.assertEqual(self.hass.reload_count, 0)


if __name__ == "__main__":
    unittest.main()
