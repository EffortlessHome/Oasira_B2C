# Oasira Home Integration (`oasira_b2c`)

This directory contains the **Oasira B2C** Home Assistant custom integration. It connects a local Home Assistant instance to the **Oasira Home service** ([https://home.oasira.ai](https://home.oasira.ai)) so Home Assistant devices, state, and automations can power the Oasira Home experience across web, mobile, and TV apps.

## Architecture

This integration now shares a consolidated common module library (`oasira_common`) with the B2B integration. All shared functionality—including sensors, switches, lights, authentication, backup, and business logic—resides in the shared `oasira_common/oasira_common/` directory. Integration-specific behavior (B2C-only platforms, services, and virtual power sensors) remains in the integration root. This eliminates 1,000+ lines of duplicate code and maintains 100% backward compatibility.

## Overview and Purpose

The Oasira B2C integration is the Home Assistant-side component responsible for integrating with Oasira Home and enabling a connected, user-friendly smart home experience beyond Home Assistant's native UI.

**Main functions**
- **Device and platform integration bridge:** Makes Home Assistant devices/entities available to Oasira Home workflows by streaming supported state and safety-related events to Oasira Home ingest APIs
- **Oasira Home service connectivity:** Maintains a hub-paired, authenticated connection to Oasira Home for cloud-backed experiences used by web, mobile, and TV apps
- **Notification and event delivery:** Provides `notify.oasira` and alert/state ingestion so Home Assistant automations and device activity can surface in Oasira Home experiences
- **Local HA capabilities:** Exposes Home Assistant platforms and domain services that support pairing, entity organization, and local automation use cases
- **Virtual power sensors:** Estimates energy usage for light and climate entities to enable energy tracking

**How it fits into the ecosystem**
- Home Assistant remains the local automation and device integration engine
- Oasira B2C securely links that local system to Oasira Home using enrollment-code-based hub pairing and revocable API key
- Oasira Home services/apps consume synchronized data and provide easier, more powerful, and more consistent smart home experience across supported clients (web, mobile, TV)

## Functional Scope

### Core Capabilities

#### Hub Pairing and Cloud Connectivity
- Config flow enrollment via `POST {api_url}/api/ingest/enroll` (one-time code → hub API key)
- Hub key verification on startup (`GET {api_url}/api/ingest/me`) with reauth when revoked/unauthorized
- Hub-paired operation (no Firebase/email-password login flow)

#### Device and Alert Streaming
- Streams eligible `binary_sensor` state to `POST {api_url}/api/ingest/telemetry` (batched, periodic flush, initial snapshot)
- Registered entities must be enabled, visible, and uncategorized; other domains not streamed
- Converts safety/security binary sensor activity to idempotent alerts via `POST {api_url}/api/ingest/alerts`
- Resolves matching alerts when cleared
- Uses `Authorization: Bearer <api_key>` with automatic reauth on `401/403`
- Excludes entities owned by this integration from outbound stream

#### Notifications
- Registers `notify.oasira` (notify domain service) backed by Oasira Home API
- Sends an active, medium-severity alert to `POST {api_url}/api/ingest/alerts` with hub auth
- Accepts `message` (required), optional `title`, optional `data` (including `data.kind`: `security|energy|automation|device`, `data.media_url`, and `data.media_source`)

#### Local Services and Automation Helpers
- **Entity/Organization:** `update_entity`, `add_label_to_entity`
- **Virtual Power:** `add_virtual_power_device`, `remove_virtual_power_device` (persisted in HA storage, reloaded on startup)
- **Deployment:** `deploy_latest_config` (copies packaged blueprints into HA blueprint path, preserving user edits)
- **Startup/Bootstrap:** Label creation (`Favorite`, `NotForSecurityMonitoring`) and motion/security grouping setup

#### Virtual Power Sensors
Estimates energy usage for light and climate entities to enable energy tracking against home's total power consumption.

**How It Works**
- **Light entities (ON):** Estimated power use by type — LED (9W), incandescent (60W), halogen (45W), CFL (15W), fixture (40W)
- **Climate entities (ON):** Estimated power use by type — AC (1500W), heater (1200W), heat pump (1000W), fan (75W), mini-split (800W)
- **When OFF:** Power reads 0W
- **Total Virtual Energy Usage:** Accumulates estimated energy (kWh) across all light and climate devices

**Entity Names**
Descriptive names based on room/area and device type:
- `light.bedroom` → `bedroomlight_virtual_power`
- `light.kitchen` → `kitchenlight_virtual_power`  
- `climate.bedroom` → `bedroomclimate_virtual_power`

**Wattage Overrides**
Override estimated power for specific devices by setting `wattage_override` in profile:
```yaml
virtual_power_profiles:
  - name: bedroomlight
    entity_id: light.bedroom
    wattage_override: 15.0  # Custom override in watts
    always_on: false
    key: light_bedroom
```

**Total Virtual Energy Usage**
- **Unit:** kWh
- **Coverage:** ALL virtual power sensors (lights and climate)
- **Tracking:** Estimated energy based on device types and overrides

**Configuration**
No additional setup needed. Integration automatically:
1. Discovers all light and climate entities
2. Creates virtual power sensors with type-appropriate wattage
3. Tracks energy in `Total Virtual Energy Usage` sensor
4. Allows optional wattage overrides

**Virtual Power Services** (defined in `services.yaml`)
- `add_virtual_power_device`: Add a virtual power device profile
- `update_virtual_power_device`: Update a profile's name, wattage, or always-on setting by its source entity
- `remove_virtual_power_device`: Remove a virtual power device profile by its source entity, generated Oasira power/energy sensor entity, or profile name
- Profiles persist in HA storage and reload on startup

#### Packaged Assets
- `blueprints/` automation and script blueprints
- `deploy_latest_config` copies missing blueprints into the HA blueprint directory (preserves existing user files). Home Assistant logs report copied and preserved counts; deployment fails if no packaged blueprint source exists.
- No frontend panels or static `www` assets shipped with integration

## Shared Architecture (Consolidation)

Both B2C and B2B integrations now share a unified common module library in `oasira_common/oasira_common/`. This consolidation eliminates 1,000+ lines of duplicate code while maintaining 100% backward compatibility.

**Shared Modules (32 total):**
- `auth_helper.py` — Authentication and token management
- `oasira/` — Oasira API client and cloud connectivity
- `ha_helpers.py` — Home Assistant helper functions and utilities
- `auto_area.py` — Automatic area and room management
- `auto_entity.py` — Entity auto-discovery and configuration
- `backup.py` — Integration backup and recovery logic
- `calculations.py` — Sensor calculations and conversions
- `card.py` — Card management utilities
- `care_stream.py` — Oasira Care API event streaming
- `deviceclassgroupsync.py` — Device class grouping synchronization
- Sensor, light, switch, and binary sensor base classes and utilities
- And 20+ additional shared support modules

**Integration-Specific Layers:**
- Each integration maintains a thin wrapper layer for platform-specific behavior
- Integration-level `__init__.py` exports 120+ public classes and functions for IDE support
- All imports are dynamically resolved from the shared common module
- Zero code duplication; changes in common automatically available to both integrations

**Quality Assurance:**
- All modules compile without errors
- Import chains fully validated
- Byte-for-byte synchronization verified
- No circular dependencies
- 100% backward compatible

## Home Assistant Platforms

The integration forwards config entry setup to:

- `switch` (via shared module wrapper)
- `binary_sensor` (via shared module wrapper)
- `sensor` (via shared module wrapper)
- `alarm_control_panel` (B2C-specific platform)
- `button` (B2C-specific platform)

## Services

### `notify.oasira` (notify domain)

Sends an alert through the Oasira Home API. The optional `data.kind` becomes the
alert type (default `device`); the title and message become its description.
An optional non-empty `data.media_url` is forwarded as the alert's `media_url`.
An optional non-empty `data.media_source` is forwarded as the alert's
`media_source`, with surrounding whitespace removed. A Home Assistant
media-source identifier does not by itself make the media accessible to Oasira.
Other `data` fields are not sent.

- **Required:** `message`
- **Optional:** `title`, `data`
- The Home Assistant action editor displays these fields; enter an optional
  `kind`, `media_url`, and `media_source` in the data object.
- **Example:**

```yaml
service: notify.oasira
data:
  title: "Front door"
  message: "Motion detected"
  data:
    kind: security
    media_url: "https://example.com/recording.mp4"
    media_source: "media-source://media_source/local/recording.mp4"
```

### `oasira_b2c.*` domain services

Defined in `services.yaml` in this folder:

- `update_entity` — Assign entity to area
- `add_label_to_entity` — Add label to entity
- `add_virtual_power_device` — Add virtual power device profile
- `remove_virtual_power_device` — Remove virtual power device profile
- `deploy_latest_config` — Copy packaged blueprints to HA blueprint directory

## Installation

### HACS

1. Add this repository as a custom repository in HACS
2. Install Oasira Home
3. Restart Home Assistant
4. Add the integration from Settings > Devices and Services

### Manual

1. Copy this folder to `custom_components/oasira_b2c`
2. Restart Home Assistant
3. Add Oasira Home from Settings > Devices and Services

## Configuration

### First Run
1. During initial setup, provide an enrollment code or existing hub API key
2. The integration validates the key with Oasira Home API
3. Binary sensors are auto-discovered from your Home Assistant setup
4. Virtual power sensors are created for all light and climate entities automatically
5. Motion and security groups are created automatically

### Configuration Options
- Enrollment code or hub API key
- API endpoint URL (defaults to Oasira Home)
- Optional virtual power profile overrides
- Custom alert configurations

## Requirements

- Home Assistant 2024.1 or later with config flow support
- Network access to Oasira Home API endpoint (home.oasira.ai by default)
- Recorder enabled (optional, for event history)
- Python 3.11 or later

Dependencies are declared in `manifest.json` and installed automatically by Home Assistant.

## Support

- Issues: https://github.com/EffortlessHome/Oasira_B2C/issues
- Website: https://www.oasira.ai/
