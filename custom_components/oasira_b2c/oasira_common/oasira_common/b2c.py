"""Oasira integration."""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
from typing import Any
from uuid import uuid4

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.components.notify import ATTR_DATA, ATTR_MESSAGE, ATTR_TITLE
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
    storage,
    label_registry as lr,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service import async_register_admin_service, async_set_service_schema

ATTR_TITLE = "title"
ATTR_DATA = "data"

from .auto_area import AutoArea

from .device_stream import OasiraHomeDeviceStreamer

from .const import (
    DOMAIN,
    LABELS,
    NAME,
    OASIRA_SUPERVISOR_ADDON_REPOSITORY,
    OASIRA_SUPERVISOR_ADDON_SLUG,
)


from .deviceclassgroupsync import async_setup_devicegroup
from .blueprint_deploy import deploy_blueprints
from .ha_helpers import HASSComponent
from .virtualpowersensor import _sanitize_unique_id

_LOGGER = logging.getLogger(__name__)
VIRTUAL_POWER_STORAGE_KEY = "oasira_virtual_power_profiles"
VIRTUAL_POWER_STORAGE_VERSION = 1
PLATFORMS = [
    "switch",
    "binary_sensor",
    "sensor",
    "conversation",
    "alarm_control_panel",
    "button",
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up integration from a config entry."""
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN]["entry_id"] = entry.entry_id

    virtual_power_store = storage.Store(
        hass,
        VIRTUAL_POWER_STORAGE_VERSION,
        VIRTUAL_POWER_STORAGE_KEY,
    )
    virtual_power_profiles = await virtual_power_store.async_load() or []

    # This integration is now hub-only.
    is_hub = bool(entry.data.get("api_key"))
    if not is_hub:
        raise HomeAssistantError("Oasira now requires a hub enrollment code.")

    system_id = entry.data.get("system_id")
    customer_id = entry.data.get("customer_id")
    api_url = entry.data.get("api_url")
    api_key = entry.data.get("api_key")
    node_id = entry.data.get("node_id")
    node_name = entry.data.get("node_name")
    home_id = entry.data.get("home_id")
    home_name = entry.data.get("home_name")

    HASSComponent.set_hass(hass)
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN].update(
        {
            "entry_id": entry.entry_id,
            "config_entry": entry,
            "virtual_power_store": virtual_power_store,
            "virtual_power_profiles": virtual_power_profiles,
            "hub": is_hub,
        }
    )
    if is_hub:
        hass.data[DOMAIN].update(
            {
                "api_url": entry.data.get("api_url"),
                "api_key": entry.data.get("api_key"),
                "node_id": entry.data.get("node_id"),
                "node_name": entry.data.get("node_name"),
                "home_id": entry.data.get("home_id"),
                "home_name": entry.data.get("home_name"),
            }
        )
        # Confirm the hub key is still valid. A revoked key triggers the new
        # reauth flow, which asks for a fresh enrollment code.
        try:
            async with async_get_clientsession(hass).get(
                f"{entry.data['api_url']}/api/ingest/me",
                headers={"Authorization": f"Bearer {entry.data['api_key']}"},
                timeout=aiohttp.ClientTimeout(total=15),
            ) as verify_response:
                if verify_response.status == 401:
                    raise ConfigEntryAuthFailed(
                        "The Oasira hub key was revoked; pair the hub again."
                    )
                if verify_response.status >= 400:
                    _LOGGER.warning(
                        "Oasira hub verification returned HTTP %s",
                        verify_response.status,
                    )
        except ConfigEntryAuthFailed:
            raise
        except (aiohttp.ClientError, TimeoutError) as verify_err:
            _LOGGER.warning(
                "Could not verify the Oasira hub key (integration will still load): %s",
                verify_err,
            )

    parsed_data = None
    plan_features = None
    if is_hub:
        # Cloud features backed by the legacy Firebase API are unavailable for
        # hub-paired entries; provide safe defaults so local features work.
        home_name = entry.data.get("home_name") or entry.data.get("home_id") or NAME
        parsed_data = {
            "fullname": home_name,
            "phonenumber": "",
            "emailaddress": "",
            "ha_token": "",
            "ha_url": "",
            "DaysHistoryToKeep": 30,
            "LowTemperatureWarning": 50,
            "HighTemperatureWarning": 85,
            "LowHumidityWarning": 30,
            "HighHumidityWarning": 60,
            "address_json": "{}",
            "systemphotolurl": "",
            "testmode": False,
            "additional_contacts_json": "[]",
            "instructions_json": "[]",
            "name": NAME,
        }

        # Stream device state / safety alerts to Oasira Home with the hub key.
        streamer = OasiraHomeDeviceStreamer(
            hass,
            entry.data["api_url"],
            entry.data["api_key"],
            entry.data["home_id"],
            entry.data["node_id"],
            on_auth_failed=lambda: entry.async_start_reauth(hass),
        )
        hass.data[DOMAIN]["device_streamer"] = streamer
        await streamer.async_start()
    hass.data.setdefault(DOMAIN, {}).update({
        **(  # keep hub pairing details available to platforms
            {
                "hub": True,
                "api_url": entry.data.get("api_url"),
                "api_key": entry.data.get("api_key"),
                "node_id": entry.data.get("node_id"),
                "node_name": entry.data.get("node_name"),
                "home_id": entry.data.get("home_id"),
                "home_name": entry.data.get("home_name"),
            }
            if is_hub
            else {}
        ),
        "entry_id": entry.entry_id,
        "config_entry": entry,
        "virtual_power_store": virtual_power_store,
        "virtual_power_profiles": virtual_power_profiles,
        "device_streamer": hass.data[DOMAIN].get("device_streamer"),
        "fullname": parsed_data["fullname"],
        "phonenumber": parsed_data["phonenumber"],
        "emailaddress": parsed_data["emailaddress"],
        "ha_token": parsed_data["ha_token"],
        "ha_url": parsed_data["ha_url"],
        "email": parsed_data["emailaddress"],
        "username": parsed_data["emailaddress"],
        "systemid": system_id,
        "customerid": customer_id,
        "DaysHistoryToKeep": parsed_data["DaysHistoryToKeep"],
        "LowTemperatureWarning": parsed_data["LowTemperatureWarning"],
        "HighTemperatureWarning": parsed_data["HighTemperatureWarning"],
        "LowHumidityWarning": parsed_data["LowHumidityWarning"],
        "HighHumidityWarning": parsed_data["HighHumidityWarning"],
        "address_json": parsed_data["address_json"],
        "systemphotolurl": parsed_data["systemphotolurl"],
        "testmode": parsed_data["testmode"],
        "additional_contacts_json": parsed_data["additional_contacts_json"],
        "instructions_json": parsed_data["instructions_json"],
        "plan": parsed_data["name"],
        "plan_features": plan_features,
    })

    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, NAME)},
        name=NAME,
        manufacturer=NAME,
        model=NAME,
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    register_services(hass)
    await async_setup_notification_service(hass)

    # Removed deploy_latest_config(hass) from initialization. Now triggered by button entity.
    label_registry = lr.async_get(hass)

    for desired in LABELS:
        try:
            label_registry.async_create(desired)
            _LOGGER.info("Created missing label: %s", desired)
        except ValueError:
            # Label already exists → ignore
            _LOGGER.info("Label already exists: %s", desired)

    async def after_home_assistant_started(event):
        """Call this function after Home Assistant has started."""
        await loaddevicegroups(None)

        # TODO: Update the link below with the actual add-on slug
        # notify_create(
        #    hass,
        #    title="Oasira Add-on Required",
        #    message=(
        #        "The Oasira integration needs the Oasira Add-on. "
        #        "Click [here](https://my.home-assistant.io/redirect/supervisor_addon/?addon=<your_slug>) to install it."
        #    ),
        # )

    # Listen for the 'homeassistant_started' event
    hass.bus.async_listen_once(
        EVENT_HOMEASSISTANT_STARTED, after_home_assistant_started
    )

    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the integration when its options change."""
    await hass.config_entries.async_reload(entry.entry_id)


def _deploy_latest_config_sync(hass: HomeAssistant):
    """Synchronous helper for deploying shared and local config."""
    shared_package_dir = os.path.dirname(os.path.abspath(__file__))
    integration_dir = os.path.dirname(os.path.dirname(shared_package_dir))
    deploy_blueprints(hass, integration_dir)


async def deploy_latest_config(hass: HomeAssistant):
    """Deploy the latest packaged blueprints."""
    _LOGGER.info("[Oasira] Deploying latest configuration files...")
    await hass.async_add_executor_job(_deploy_latest_config_sync, hass)
    _LOGGER.info("[Oasira] Configuration deployment complete.")


async def _async_get_oasira_addon_slug(supervisor) -> str:
    """Return Supervisor's repository-qualified Oasira add-on slug."""
    response = await supervisor.send_command("/store/repositories", method="get")
    repositories = response.get("data") if isinstance(response, dict) else None
    if not isinstance(repositories, list):
        raise HomeAssistantError(
            "Supervisor returned an invalid add-on repository list."
        )

    repository_url = (
        OASIRA_SUPERVISOR_ADDON_REPOSITORY.rstrip("/")
        .removesuffix(".git")
        .casefold()
    )
    repository = next(
        (
            item
            for item in repositories
            if isinstance(item, dict)
            and isinstance(item.get("url"), str)
            and item["url"].rstrip("/").removesuffix(".git").casefold()
            == repository_url
        ),
        None,
    )
    if repository is None:
        raise HomeAssistantError(
            "The Oasira add-on repository is not registered in Supervisor. "
            "Press Install Oasira Add-on first."
        )

    repository_slug = repository.get("slug")
    if not isinstance(repository_slug, str) or not repository_slug:
        raise HomeAssistantError(
            "Supervisor returned an invalid Oasira add-on repository."
        )
    return f"{repository_slug}_{OASIRA_SUPERVISOR_ADDON_SLUG}"


async def _async_oasira_addon_is_installed(supervisor, addon_slug: str) -> bool:
    """Return whether the repository-qualified Oasira add-on is installed."""
    response = await supervisor.send_command("/addons", method="get")
    addons = (
        response.get("data", {}).get("addons")
        if isinstance(response, dict)
        and isinstance(response.get("data"), dict)
        else None
    )
    if not isinstance(addons, list):
        raise HomeAssistantError(
            "Supervisor returned an invalid installed add-on list."
        )
    return any(
        isinstance(addon, dict) and addon.get("slug") == addon_slug
        for addon in addons
    )


async def async_install_oasira_addon(hass: HomeAssistant) -> None:
    """Install the Oasira add-on from the Supervisor add-on store."""
    if "hassio" not in hass.config.components:
        raise HomeAssistantError(
            "Installing the Oasira add-on requires Home Assistant Supervisor."
        )

    from homeassistant.components.hassio.handler import (
        HassioAPIError,
        get_supervisor_client,
        get_supervisor_passthrough_client,
    )

    supervisor = get_supervisor_passthrough_client(hass)
    response = await supervisor.send_command("/store/repositories", method="get")
    if not isinstance(response, dict) or not isinstance(response.get("data"), list):
        raise HomeAssistantError(
            "Supervisor returned an invalid add-on repository list."
        )

    repository_url = (
        OASIRA_SUPERVISOR_ADDON_REPOSITORY.rstrip("/")
        .removesuffix(".git")
        .casefold()
    )
    if not any(
        isinstance(repository, dict)
        and isinstance(repository.get("url"), str)
        and repository["url"].rstrip("/").removesuffix(".git").casefold()
        == repository_url
        for repository in response["data"]
    ):
        try:
            await supervisor.send_command(
                "/store/repositories",
                payload={"repository": OASIRA_SUPERVISOR_ADDON_REPOSITORY},
            )
        except HassioAPIError as err:
            if "already in the store" not in str(err).casefold():
                raise

    addon_slug = await _async_get_oasira_addon_slug(supervisor)
    if await _async_oasira_addon_is_installed(supervisor, addon_slug):
        _LOGGER.info("[Oasira] Add-on %s is already installed.", addon_slug)
        return

    await get_supervisor_client(hass).store.install_addon(addon_slug)


async def async_control_oasira_addon(hass: HomeAssistant, action: str) -> None:
    """Control the Oasira add-on through Home Assistant Supervisor."""
    if action not in {"start", "stop", "restart"}:
        raise HomeAssistantError(f"Unsupported Oasira add-on action: {action}")

    if "hassio" not in hass.config.components:
        raise HomeAssistantError(
            "Controlling the Oasira add-on requires Home Assistant Supervisor."
        )

    from homeassistant.components.hassio.handler import (
        get_supervisor_passthrough_client,
    )

    supervisor = get_supervisor_passthrough_client(hass)
    addon_slug = await _async_get_oasira_addon_slug(supervisor)
    if not await _async_oasira_addon_is_installed(supervisor, addon_slug):
        raise HomeAssistantError(
            "The Oasira add-on is not installed. Press Install Oasira Add-on first."
        )

    await hass.services.async_call(
        "hassio",
        f"addon_{action}",
        {"addon": addon_slug},
        blocking=True,
    )


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry):
    """Unload a config entry."""

    streamer = hass.data.get(DOMAIN, {}).get("device_streamer")
    if streamer is not None:
        await streamer.async_stop()
        hass.data[DOMAIN].pop("device_streamer", None)

    await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if hass.services.has_service("notify", "oasira"):
        hass.services.async_remove("notify", "oasira")

    # Remove backward-compatible service aliases if present
    if hass.services.has_service(DOMAIN, "create_alert_service"):
        hass.services.async_remove(DOMAIN, "create_alert_service")

    return True


async def async_init(hass: HomeAssistant, entry: ConfigEntry, auto_area: AutoArea):
    """Initialize component."""
    await asyncio.sleep(5)  # wait for all area devices to be initialized

    return True


async def add_label_to_entity(call: ServiceCall) -> None:
    """Add a label to an entity."""
    entity_id = call.data.get("entity_id")
    label = call.data.get("label")

    if not entity_id or not label:
        _LOGGER.error(
            "entity_id and label are required for add_label_to_entity service"
        )
        return

    hass = HASSComponent.get_hass()
    ent_reg = er.async_get(hass)
    entity_entry = ent_reg.async_get(entity_id)

    if not entity_entry:
        _LOGGER.error(f"Entity not found: {entity_id}")
        return

    new_labels = set(entity_entry.labels)
    new_labels.add(label)

    ent_reg.async_update_entity(entity_id, labels=new_labels)
    _LOGGER.info(f"Added label '{label}' to entity '{entity_id}'")


@callback
def register_services(hass: HomeAssistant) -> None:
    """Register Oasira services."""

    async_register_admin_service(hass, DOMAIN, "update_entity", update_entity)

    async_register_admin_service(
        hass, DOMAIN, "deploy_latest_config", handle_deploy_latest_config
    )

    async_register_admin_service(
        hass,
        DOMAIN,
        "add_label_to_entity",
        add_label_to_entity,
        schema=vol.Schema(
            {vol.Required("entity_id"): cv.entity_id, vol.Required("label"): cv.string}
        ),
    )


    hass.services.async_register(
        DOMAIN,
        "add_virtual_power_device",
        add_virtual_power_device,
        schema=vol.Schema(
            {
                vol.Optional("entity_id"): cv.entity_id,
                vol.Optional("name"): cv.string,
                vol.Required("wattage"): vol.Coerce(float),
                vol.Optional("always_on", default=False): cv.boolean,
            }
        ),
    )

    hass.services.async_register(
        DOMAIN,
        "update_virtual_power_device",
        update_virtual_power_device,
        schema=vol.Schema(
            {
                vol.Required("entity_id"): cv.entity_id,
                vol.Optional("name"): cv.string,
                vol.Optional("wattage"): vol.Coerce(float),
                vol.Optional("always_on"): cv.boolean,
            }
        ),
    )

    hass.services.async_register(
        DOMAIN,
        "remove_virtual_power_device",
        remove_virtual_power_device,
        schema=vol.Schema(
            {
                vol.Optional("entity_id"): cv.entity_id,
                vol.Optional("name"): cv.string,
            }
        ),
    )

def _build_virtual_profile_key(entity_id: str | None, name: str | None, always_on: bool) -> str:
    """Build a stable key for a virtual power profile."""
    if not always_on and entity_id:
        return entity_id

    normalized = (name or "always_on_device").strip().lower().replace(" ", "_")
    return f"always_on:{normalized}"


async def _save_virtual_power_profiles(hass: HomeAssistant) -> None:
    """Persist virtual power profiles to Home Assistant storage."""
    domain_data = hass.data.get(DOMAIN, {})
    store = domain_data.get("virtual_power_store")
    profiles = domain_data.get("virtual_power_profiles", [])
    if store is not None:
        await store.async_save(profiles)


async def _reload_oasira_entry(hass: HomeAssistant) -> None:
    """Reload this integration entry so profile-based entities are rebuilt."""
    entry = hass.data.get(DOMAIN, {}).get("config_entry")
    if entry is None:
        return
    await hass.config_entries.async_reload(entry.entry_id)


async def add_virtual_power_device(call: ServiceCall) -> None:
    """Add or update a virtual power profile for total home usage estimation."""
    hass = HASSComponent.get_hass()
    domain_data = hass.data.setdefault(DOMAIN, {})
    profiles = list(domain_data.get("virtual_power_profiles", []))

    entity_id = call.data.get("entity_id")
    name = call.data.get("name")
    always_on = bool(call.data.get("always_on", False))
    wattage = float(call.data.get("wattage", 0.0))

    if wattage < 0:
        _LOGGER.error("wattage must be >= 0")
        return

    if not always_on and not entity_id:
        _LOGGER.error("entity_id is required when always_on is false")
        return

    if always_on and not name:
        _LOGGER.error("name is required when always_on is true")
        return

    profile_key = _build_virtual_profile_key(entity_id, name, always_on)
    profile_name = name or entity_id

    profile = {
        "key": profile_key,
        "entity_id": entity_id,
        "name": profile_name,
        "wattage": wattage,
        "always_on": always_on,
    }

    updated = False
    for idx, existing in enumerate(profiles):
        if existing.get("key") == profile_key:
            profiles[idx] = profile
            updated = True
            break

    if not updated:
        profiles.append(profile)

    domain_data["virtual_power_profiles"] = profiles
    await _save_virtual_power_profiles(hass)

    _LOGGER.info(
        "%s virtual power profile: %s (%s W)",
        "Updated" if updated else "Added",
        profile_name,
        wattage,
    )

    await _reload_oasira_entry(hass)


async def update_virtual_power_device(call: ServiceCall) -> None:
    """Update an existing virtual power profile selected by its source entity."""
    updates = {
        field: call.data[field]
        for field in ("name", "wattage", "always_on")
        if field in call.data
    }
    if not updates:
        raise HomeAssistantError(
            "Provide at least one profile field to update: name, wattage, or always_on."
        )

    if "name" in updates:
        updates["name"] = updates["name"].strip()
        if not updates["name"]:
            raise HomeAssistantError("name must not be empty.")

    if "wattage" in updates:
        updates["wattage"] = float(updates["wattage"])
        if updates["wattage"] < 0:
            raise HomeAssistantError("wattage must be >= 0.")

    hass = HASSComponent.get_hass()
    domain_data = hass.data.setdefault(DOMAIN, {})
    profiles = list(domain_data.get("virtual_power_profiles", []))
    entity_id = call.data["entity_id"]

    profile = next(
        (item for item in profiles if item.get("entity_id") == entity_id),
        None,
    )
    if profile is None:
        raise HomeAssistantError(
            f"No virtual power profile found for source entity {entity_id}."
        )

    profile.update(updates)
    domain_data["virtual_power_profiles"] = profiles
    await _save_virtual_power_profiles(hass)
    _LOGGER.info(
        "Updated virtual power profile for %s: %s",
        entity_id,
        ", ".join(sorted(updates)),
    )
    await _reload_oasira_entry(hass)


async def remove_virtual_power_device(call: ServiceCall) -> None:
    """Remove a virtual power profile by entity_id or name."""
    hass = HASSComponent.get_hass()
    domain_data = hass.data.setdefault(DOMAIN, {})
    profiles = list(domain_data.get("virtual_power_profiles", []))

    entity_id = call.data.get("entity_id")
    name = call.data.get("name")

    if not entity_id and not name:
        _LOGGER.error("entity_id or name is required")
        return

    normalized_name = (name or "").strip().lower().replace(" ", "_")
    registered_entity = er.async_get(hass).async_get(entity_id) if entity_id else None
    registered_unique_id = (
        registered_entity.unique_id
        if registered_entity is not None and registered_entity.platform == DOMAIN
        else None
    )
    before_count = len(profiles)
    remaining_profiles = []
    for profile in profiles:
        profile_key = (
            profile.get("key")
            or profile.get("entity_id")
            or profile.get("name")
            or "always_on_device"
        )
        profile_id = _sanitize_unique_id(str(profile_key))
        generated_entity_match = registered_unique_id in {
            f"virtual_power_{profile_id}",
            f"virtual_energy_{profile_id}",
        }
        source_entity_match = entity_id and profile.get("entity_id") == entity_id
        profile_name_match = name and (
            str(profile.get("name", "")).strip().lower().replace(" ", "_")
            == normalized_name
        )
        if not (source_entity_match or generated_entity_match or profile_name_match):
            remaining_profiles.append(profile)
    profiles = remaining_profiles

    if len(profiles) == before_count:
        _LOGGER.warning("No matching virtual power profile found to remove")
        return

    domain_data["virtual_power_profiles"] = profiles
    await _save_virtual_power_profiles(hass)
    _LOGGER.info("Removed virtual power profile")

    await _reload_oasira_entry(hass)


async def update_entity(call):
    """Handle the service call."""
    entity_id = call.data.get("entity_id")
    new_area = call.data.get("area_id")

    hass = HASSComponent.get_hass()
    ent_reg = er.async_get(hass)

    ent_reg.async_update_entity(entity_id, area_id=new_area)


async def loaddevicegroups(calldata) -> None:
    """Load device groups."""
    hass = HASSComponent.get_hass()
    await async_setup_devicegroup(hass)


async def handle_deploy_latest_config(call: ServiceCall) -> None:
    """Handle the service call."""
    hass = HASSComponent.get_hass()

    await deploy_latest_config(hass)


async def async_setup_notification_service(hass: HomeAssistant) -> None:
    """Register the notify.oasira service backed by the Oasira Home API."""
    domain_data = hass.data.get(DOMAIN, {})
    api_url = domain_data.get("api_url")
    api_key = domain_data.get("api_key")

    if not api_url or not api_key:
        _LOGGER.debug(
            "Oasira Home API credentials not available; notify.oasira not registered"
        )
        return

    async def handle_notify_service(call: ServiceCall) -> None:
        """Send a notification through the Oasira Home API."""
        current = hass.data.get(DOMAIN, {})
        current_api_url = current.get("api_url")
        current_api_key = current.get("api_key")
        if not current_api_url or not current_api_key:
            raise HomeAssistantError(
                "Oasira Home API credentials are unavailable for notify.oasira"
            )

        message = call.data.get(ATTR_MESSAGE) or call.data.get("message") or ""
        title = call.data.get(ATTR_TITLE) or call.data.get("title")
        data = call.data.get(ATTR_DATA) or call.data.get("data") or {}
        if not isinstance(data, dict):
            data = {"value": data}

        kind = str(data.get("kind") or "device").strip().lower()
        if kind not in {"security", "energy", "automation", "device"}:
            kind = "device"

        alert: dict[str, Any] = {
            "external_id": str(uuid4()),
            "type": kind,
            "severity": "medium",
            "description": f"{title}: {message}" if title else str(message),
            "status": "active",
        }
        for field in ("media_url", "media_source"):
            if field in data:
                value = data[field]
                if not isinstance(value, str) or not value.strip():
                    raise HomeAssistantError(
                        f"notify.oasira data.{field} must be a non-empty string"
                    )
                alert[field] = value.strip()
        payload = {"alerts": [alert]}

        session = async_get_clientsession(hass)
        endpoint = f"{current_api_url.rstrip('/')}/api/ingest/alerts"
        headers = {
            "Authorization": f"Bearer {current_api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with session.post(
                endpoint,
                json=payload,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as response:
                if response.status in (401, 403):
                    entry = current.get("config_entry")
                    if entry is not None:
                        entry.async_start_reauth(hass)
                    raise HomeAssistantError(
                        "Oasira Home rejected the hub key; re-pair the hub to send notifications"
                    )
                if response.status >= 400:
                    body = await response.text()
                    raise HomeAssistantError(
                        f"Oasira Home notification failed (HTTP {response.status}): {body}"
                    )
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise HomeAssistantError(
                f"Could not reach Oasira Home API: {err}"
            ) from err

    if not hass.services.has_service("notify", "oasira"):
        hass.services.async_register(
            "notify",
            "oasira",
            handle_notify_service,
            schema=vol.Schema(
                {
                    vol.Required(ATTR_MESSAGE): cv.string,
                    vol.Optional(ATTR_TITLE): cv.string,
                    vol.Optional(ATTR_DATA): dict,
                },
                extra=vol.ALLOW_EXTRA,
            ),
        )
        async_set_service_schema(
            hass,
            "notify",
            "oasira",
            {
                "name": "Send Oasira alert",
                "description": "Send an alert to Oasira Home.",
                "fields": {
                    "message": {
                        "name": "Message",
                        "description": "The alert message.",
                        "required": True,
                        "example": "Motion detected at the front door.",
                        "selector": {"text": {"multiline": True}},
                    },
                    "title": {
                        "name": "Title",
                        "description": "Optional title included in the alert description.",
                        "example": "Person detected",
                        "selector": {"text": {}},
                    },
                    "data": {
                        "name": "Data",
                        "description": (
                            "Optional object with kind: security, energy, automation, "
                            "or device (default), media_url, and media_source. "
                            "Other fields are not sent."
                        ),
                        "example": {
                            "kind": "security",
                            "media_url": "https://example.com/recording.mp4",
                            "media_source": "media-source://media_source/local/recording.mp4",
                        },
                        "selector": {"object": {}},
                    },
                },
            },
        )
        _LOGGER.info("Registered notify.oasira service using Oasira Home API")


# sampledata
# {
#    email:
#    token:
#    device_name: master_bedroom_tv
#    platform: android
# }
