"""Shared utilities for Home Assistant registry and state data."""

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceRegistry
from homeassistant.helpers.entity_registry import EntityRegistry, RegistryEntry


class HASSComponent:
    """Global Home Assistant instance holder for entity access."""

    _hass_instance: HomeAssistant | None = None

    @classmethod
    def set_hass(cls, hass: HomeAssistant) -> None:
        """Set the Home Assistant instance."""
        cls._hass_instance = hass

    @classmethod
    def get_hass(cls) -> HomeAssistant | None:
        """Get the Home Assistant instance."""
        return cls._hass_instance


def get_all_entities(
    entity_registry: EntityRegistry,
    device_registry: DeviceRegistry,
    area_id: str,
    domains: list[str] | None = None,
) -> list[RegistryEntry]:
    """Return entities assigned directly or indirectly to an area."""
    return [
        entity
        for entity in entity_registry.entities.values()
        if get_area_id(entity, device_registry) == area_id
        and (domains is None or entity.domain in domains)
    ]


def get_area_id(entity: RegistryEntry, device_registry: DeviceRegistry) -> str | None:
    """Get an entity's area ID, inheriting it from its device when needed."""
    if entity.area_id is not None:
        return entity.area_id

    if entity.device_id is not None:
        device = device_registry.async_get(entity.device_id)
        if device is not None:
            return device.area_id

    return None


def all_states_are_off(
    hass: HomeAssistant,
    presence_indicating_entity_ids: list[str],
    on_states: list[str],
) -> bool:
    """Return whether no presence-indicating entity is in an on state."""
    states = [hass.states.get(entity_id) for entity_id in presence_indicating_entity_ids]
    return all(state is None or state.state not in on_states for state in states)


def is_valid_entity(hass: HomeAssistant, entity: RegistryEntry) -> bool:
    """Return whether an entity is enabled and available."""
    if entity.disabled:
        return False

    entity_state = hass.states.get(entity.entity_id)
    return entity_state is None or entity_state.state != STATE_UNAVAILABLE


def friendly_name_for_entity_id(entity_id: str, hass: HomeAssistant) -> str:
    """Return an entity friendly name or fall back to its entity ID."""
    state = hass.states.get(entity_id)
    if state and state.attributes.get("friendly_name"):
        return state.attributes["friendly_name"]
    return entity_id
