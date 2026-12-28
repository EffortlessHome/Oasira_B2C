import ast
import logging
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


COMMON_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_ROOT = COMMON_ROOT / "oasira_common"
INTEGRATION_ROOT = COMMON_ROOT.parent


def load_deploy_module():
    path = RUNTIME_ROOT / "blueprint_deploy.py"
    tree = ast.parse(path.read_text())
    tree.body = [
        node
        for node in tree.body
        if not (isinstance(node, ast.ImportFrom) and node.module == "homeassistant.core")
    ]
    namespace = {"HomeAssistant": object, "__name__": "test_blueprint_deploy_runtime"}
    exec(compile(tree, str(path), "exec"), namespace)
    return namespace


def load_b2c_deploy_functions(deploy_blueprints, hass):
    path = RUNTIME_ROOT / "b2c.py"
    tree = ast.parse(path.read_text())
    names = {
        "_deploy_latest_config_sync",
        "deploy_latest_config",
        "handle_deploy_latest_config",
    }
    functions = [
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names
    ]
    module = ast.fix_missing_locations(ast.Module(body=functions, type_ignores=[]))
    namespace = {
        "__file__": str(path),
        "HomeAssistant": object,
        "ServiceCall": object,
        "HASSComponent": types.SimpleNamespace(get_hass=lambda: hass),
        "deploy_blueprints": deploy_blueprints,
        "os": os,
        "_LOGGER": logging.getLogger(__name__),
    }
    exec(compile(module, str(path), "exec"), namespace)
    return namespace


def load_deploy_button():
    path = RUNTIME_ROOT / "button.py"
    tree = ast.parse(path.read_text())
    button = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "DeployLatestConfigButton"
    )
    module = ast.fix_missing_locations(ast.Module(body=[button], type_ignores=[]))
    namespace = {
        "__package__": "_blueprint_deploy_test_package",
        "ButtonEntity": object,
        "HomeAssistant": object,
        "DOMAIN": "oasira_b2c",
        "NAME": "Oasira",
        "_LOGGER": logging.getLogger(__name__),
    }
    exec(compile(module, str(path), "exec"), namespace)
    return namespace["DeployLatestConfigButton"]


class FakeHass:
    def __init__(self, config_dir):
        self.config = types.SimpleNamespace(path=lambda *parts: str(config_dir.joinpath(*parts)))
        self.executor_calls = []

    async def async_add_executor_job(self, function, *args):
        self.executor_calls.append((function, args))
        return function(*args)


class BlueprintDeployTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.hass = FakeHass(self.root / "config")
        self.deploy = load_deploy_module()
        self.b2c = load_b2c_deploy_functions(self.deploy["deploy_blueprints"], self.hass)

    async def test_service_deploys_and_replaces_actual_packaged_blueprints(self):
        target = self.root / "config" / "blueprints"
        replaced = (
            target
            / "automation"
            / "oasira"
            / "oasira_camera_ai_detection_person_animal_package_fall.yaml"
        )
        replaced.parent.mkdir(parents=True)
        replaced.write_text("old blueprint content")

        with self.assertLogs("test_blueprint_deploy_runtime", level="INFO") as logs:
            await self.b2c["handle_deploy_latest_config"](None)

        source = COMMON_ROOT / "blueprints"
        files = [path for path in source.rglob("*") if path.is_file()]
        self.assertTrue(any(path.parts[-3] == "automation" for path in files))
        self.assertTrue(any(path.parts[-3] == "script" for path in files))
        for path in files:
            relative = path.relative_to(source)
            with self.subTest(blueprint=relative):
                self.assertEqual(
                    (target / relative).read_bytes(),
                    path.read_bytes(),
                )
        self.assertEqual(
            replaced.read_bytes(),
            (
                source
                / "automation/oasira/oasira_camera_ai_detection_person_animal_package_fall.yaml"
            ).read_bytes(),
        )
        self.assertEqual(len(self.hass.executor_calls), 1)
        self.assertTrue(any("existing files replaced" in line for line in logs.output))
        with self.assertLogs("test_blueprint_deploy_runtime", level="INFO") as logs:
            await self.b2c["handle_deploy_latest_config"](None)
        self.assertTrue(any("0 copied" in line and "replaced" in line for line in logs.output))
        self.assertEqual(
            replaced.read_bytes(),
            (
                source
                / "automation/oasira/oasira_camera_ai_detection_person_animal_package_fall.yaml"
            ).read_bytes(),
        )

    async def test_button_invokes_the_same_deployment(self):
        package = types.ModuleType("_blueprint_deploy_test_package")
        package.deploy_latest_config = self.b2c["deploy_latest_config"]
        button_class = load_deploy_button()
        button = button_class(self.hass, types.SimpleNamespace(entry_id="entry"))
        with patch.dict(sys.modules, {package.__name__: package}):
            await button.async_press()
        self.assertTrue(
            (self.root / "config/blueprints/automation/oasira/oasira_oven_start.yaml").is_file()
        )
        self.assertEqual(len(self.hass.executor_calls), 1)

    def test_shared_then_local_sources_replace_existing_with_local_precedence(self):
        integration = self.root / "integration"
        shared = integration / "oasira_common/blueprints/automation/oasira"
        local = integration / "blueprints/automation/oasira"
        shared.mkdir(parents=True)
        local.mkdir(parents=True)
        (shared / "shared.yaml").write_text("shared")
        (shared / "duplicate.yaml").write_text("shared version")
        (local / "duplicate.yaml").write_text("local version")
        (local / "local.yaml").write_text("local")
        target = self.root / "config/blueprints/automation/oasira"
        target.mkdir(parents=True)
        (target / "shared.yaml").write_text("existing")

        self.deploy["deploy_blueprints"](self.hass, str(integration))

        self.assertEqual((target / "shared.yaml").read_text(), "shared")
        self.assertEqual((target / "duplicate.yaml").read_text(), "local version")
        self.assertEqual((target / "local.yaml").read_text(), "local")

    def test_missing_sources_raise_instead_of_reporting_success(self):
        with self.assertRaisesRegex(FileNotFoundError, "No Oasira blueprint source"):
            self.deploy["deploy_blueprints"](self.hass, str(self.root / "missing"))
        self.assertFalse((self.root / "config/blueprints").exists())

    async def test_service_propagates_deployment_errors(self):
        error = OSError("copy failed")

        def fail(_hass, _integration_dir):
            raise error

        functions = load_b2c_deploy_functions(fail, self.hass)
        with self.assertRaisesRegex(OSError, "copy failed"):
            await functions["handle_deploy_latest_config"](None)

    def test_missing_shared_source_warns_when_local_exists(self):
        integration = self.root / "integration"
        local = integration / "blueprints"
        local.mkdir(parents=True)
        (local / "example.yaml").write_text("example")
        with self.assertLogs("test_blueprint_deploy_runtime", level="WARNING") as logs:
            self.deploy["deploy_blueprints"](self.hass, str(integration))
        self.assertTrue(
            any("Shared Oasira blueprint directory not found" in line for line in logs.output)
        )
        self.assertTrue((self.root / "config/blueprints/example.yaml").exists())

    def test_empty_sources_warn(self):
        integration = self.root / "integration"
        (integration / "oasira_common/blueprints").mkdir(parents=True)
        with self.assertLogs("test_blueprint_deploy_runtime", level="WARNING") as logs:
            self.deploy["deploy_blueprints"](self.hass, str(integration))
        self.assertTrue(any("contain no files" in line for line in logs.output))

    def test_directory_walk_errors_are_not_silenced(self):
        integration = self.root / "integration"
        (integration / "oasira_common/blueprints").mkdir(parents=True)

        def fail_walk(_path, onerror):
            onerror(PermissionError("cannot read blueprints"))
            return iter(())

        with patch.object(self.deploy["os"], "walk", side_effect=fail_walk):
            with self.assertRaisesRegex(PermissionError, "cannot read blueprints"):
                self.deploy["deploy_blueprints"](self.hass, str(integration))

    def test_correct_integration_root_is_used(self):
        calls = []
        functions = load_b2c_deploy_functions(lambda _hass, path: calls.append(path), self.hass)
        functions["_deploy_latest_config_sync"](self.hass)
        self.assertEqual(calls, [str(INTEGRATION_ROOT)])


if __name__ == "__main__":
    unittest.main()
