import unittest
from pathlib import Path

import yaml


BLUEPRINTS = (
    Path(__file__).resolve().parents[1]
    / "blueprints"
    / "automation"
    / "oasira"
)

EVENT_BLUEPRINTS = (
    "oasira_auto_update.yaml",
    "oasira_calendar_event.yaml",
    "oasira_calendar-notifications-and-actions.yaml",
    "oasira_door_left_unlocked.yaml",
    "oasira_humidity_alarm.yaml",
    "oasira_oven_start.yaml",
    "oasira_oven_end.yaml",
    "oasira_report_zigbee_zwave_devices_gone_offline.yaml",
    "oasira_sensor_smartappliance_start.yaml",
    "oasira_sensor_smartappliance_end.yaml",
    "oasira_smartappliance_start.yaml",
    "oasira_smartappliance_end.yaml",
)


class BlueprintInput(str):
    pass


class BlueprintLoader(yaml.SafeLoader):
    pass


BlueprintLoader.add_constructor(
    "!input", lambda loader, node: BlueprintInput(loader.construct_scalar(node))
)


def load_blueprint(name):
    return yaml.load((BLUEPRINTS / name).read_text(), Loader=BlueprintLoader)


class BlueprintNotificationTest(unittest.TestCase):
    def test_optional_notification_inputs_and_actions(self):
        for name in EVENT_BLUEPRINTS:
            with self.subTest(blueprint=name):
                blueprint = load_blueprint(name)
                inputs = blueprint["blueprint"]["input"]
                if name == "oasira_auto_update.yaml":
                    inputs = inputs["actions_section"]["input"]

                self.assertIs(inputs["oasira_notify_enabled"]["default"], False)
                self.assertEqual(inputs["oasira_notify_enabled"]["selector"], {"boolean": {}})
                for field in ("title", "message"):
                    self.assertIn("text", inputs[f"oasira_notify_{field}"]["selector"])
                    self.assertIsInstance(inputs[f"oasira_notify_{field}"]["default"], str)

                actions = blueprint["action"]
                notification_indexes = [
                    index
                    for index, action in enumerate(actions)
                    if action.get("if") == "{{ oasira_notify_enabled }}"
                ]
                self.assertEqual(len(notification_indexes), 1)
                index = notification_indexes[0]
                self.assertGreater(index, 0)
                self.assertEqual(
                    actions[index - 1]["variables"]["oasira_notify_enabled"],
                    BlueprintInput("oasira_notify_enabled"),
                )
                self.assertIsInstance(
                    actions[index - 1]["variables"]["oasira_notify_enabled"], BlueprintInput
                )
                self.assertEqual(
                    actions[index]["then"],
                    [
                        {
                            "action": "notify.oasira",
                            "continue_on_error": True,
                            "data": {
                                "title": BlueprintInput("oasira_notify_title"),
                                "message": BlueprintInput("oasira_notify_message"),
                            },
                        }
                    ],
                )
                for value in actions[index]["then"][0]["data"].values():
                    self.assertIsInstance(value, BlueprintInput)

    def test_notification_uses_existing_event_conditions(self):
        for name in (
            "oasira_door_left_unlocked.yaml",
            "oasira_report_zigbee_zwave_devices_gone_offline.yaml",
            "oasira_sensor_smartappliance_start.yaml",
            "oasira_sensor_smartappliance_end.yaml",
            "oasira_smartappliance_start.yaml",
            "oasira_smartappliance_end.yaml",
        ):
            with self.subTest(blueprint=name):
                blueprint = load_blueprint(name)
                self.assertTrue(blueprint.get("condition") or blueprint.get("conditions"))

    def test_auto_update_notification_follows_post_update_actions(self):
        actions = load_blueprint("oasira_auto_update.yaml")["action"]
        post_update = next(
            index
            for index, action in enumerate(actions)
            if action.get("alias") == "Run post-update actions"
        )
        notification = next(
            index
            for index, action in enumerate(actions)
            if action.get("if") == "{{ oasira_notify_enabled }}"
        )
        self.assertGreater(notification, post_update)


if __name__ == "__main__":
    unittest.main()
