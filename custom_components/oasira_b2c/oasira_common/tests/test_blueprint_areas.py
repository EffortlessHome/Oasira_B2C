import unittest

import yaml

from test_blueprint_notifications import BLUEPRINTS, BlueprintInput, BlueprintLoader


LIGHTING_BLUEPRINTS = (
    "oasira_illuminance_motion_lights.yaml",
    "oasira_illuminance light_from_doorsensor_with_timeout.yaml",
)


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def load_blueprint(path):
    return yaml.load(path.read_text(), Loader=BlueprintLoader)


class BlueprintAreaTest(unittest.TestCase):
    def test_area_selectors_have_mapping_configuration(self):
        paths = list(BLUEPRINTS.parent.parent.rglob("*.yaml"))
        self.assertTrue(paths)
        area_selectors = 0
        for path in paths:
            with self.subTest(blueprint=path.name):
                for node in walk(load_blueprint(path)):
                    selector = node.get("selector")
                    if isinstance(selector, dict) and "area" in selector:
                        area_selectors += 1
                        self.assertIsInstance(selector["area"], dict)
        self.assertGreaterEqual(area_selectors, 5)

    def test_lighting_area_inputs_feed_both_service_targets(self):
        for name in LIGHTING_BLUEPRINTS:
            with self.subTest(blueprint=name):
                blueprint = load_blueprint(BLUEPRINTS / name)
                self.assertEqual(
                    blueprint["blueprint"]["input"]["area_input"]["selector"],
                    {"area": {}},
                )
                actions = [
                    node for node in walk(blueprint["action"])
                    if node.get("service") in ("light.turn_on", "homeassistant.turn_off")
                ]
                self.assertEqual(len(actions), 2)
                for action in actions:
                    self.assertEqual(action["target"], {"area_id": BlueprintInput("area_input")})
                    self.assertIsInstance(action["target"]["area_id"], BlueprintInput)

    def test_sun_area_targets_use_area_id(self):
        for name, area_input in (
            ("oasira_sunrise.yaml", "areatoff"),
            ("oasira_sunset.yaml", "areaton"),
        ):
            with self.subTest(blueprint=name):
                blueprint = load_blueprint(BLUEPRINTS / name)
                self.assertEqual(
                    blueprint["blueprint"]["input"][area_input]["selector"], {"area": {}}
                )
                self.assertEqual(
                    blueprint["action"][0]["target"], {"area_id": BlueprintInput(area_input)}
                )


if __name__ == "__main__":
    unittest.main()
