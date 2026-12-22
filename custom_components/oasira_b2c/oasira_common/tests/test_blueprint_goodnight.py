import unittest

from test_blueprint_notifications import BlueprintInput, load_blueprint


class GoodnightBlueprintTest(unittest.TestCase):
    def test_doors_and_windows_are_optional(self):
        blueprint = load_blueprint("oasira_goodnight.yaml")
        inputs = blueprint["blueprint"]["input"]
        for key in ("doorlock", "window_sensor"):
            with self.subTest(input=key):
                self.assertEqual(inputs[key]["default"], [])
                self.assertIs(inputs[key]["selector"]["entity"]["multiple"], True)

        actions = blueprint["action"]
        index = next(
            i for i, action in enumerate(actions)
            if action.get("if") == "{{ selected_doorlocks | length > 0 }}"
        )
        self.assertEqual(
            actions[index - 1]["variables"]["selected_doorlocks"], BlueprintInput("doorlock")
        )
        lock_action = actions[index]["then"][0]
        self.assertEqual(lock_action["service"], "lock.lock")
        self.assertIsInstance(lock_action["target"]["entity_id"], BlueprintInput)
        self.assertEqual(lock_action["target"]["entity_id"], "doorlock")

    def test_conditions_are_optional_and_connected(self):
        blueprint = load_blueprint("oasira_goodnight.yaml")
        conditions = blueprint["blueprint"]["input"]["conditions"]
        self.assertEqual(conditions["default"], [])
        self.assertEqual(conditions["selector"], {"condition": {}})
        self.assertIsInstance(blueprint["condition"], BlueprintInput)
        self.assertEqual(blueprint["condition"], "conditions")

    def test_target_defaults_and_actions_use_target_objects(self):
        blueprint = load_blueprint("oasira_goodnight.yaml")
        inputs = blueprint["blueprint"]["input"]
        self.assertEqual(inputs["on_target"]["default"], {})
        self.assertEqual(inputs["off_target"]["default"], {"entity_id": "light.all_lights"})

        for key in ("on_target", "off_target"):
            with self.subTest(target=key):
                self.assertIn("target", inputs[key]["selector"])
                self.assertIsInstance(inputs[key]["default"], dict)

        actions = {action.get("service"): action for action in blueprint["action"]}
        for service, key in (
            ("homeassistant.turn_on", "on_target"),
            ("homeassistant.turn_off", "off_target"),
        ):
            target = actions[service]["target"]
            self.assertIsInstance(target, BlueprintInput)
            self.assertEqual(target, key)
            self.assertIsInstance(inputs[target]["default"], dict)


if __name__ == "__main__":
    unittest.main()
