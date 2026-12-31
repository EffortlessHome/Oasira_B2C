# Oasira Home (B2C)

[![HACS Badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![Version](https://img.shields.io/badge/version-1.0.1-blue.svg)](https://github.com/Oasira/Oasira)

The **Oasira B2C integration** is the Home Assistant custom integration that connects your local Home Assistant instance to the **Oasira Home service** ([https://home.oasira.ai](https://home.oasira.ai)).

## Overview

Oasira B2C acts as the bridge between your Home Assistant–managed devices and automations and the broader Oasira Home experience. Its primary role is to:

- **Expose and integrate Home Assistant devices** so they can participate in the Oasira Home ecosystem.
- **Communicate with Oasira Home services** (including the Oasira Home website, mobile apps, and TV apps) to enable a more unified, accessible, and powerful smart home experience across interfaces and locations.
- **Synchronize relevant home data and events** with Oasira Home (such as device state/telemetry, safety alerts, and notifications) using a secure, hub-paired connection.
- **Provide local Home Assistant entities and services** that support Oasira-driven workflows while keeping core automations and device control within Home Assistant.

In practice, this integration pairs your Home Assistant hub to Oasira Home with a revocable API key, streams supported device and alert data to Oasira Home’s ingest APIs, and enables features such as `notify.oasira` so automations running in Home Assistant can deliver notifications through the Oasira Home platform. This allows users to manage and interact with their smart home through Oasira’s apps and web experiences while leveraging Home Assistant’s local integrations and automation engine.

## Core Capabilities

- Hub-paired connection to Oasira Home (one-time enrollment code exchange for a revocable hub API key)
- Device state and safety/security alert streaming to the Oasira Home ingest API
- `notify.oasira` service for sending notifications through the Oasira Home API
- Entity, label, virtual power, and deployment services for local Home Assistant workflows
- Area/presence, sleep mode, motion grouping, and other automation-oriented entities and helpers
- Packaged automation and script blueprints

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Add this repository as a custom repository
3. Search for Oasira Home and install
4. Restart Home Assistant
5. Go to Settings > Devices and Services and add Oasira Home

### Manual Installation

1. Copy custom_components/oasira_b2c into your Home Assistant custom_components directory
2. Restart Home Assistant
3. Add Oasira Home from Settings > Devices and Services

## Service Coverage

Domain services (`oasira_b2c.*`) defined in this integration include:

- Entity and organization: `update_entity`, `add_label_to_entity`
- Virtual power estimation: `add_virtual_power_device`, `update_virtual_power_device`, `remove_virtual_power_device`
- Deployment: `deploy_latest_config`

Notification service:

- `notify.oasira` (notify domain): sends alerts to Oasira Home via `POST {api_url}/api/ingest/alerts` using the hub API key.
  - Required: `message`
  - Optional: `title`, `data` (including `data.kind`, `data.media_url`, and `data.media_source`)

For `oasira_b2c` service schemas and fields, see `custom_components/oasira_b2c/services.yaml`.

## Requirements

- Home Assistant with config flow support
- Recorder integration enabled
- Network access to the configured Oasira Home API endpoint

Python dependencies are declared in custom_components/oasira_b2c/manifest.json and installed by Home Assistant.

## Support

- Documentation: https://www.oasira.ai/
- Issues: https://github.com/EffortlessHome/Oasira_B2C/issues

## Configuration

### Initial Setup

1. In the Oasira Home app, open **Settings → Home Assistant hubs** and create an enrollment code.
2. In Home Assistant, go to **Settings > Devices & services > Add integration** and search for **Oasira Home**.
3. Enter the Oasira Home server URL (default: `https://homeapi.oasira.ai`; either the base URL or full `/api/ingest/enroll` endpoint is accepted), the one-time enrollment code, and a name for this hub.
4. The code is exchanged for a revocable hub API key (no email/password login). If the key is later revoked, Home Assistant starts reauth and asks for a fresh enrollment code.

### Device stream

Once paired, the integration streams Home Assistant state to the Oasira Home backend using the hub key:

- An initial snapshot of tracked entities is sent on startup.
- State changes for `binary_sensor` entities are batched and posted to `POST /api/ingest/telemetry` every 30 seconds.
- On each 30-second telemetry interval (and at startup), the integration sums all `sensor` entities that report power in `W` or `kW` and posts aggregate telemetry readings: `sensor.oasira_total_power_usage` (`sensor_type: total_power`, unit `W`, instantaneous total) and `sensor.oasira_total_energy_daily` (`sensor_type: total_energy_daily`, unit `kWh`, accumulated since local midnight and persisted across restarts). This provides both a live power series and a daily energy total for Oasira Home.
- Binary sensors with device classes `smoke`, `gas`, `heat`, `moisture`, `water`, and `safety` produce critical alerts, and `problem` sensors produce medium alerts, at `POST /api/ingest/alerts`; clearing a sensor resolves its matching alert. Door, window, opening, vibration, tamper, motion, and occupancy sensors do not produce automatic alerts. Use automations calling `notify.oasira` for notifications from those sensors.
- The hub key is sent as `Authorization: Bearer <key>`. If the backend rejects it with 401/403, streaming pauses and Home Assistant starts re-pair (reauth).

Only registered binary sensor entities that are enabled, visible, and not categorized are included for per-entity streaming; entities owned by this integration are excluded. Unregistered binary sensor states are also eligible. The total power aggregate includes enabled, non-hidden power sensors (W/kW) from any source.

### Notifications

The integration registers `notify.oasira`, which posts alerts to Oasira Home:

- Endpoint: `POST {api_url}/api/ingest/alerts`
- Auth: `Authorization: Bearer <hub api_key>`
- Payload: a single active, medium-severity alert with a unique external ID. The
  optional `data.kind` becomes the alert type (default `device`), and the title
  and message become its description. An optional non-empty `data.media_url`
  is forwarded as the alert's `media_url`. An optional non-empty
  `data.media_source` is forwarded unchanged as the alert's `media_source` (apart
  from surrounding whitespace). A Home Assistant media-source identifier does
  not by itself make the media accessible to Oasira. Other `data` fields are
  not sent.

Example:

```yaml
service: notify.oasira
data:
  title: "Person detected"
  message: "A person was detected at the front door"
  data:
    kind: security
    media_url: "https://example.com/recording.mp4"
    media_source: "media-source://media_source/local/recording.mp4"
```

No `configuration.yaml`, custom panel, or external-directory configuration is required.

The integration does not currently ship frontend assets. The `deploy_latest_config` service and Deploy Latest Oasira Config button copy missing packaged automation and script blueprints into the Home Assistant blueprint directory without overwriting existing files. The Home Assistant logs report how many files were copied or preserved, and missing blueprint sources cause deployment to fail.

Alert and event blueprints can optionally send an Oasira notification with a
configured title and message. Notifications are disabled by default; enable
them and enter a message in the automation's blueprint settings. Titles and
messages support Home Assistant templates. The auto-update notification runs
after its update actions and may not run if an update restarts Home Assistant.
Previously deployed blueprint files are not overwritten automatically; update
those copies separately to make the new settings available.
After updating the door-activated or motion-activated lighting blueprints,
reselect the area in existing automations if Home Assistant reports an invalid
area input.

The humidity alarm uses numeric percentage thresholds, defaulting to 75% high
and 40% low. Existing automations that used threshold sensors must be
reconfigured with their desired numeric values after updating the blueprint.

The camera motion recording blueprint records a 15-second clip and sends an
Oasira motion notification with its media source, without AI analysis. Clips
are written directly under `/media` using the camera entity ID and a timestamp.
The camera must support recording, and Home Assistant must allow writes there.

The oven start and end blueprints compare temperature readings 30 minutes
apart, beginning on the hour and half-hour. Comparisons in progress are lost
when Home Assistant restarts or automations are reloaded. Nonnumeric readings
do not trigger actions.

### Required Information

- **Oasira Home URL**: API base URL (default: `https://homeapi.oasira.ai`; the integration normalizes `/v1`, `/api`, `/api/ingest`, `/api/ingest/enroll`, or `/api/public` suffixes)
- **Enrollment code**: One-time code created in the Oasira Home app
- **Hub name**: Friendly name for this Home Assistant instance

### Requirements

- Home Assistant **2024.1+**
- `recorder` integration enabled (for integration dependencies/features that rely on it)
- Network access to the configured Oasira Home API endpoint

---

## 🏗️ Architecture: Local-First by Design

```
┌─────────────────────────────────────┐
│           Your Home Network         │
│                                     │
│  ┌──────────────────────────────┐   │
│  │       Home Assistant         │   │
│  │  local automations and state │   │
│  └──────────────┬───────────────┘   │
└─────────────────┼───────────────────┘
                  │ binary sensor telemetry,
                  │ safety alerts, and
                  │ periodic power/energy totals
                  ▼
        ┌────────────────────┐
        │  Oasira Home Cloud │
        └────────────────────┘
```

✅ Home Assistant automations run **locally**
⚠️ When paired, the integration sends state and metadata for enabled, non-hidden `binary_sensor` entities to the Oasira Home cloud, plus periodic total-power and daily accumulated-energy telemetry (from W/kW sensors) for energy tracking. Relevant safety binary sensors also generate cloud alerts.
