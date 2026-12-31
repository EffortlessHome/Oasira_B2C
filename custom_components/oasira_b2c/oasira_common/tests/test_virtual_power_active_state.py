import ast
import types
import unittest
from pathlib import Path


def load_is_entity_active():
    source = (
        Path(__file__).resolve().parents[1]
        / "oasira_common"
        / "virtualpowersensor.py"
    )
    tree = ast.parse(source.read_text())
    helper = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_is_entity_active"
    )
    module = ast.fix_missing_locations(ast.Module(body=[helper], type_ignores=[]))
    namespace = {"Any": object}
    exec(compile(module, str(source), "exec"), namespace)
    return namespace["_is_entity_active"]


class VirtualPowerActiveStateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.is_entity_active = staticmethod(load_is_entity_active())

    def is_active(self, entity_id, state, attributes=None):
        return self.is_entity_active(
            entity_id,
            types.SimpleNamespace(state=state, attributes=attributes or {}),
        )

    def test_media_player_is_active_only_while_playing(self):
        self.assertTrue(self.is_active("media_player.living_room", "playing"))
        for state in ("paused", "idle", "off", "standby", "buffering"):
            with self.subTest(state=state):
                self.assertFalse(self.is_active("media_player.living_room", state))

    def test_vacuum_is_active_only_while_cleaning(self):
        self.assertTrue(self.is_active("vacuum.downstairs", "cleaning"))
        for state in ("returning", "docked", "idle", "paused", "error"):
            with self.subTest(state=state):
                self.assertFalse(self.is_active("vacuum.downstairs", state))

    def test_existing_climate_and_generic_state_behavior_is_preserved(self):
        self.assertTrue(
            self.is_active(
                "climate.living_room",
                "heat",
                {"hvac_action": "heating"},
            )
        )
        self.assertTrue(self.is_active("switch.lamp", "on"))
        self.assertFalse(self.is_active("switch.lamp", "off"))


if __name__ == "__main__":
    unittest.main()
