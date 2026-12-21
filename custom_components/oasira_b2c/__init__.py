"""Oasira B2C integration."""

# Main setup
from .oasira_common.oasira_common.b2c import *  # noqa: F403

# Oasira API Client
from .oasira_common.oasira_common.oasira import (  # noqa: F401
    OasiraAPIClient,
    OasiraAPIError,
    CUSTOMER_API,
    SECURITY_API,
    FIREBASE_AUTH_URL,
    FIREBASE_TOKEN_URL,
)

# Common shared classes and utilities
from .oasira_common.oasira_common.alarm_control_panel import AlarmControlPanel  # noqa: F401
from .oasira_common.oasira_common.area_manager import AreaManager  # noqa: F401
from .oasira_common.oasira_common.auth_helper import (  # noqa: F401
    ensure_valid_id_token,
    get_valid_id_token,
    refresh_firebase_id_token,
    safe_api_call,
    with_token_refresh,
)
from .oasira_common.oasira_common.auto_area import AutoArea, AutoAreasError  # noqa: F401
from .oasira_common.oasira_common.auto_entity import AutoEntity  # noqa: F401
from .oasira_common.oasira_common.backup import (  # noqa: F401
    BackupAgentUnreachableError,
    CareBackupAgent,
    async_get_backup_agents,
    async_notify_backup_listeners,
    async_register_backup_agents_listener,
)
from .oasira_common.oasira_common.binary_sensor import (  # noqa: F401
    BinaryMedAlertSensor,
    CarbonMonoxideGroup,
    DoorGroup,
    InBedSensor,
    MonitoringAlarm,
    MoistureGroup,
    SecurityMotionGroup,
    SleepingSensor,
    SmartApplianceSensor,
    SmokeGroup,
    SomeoneHomeSensor,
    WindowGroup,
    checkforlabel,
)
from .oasira_common.oasira_common.blueprint_deploy import (  # noqa: F401
    async_deploy_blueprints,
    deploy_blueprints,
)
from .oasira_common.oasira_common.button import (  # noqa: F401
    DeployLatestConfigButton,
    OasiraAddonInstallButton,
    OasiraAddonStartButton,
)
from .oasira_common.oasira_common.calculations import (  # noqa: F401
    calculate_all,
    calculate_last,
    calculate_max,
    calculate_mean,
    calculate_median,
    calculate_min,
    calculate_none,
    calculate_one,
    is_bool,
    is_float,
)
from .oasira_common.oasira_common.config_flow import ConfigFlow, EnrollmentError, is_hub_entry, normalize_api_url  # noqa: F401
from .oasira_common.oasira_common.const import (  # noqa: F401
    DOMAIN,
    LABELS,
    NAME,
)
from .oasira_common.oasira_common.conversation import OasiraConversationEntity  # noqa: F401
from .oasira_common.oasira_common.device_stream import OasiraHomeDeviceStreamer  # noqa: F401
from .oasira_common.oasira_common.device_tracker import OasiraDeviceTracker  # noqa: F401
from .oasira_common.oasira_common.deviceclassgroupsync import DeviceClassGroupSync  # noqa: F401
from .oasira_common.oasira_common.event import EventHandler  # noqa: F401
from .oasira_common.oasira_common.facerecognition import PersonFaceRecognitionSensor  # noqa: F401
from .oasira_common.oasira_common.ha_helpers import (  # noqa: F401
    HASSComponent,
    all_states_are_off,
    friendly_name_for_entity_id,
    get_all_entities,
    get_area_id,
    is_valid_entity,
)
from .oasira_common.oasira_common.humidity import HumiditySensor  # noqa: F401
from .oasira_common.oasira_common.light import AllLightGroup, AutoLightGroup  # noqa: F401
from .oasira_common.oasira_common.MotionSensorGrouper import MotionSensorGrouper  # noqa: F401
from .oasira_common.oasira_common.sensor import (  # noqa: F401
    AverageHumiditySensor,
    AverageTemperatureSensor,
    ConfigSensor,
    HighTemperatureTomorrowSensor,
    OasiraAddonStatusSensor,
    TotalEnergySensor,
    VirtualIlluminanceSensor,
    VirtualPowerSensor,
)
from .oasira_common.oasira_common.sleep_mode import SleepModeSwitch  # noqa: F401
from .oasira_common.oasira_common.smart_appliance_conversion import SmartApplianceConversionSwitch  # noqa: F401
from .oasira_common.oasira_common.stt import OasiraSTTEntity  # noqa: F401
from .oasira_common.oasira_common.switch import (  # noqa: F401
    DisableMotionLightingSwitch,
    MedicalAlertAlarmSwitch,
    MonitoringAlarmSwitch,
    PresenceSimulationSwitch,
)
from .oasira_common.oasira_common.virtualpowersensor import (  # noqa: F401
    FakeDeviceVirtualPowerSensor,
    TotalEnergySensor,
    VirtualPowerSensor,
    VirtualPowerSensorAlwaysOn,
)

__all__ = [
    # Setup
    "async_setup_entry",
    "async_unload_entry",
    # Oasira API
    "OasiraAPIClient",
    "OasiraAPIError",
    "CUSTOMER_API",
    "SECURITY_API",
    "FIREBASE_AUTH_URL",
    "FIREBASE_TOKEN_URL",
    # Core classes
    "HASSComponent",
    "AreaManager",
    "AutoArea",
    "AutoAreasError",
    "AutoEntity",
    "EventHandler",
    "MotionSensorGrouper",
    "DeviceClassGroupSync",
    "OasiraHomeDeviceStreamer",
    # Backup
    "CareBackupAgent",
    "BackupAgentUnreachableError",
    "async_get_backup_agents",
    "async_notify_backup_listeners",
    "async_register_backup_agents_listener",
    # Auth
    "ensure_valid_id_token",
    "get_valid_id_token",
    "refresh_firebase_id_token",
    "safe_api_call",
    "with_token_refresh",
    # Config flow
    "ConfigFlow",
    "EnrollmentError",
    "is_hub_entry",
    "normalize_api_url",
    # Sensors
    "AverageHumiditySensor",
    "AverageTemperatureSensor",
    "ConfigSensor",
    "HighTemperatureTomorrowSensor",
    "OasiraAddonStatusSensor",
    "TotalEnergySensor",
    "VirtualIlluminanceSensor",
    # Binary sensors
    "BinaryMedAlertSensor",
    "MonitoringAlarm",
    "SleepingSensor",
    "SomeoneHomeSensor",
    "SmartApplianceSensor",
    "InBedSensor",
    "SecurityMotionGroup",
    "WindowGroup",
    "DoorGroup",
    "CarbonMonoxideGroup",
    "MoistureGroup",
    "SmokeGroup",
    # Switches
    "MedicalAlertAlarmSwitch",
    "MonitoringAlarmSwitch",
    "PresenceSimulationSwitch",
    "DisableMotionLightingSwitch",
    "SleepModeSwitch",
    "SmartApplianceConversionSwitch",
    # Lights
    "AutoLightGroup",
    "AllLightGroup",
    # Other platform entities
    "OasiraSTTEntity",
    "PersonFaceRecognitionSensor",
    "OasiraDeviceTracker",
    "OasiraConversationEntity",
    "DeployLatestConfigButton",
    "OasiraAddonInstallButton",
    "OasiraAddonStartButton",
    "AlarmControlPanel",
    "HumiditySensor",
    # Virtual power
    "VirtualPowerSensor",
    "VirtualPowerSensorAlwaysOn",
    "FakeDeviceVirtualPowerSensor",
    # Utilities
    "calculate_all",
    "calculate_last",
    "calculate_max",
    "calculate_mean",
    "calculate_median",
    "calculate_min",
    "calculate_none",
    "calculate_one",
    "is_bool",
    "is_float",
    "get_all_entities",
    "get_area_id",
    "all_states_are_off",
    "is_valid_entity",
    "friendly_name_for_entity_id",
    "checkforlabel",
    "async_deploy_blueprints",
    "deploy_blueprints",
    # Constants
    "DOMAIN",
    "LABELS",
    "NAME",
]
