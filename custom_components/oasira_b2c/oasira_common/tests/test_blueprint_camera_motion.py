import unittest

from test_blueprint_notifications import BlueprintInput, load_blueprint


class CameraMotionBlueprintTest(unittest.TestCase):
    def test_motion_records_and_notifies_without_ai(self):
        blueprint = load_blueprint("oasira_camera_motion_record.yaml")
        inputs = blueprint["blueprint"]["input"]
        self.assertEqual(set(inputs), {"sensor", "camera"})
        self.assertEqual(inputs["sensor"]["selector"]["entity"]["domain"], "binary_sensor")
        self.assertEqual(inputs["camera"]["selector"]["entity"]["domain"], "camera")
        self.assertEqual(
            blueprint["trigger"],
            [{"trigger": "state", "entity_id": BlueprintInput("sensor"), "to": "on"}],
        )
        self.assertIsInstance(blueprint["trigger"][0]["entity_id"], BlueprintInput)

        recording, notification = blueprint["action"]
        self.assertEqual(recording["action"], "camera.record")
        self.assertEqual(recording["target"]["entity_id"], BlueprintInput("camera"))
        self.assertIsInstance(recording["target"]["entity_id"], BlueprintInput)
        self.assertEqual(recording["data"]["duration"], 15)
        self.assertEqual(recording["data"]["lookback"], 10)
        self.assertEqual(recording["data"]["filename"], "{{ snapshot_create_file_path }}")
        self.assertNotEqual(recording.get("continue_on_error"), True)

        self.assertEqual(notification["action"], "notify.oasira")
        self.assertEqual(notification["data"]["title"], "Motion detected")
        self.assertIn("{{ sensor_name }}", notification["data"]["message"])
        self.assertIn("{{ camera_name }}", notification["data"]["message"])
        self.assertEqual(
            notification["data"]["data"]["media_source"], "{{ snapshot_media_source }}"
        )
        self.assertIn("/media/oasira_", blueprint["variables"]["snapshot_create_file_path"])
        self.assertIn("media-source://media_source/local", blueprint["variables"]["snapshot_media_source"])


if __name__ == "__main__":
    unittest.main()
