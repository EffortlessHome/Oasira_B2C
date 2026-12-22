import math
import unittest

from jinja2 import Environment, StrictUndefined

from test_blueprint_notifications import BlueprintInput, load_blueprint


OVEN_BLUEPRINTS = {
    "start": "oasira_oven_start.yaml",
    "end": "oasira_oven_end.yaml",
}


def is_number(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


class OvenBlueprintTest(unittest.TestCase):
    def setUp(self):
        self.environment = Environment(undefined=StrictUndefined)
        self.environment.globals["is_number"] = is_number

    def test_sampling_and_action_order(self):
        for name in OVEN_BLUEPRINTS.values():
            with self.subTest(blueprint=name):
                blueprint = load_blueprint(name)
                self.assertEqual(
                    blueprint["triggers"], [{"trigger": "time_pattern", "minutes": "/30"}]
                )
                self.assertEqual(blueprint["mode"], "parallel")
                self.assertGreaterEqual(blueprint["max"], 2)
                self.assertEqual(
                    blueprint["variables"],
                    {
                        "oven_temperature_sensor": BlueprintInput("oventempsensor"),
                        "temperature_change": BlueprintInput("numdegrees"),
                    },
                )
                for value in blueprint["variables"].values():
                    self.assertIsInstance(value, BlueprintInput)
                actions = blueprint["action"]
                self.assertEqual(
                    actions[0]["variables"]["initial_temperature"],
                    "{{ states(oven_temperature_sensor) }}",
                )
                self.assertEqual(actions[1], {"delay": "00:30:00"})
                self.assertEqual(actions[2]["condition"], "template")
                self.assertEqual(
                    actions[3]["variables"]["oasira_notify_enabled"],
                    BlueprintInput("oasira_notify_enabled"),
                )
                self.assertEqual(actions[-1]["default"], BlueprintInput("additional_actions"))

    def test_temperature_thresholds_and_unavailable_readings(self):
        cases = (
            ("start", "20", "30", 10, True),
            ("start", "20", "29.9", 10, False),
            ("start", "20", "35", 20, False),
            ("start", "20", "40", 20, True),
            ("start", "30", "20", 10, False),
            ("start", "-10.5", "0", 10, True),
            ("end", "30", "20", 10, True),
            ("end", "30", "20.1", 10, False),
            ("end", "40", "25", 20, False),
            ("end", "40", "20", 20, True),
            ("end", "20", "30", 10, False),
            ("end", "0", "-10.5", 10, True),
            ("start", "unknown", "30", 10, False),
            ("start", "20", "unavailable", 10, False),
            ("end", "unavailable", "20", 10, False),
            ("end", "30", "unknown", 10, False),
        )
        for direction, initial, current, threshold, expected in cases:
            with self.subTest(direction=direction, initial=initial, current=current):
                blueprint = load_blueprint(OVEN_BLUEPRINTS[direction])
                state = {"value": initial}

                def states(entity_id):
                    self.assertEqual(entity_id, "sensor.oven")
                    return state["value"]

                initial_temperature = self.environment.from_string(
                    blueprint["action"][0]["variables"]["initial_temperature"]
                ).render(states=states, oven_temperature_sensor="sensor.oven")
                state["value"] = current
                template = self.environment.from_string(
                    blueprint["action"][2]["value_template"]
                )
                actual = template.render(
                    states=states,
                    oven_temperature_sensor="sensor.oven",
                    initial_temperature=initial_temperature,
                    temperature_change=threshold,
                )
                self.assertEqual(actual, str(expected))


if __name__ == "__main__":
    unittest.main()
