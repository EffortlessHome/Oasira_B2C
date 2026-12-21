"""Deploy shared and integration-local Oasira blueprints."""

from __future__ import annotations

import logging
import os
import shutil

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


def _copy_missing_files(source_dir: str, target_dir: str) -> None:
    if not os.path.isdir(source_dir):
        return

    for root, dirs, files in os.walk(source_dir):
        relative_root = os.path.relpath(root, source_dir)
        destination_root = target_dir if relative_root == "." else os.path.join(target_dir, relative_root)
        os.makedirs(destination_root, exist_ok=True)

        for filename in files:
            source_file = os.path.join(root, filename)
            destination_file = os.path.join(destination_root, filename)
            if not os.path.exists(destination_file):
                shutil.copy2(source_file, destination_file)


def deploy_blueprints(hass: HomeAssistant, integration_dir: str) -> None:
    """Copy shared blueprints, then integration-specific blueprints."""
    target_dir = hass.config.path("blueprints")
    os.makedirs(target_dir, exist_ok=True)

    shared_dir = os.path.join(integration_dir, "oasira_common", "blueprints")
    local_dir = os.path.join(integration_dir, "blueprints")

    _copy_missing_files(shared_dir, target_dir)
    _copy_missing_files(local_dir, target_dir)

    _LOGGER.info("Oasira blueprints deployed")


async def async_deploy_blueprints(hass: HomeAssistant, integration_dir: str) -> None:
    await hass.async_add_executor_job(deploy_blueprints, hass, integration_dir)
