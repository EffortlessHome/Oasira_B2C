"""Deploy shared and integration-local Oasira blueprints."""

from __future__ import annotations

import logging
import os
import shutil

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


def _copy_missing_files(source_dir: str, target_dir: str) -> tuple[int, int]:
    if not os.path.isdir(source_dir):
        return 0, 0

    copied = 0
    skipped = 0

    def raise_walk_error(error: OSError) -> None:
        raise error

    for root, _dirs, files in os.walk(source_dir, onerror=raise_walk_error):
        relative_root = os.path.relpath(root, source_dir)
        destination_root = target_dir if relative_root == "." else os.path.join(target_dir, relative_root)
        os.makedirs(destination_root, exist_ok=True)

        for filename in files:
            source_file = os.path.join(root, filename)
            destination_file = os.path.join(destination_root, filename)
            if not os.path.exists(destination_file):
                shutil.copy2(source_file, destination_file)
                copied += 1
            else:
                skipped += 1
                _LOGGER.debug("Preserving existing blueprint: %s", destination_file)
    return copied, skipped


def deploy_blueprints(hass: HomeAssistant, integration_dir: str) -> None:
    """Copy shared blueprints, then integration-specific blueprints."""
    shared_dir = os.path.join(integration_dir, "oasira_common", "blueprints")
    local_dir = os.path.join(integration_dir, "blueprints")
    if not os.path.isdir(shared_dir) and not os.path.isdir(local_dir):
        raise FileNotFoundError(
            f"No Oasira blueprint source directory found: {shared_dir} or {local_dir}"
        )
    if not os.path.isdir(shared_dir):
        _LOGGER.warning("Shared Oasira blueprint directory not found: %s", shared_dir)

    target_dir = hass.config.path("blueprints")
    os.makedirs(target_dir, exist_ok=True)

    shared_copied, shared_skipped = _copy_missing_files(shared_dir, target_dir)
    local_copied, local_skipped = _copy_missing_files(local_dir, target_dir)

    if not (shared_copied or shared_skipped or local_copied or local_skipped):
        _LOGGER.warning("Oasira blueprint source directories contain no files")
    _LOGGER.info(
        "Oasira blueprints deployed: %d copied, %d existing files preserved",
        shared_copied + local_copied,
        shared_skipped + local_skipped,
    )


async def async_deploy_blueprints(hass: HomeAssistant, integration_dir: str) -> None:
    await hass.async_add_executor_job(deploy_blueprints, hass, integration_dir)
