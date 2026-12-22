import unittest

from test_blueprint_notifications import BlueprintInput, load_blueprint


class HumidityBlueprintTest(unittest.TestCase):
    def test_numeric_thresholds_and_triggers(self):
        blueprint = load_blueprint("oasira_humidity_alarm.yaml")
        inputs = blueprint["blueprint"]["input"]
        for key, default in (("high_humidity", 75), ("low_humidity", 40)):
            with self.subTest(threshold=key):
                threshold = inputs[key]
                self.assertEqual(threshold["default"], default)
                self.assertEqual(
                    threshold["selector"]["number"],
                    {"min": 0, "max": 100, "step": 1, "unit_of_measurement": "%", "mode": "box"},
                )
        self.assertNotIn("high_sensor", inputs)
        self.assertNotIn("low_sensor", inputs)

        triggers = blueprint["trigger"]
        self.assertEqual(len(triggers), 2)
        for trigger, direction, threshold in zip(
            triggers, ("above", "below"), ("high_humidity", "low_humidity")
        ):
            self.assertEqual(trigger["platform"], "numeric_state")
            self.assertEqual(trigger["entity_id"], BlueprintInput("humidsensor"))
            self.assertIsInstance(trigger["entity_id"], BlueprintInput)
            self.assertEqual(trigger[direction], BlueprintInput(threshold))
            self.assertIsInstance(trigger[direction], BlueprintInput)
            self.assertEqual(trigger["value_template"], "{{ value | float(none) }}")


if __name__ == "__main__":
    unittest.main()
