"""Category 0820 bathroom heater (YUBA / 风暖浴霸) protocols.

Sources:
- Official 0820/RB20VL1 & 0820/54BA1C web control pages on app.psmartcloud.com
- Community verified logic from YUAN121300/panasonic_smart_china_Aircle,
  mcdona1d/panasonic_smart_china, Sugsss/panasonic_smart_china_ha, and
  Aha-chen/panasonic_smart_cn.
"""
from __future__ import annotations

from .base import (
    API_BASE,
    CATEGORY_YUBA,
    VERIFICATION_EXPERIMENTAL,
    VERIFICATION_LIVE,
    VERIFICATION_PROTOCOL,
    DeclarativeLightSpec,
)

YUBA_DEVICE_CATEGORY = CATEGORY_YUBA

DEVICE_SUBTYPE_YUBA = "YUBA"
DEVICE_SUBTYPE_YUBA_54BA1C = "YUBA_54BA1C"
DEVICE_SUBTYPE_YUBA_JDBQVL2 = "YUBA_JDBQVL2"

RUN_MODE_STANDBY = "待机"
RUN_MODE_HEAT = "取暖"
RUN_MODE_EXAIR = "换气"
RUN_MODE_COOL_DRY = "凉干燥"
RUN_MODE_HEAT_DRY = "热干燥"
RUN_MODE_EXAIR_HIGH = "换气（强）"
RUN_MODE_EXAIR_LOW = "换气（弱）"
RUN_MODE_COOL_DRY_HIGH = "凉干燥（强）"
RUN_MODE_COOL_DRY_LOW = "凉干燥（弱）"
RUN_MODE_HEAT_DRY_HIGH = "热干燥（强）"
RUN_MODE_HEAT_DRY_LOW = "热干燥（弱）"
RUN_MODE_VENT_24H = "24小时换气"
RUN_MODE_STERILIZE = "除菌"
RUN_MODE_SMART_AUTO = "一键智能"

# Official 0820/RB20VL1 constants.js RUNNING_MODE & MODE tables.
YUBA_RUN_MODE_TO_OPTION = {
    0x00: RUN_MODE_STANDBY,
    0x20: RUN_MODE_STANDBY,
    0x25: RUN_MODE_HEAT,
    0x26: RUN_MODE_EXAIR,
    0x28: RUN_MODE_COOL_DRY,
    0x2A: RUN_MODE_HEAT_DRY,
}

# Writable options preserve exact RB20VL1 wire values (0x00 standby for RB20VL1).
YUBA_OPTION_TO_RUN_MODE = {
    RUN_MODE_STANDBY: 0x00,
    RUN_MODE_HEAT: 0x25,
    RUN_MODE_EXAIR: 0x26,
    RUN_MODE_COOL_DRY: 0x28,
    RUN_MODE_HEAT_DRY: 0x2A,
}

# Official 0820/RB20VL1 index.js setModeCallBack: when switching mode the
# page echoes the device's remembered per-mode timeSet field back verbatim.
YUBA_RUN_MODE_TIME_FIELDS = {
    0x25: "remWarmTimeSet",
    0x26: "remAirHighTimeSet",
    0x28: "remCoolHighTimeSet",
    0x2A: "remHotHighTimeSet",
}

# Official 0820/54BA1C api_utility.js + Sugsss/Aha-chen verified mode table.
YUBA_54BA1C_RUN_MODE_TO_OPTION = {
    0x00: RUN_MODE_STANDBY,
    32: RUN_MODE_STANDBY,
    33: RUN_MODE_SMART_AUTO,
    37: RUN_MODE_HEAT,
    38: RUN_MODE_EXAIR_HIGH,
    39: RUN_MODE_EXAIR_LOW,
    40: RUN_MODE_COOL_DRY_HIGH,
    41: RUN_MODE_COOL_DRY_LOW,
    42: RUN_MODE_HEAT_DRY_HIGH,
    43: RUN_MODE_HEAT_DRY_LOW,
    44: RUN_MODE_VENT_24H,
    45: RUN_MODE_STERILIZE,
}

YUBA_54BA1C_OPTION_TO_RUN_MODE = {
    RUN_MODE_STANDBY: 32,
    RUN_MODE_SMART_AUTO: 33,
    RUN_MODE_HEAT: 37,
    RUN_MODE_EXAIR_HIGH: 38,
    RUN_MODE_EXAIR_LOW: 39,
    RUN_MODE_COOL_DRY_HIGH: 40,
    RUN_MODE_COOL_DRY_LOW: 41,
    RUN_MODE_HEAT_DRY_HIGH: 42,
    RUN_MODE_HEAT_DRY_LOW: 43,
    RUN_MODE_VENT_24H: 44,
    RUN_MODE_STERILIZE: 45,
}

# Mode-specific required companion fields for FV-54BA1C (verified live in Sugsss).
YUBA_54BA1C_RUN_MODE_LINKED_CHANGES = {
    33: {"timeSet": 255, "windDirectionSet": 6, "windKindSet": 1},
    37: {"timeSet": 16, "windDirectionSet": 6, "windKindSet": 1},
    38: {"timeSet": 35},
    39: {"timeSet": 35},
    40: {"timeSet": 16, "windDirectionSet": 6, "windKindSet": 1},
    41: {"timeSet": 16, "windDirectionSet": 6, "windKindSet": 1},
    42: {"timeSet": 16, "windDirectionSet": 6, "windKindSet": 1},
    43: {"timeSet": 16, "windDirectionSet": 6, "windKindSet": 1},
    44: {"timeSet": 35},
    45: {"timeSet": 12, "windDirectionSet": 6, "windKindSet": 2, "gasCheckSet": 1},
}

# Official 0820/RB20VL1 constants.js timer constants.
YUBA_TIME_CONTINUOUS = 0x23
YUBA_LEFT_TIME_CONTINUOUS = 0x0D
YUBA_TIME_CONTINUOUS_TEXT = "连续"

# Official 0820/RB20VL1 index.js sendTime() & 0820/54BA1C index.js setTime()
# (inverse verified in 0820/54BA1C common.js and live dumps #16 / #28):
#   <= 60 min: wire = minutes // 5       (15->3, 30->6, 60->12)
#   >  60 min: wire = minutes // 30 + 10 (180->16, 360->22)
#   continuous: 0x23 (35)
YUBA_TIME_SET_OPTIONS = {
    3: "15分钟",
    6: "30分钟",
    12: "1小时",
    16: "3小时",
    22: "6小时",
    YUBA_TIME_CONTINUOUS: YUBA_TIME_CONTINUOUS_TEXT,
}

YUBA_MODE_ALLOWED_TIME_SETS = {
    0x00: (),
    0x20: (),
    0x25: (3, 6, 12, 16),
    0x26: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x28: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x2A: (3, 6, 12, 16, 22),
}

# JDBQVL2 shares the 0x1x (RT_* physical panel), 0x2x (APP_*), and
# 0x3x (SRV_*) runningMode family from official 0820/54BA1C constants.js.
# Map strong/weak and physical/server variants onto the 5 writable HA options
# so SelectEntity.state stays valid instead of displaying unknown.
YUBA_JDBQVL2_RUN_MODE_TO_OPTION = {
    0x00: RUN_MODE_STANDBY,
    0x20: RUN_MODE_STANDBY,
    0x30: RUN_MODE_STANDBY,
    0x15: RUN_MODE_HEAT,
    0x25: RUN_MODE_HEAT,
    0x35: RUN_MODE_HEAT,
    0x16: RUN_MODE_EXAIR,
    0x26: RUN_MODE_EXAIR,
    0x36: RUN_MODE_EXAIR,
    0x17: RUN_MODE_EXAIR,
    0x27: RUN_MODE_EXAIR,
    0x37: RUN_MODE_EXAIR,
    0x18: RUN_MODE_COOL_DRY,
    0x28: RUN_MODE_COOL_DRY,
    0x38: RUN_MODE_COOL_DRY,
    0x19: RUN_MODE_COOL_DRY,
    0x29: RUN_MODE_COOL_DRY,
    0x39: RUN_MODE_COOL_DRY,
    0x1A: RUN_MODE_HEAT_DRY,
    0x2A: RUN_MODE_HEAT_DRY,
    0x3A: RUN_MODE_HEAT_DRY,
    0x1B: RUN_MODE_HEAT_DRY,
    0x2B: RUN_MODE_HEAT_DRY,
    0x3B: RUN_MODE_HEAT_DRY,
}

YUBA_JDBQVL2_MODE_ALLOWED_TIME_SETS = {
    0x00: (),
    0x20: (),
    0x30: (),
    0x15: (3, 6, 12, 16),
    0x25: (3, 6, 12, 16),
    0x35: (3, 6, 12, 16),
    0x16: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x26: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x36: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x17: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x27: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x37: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x18: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x28: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x38: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x19: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x29: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x39: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    0x1A: (3, 6, 12, 16, 22),
    0x2A: (3, 6, 12, 16, 22),
    0x3A: (3, 6, 12, 16, 22),
    0x1B: (3, 6, 12, 16, 22),
    0x2B: (3, 6, 12, 16, 22),
    0x3B: (3, 6, 12, 16, 22),
}

# Field names verified from the 48-field JDBQVL2 status_all dump (issue #16)
# and companion-field contract from official 0820/54BA1C menuPage.js &
# 0820/RB20VL1 index.js.
YUBA_JDBQVL2_RUN_MODE_REMEMBERED_FIELDS = {
    0x25: {
        "timeSet": "remWarmTimeSet",
        "windDirectionSet": "remWarmWindDirec",
        "windKindSet": "remWarmWindKind",
    },
    0x26: {
        "timeSet": "remVentilationTimeSet",
    },
    0x28: {
        "timeSet": "remCoolDryTimeSet",
        "windDirectionSet": "remCoolDryWindDirec",
        "windKindSet": "remCoolDryWindKind",
    },
    0x2A: {
        "timeSet": "remHotDryTimeSet",
        "windDirectionSet": "remHotDryWindDirec",
        "windKindSet": "remHotDryWindKind",
    },
}

YUBA_ALARM_STATUS_MAP = {
    0x00: "正常",
    0x01: "F12",
    0x02: "F15",
    0x03: "F16",
    0x04: "F21",
    0x05: "F20",
    0x06: "F17",
    0x07: "F01",
    0x08: "F03",
    0x09: "F02",
    0x0A: "WiFi状态指示灯闪烁 网络异常",
}

YUBA_SIGNATURE_KEYS = frozenset(
    {
        "warmTempset",
        "warmTempSet",
        "lightSet",
        "windKindSet",
        "windDirectionSet",
        "timeSet",
        "timeHourLeft",
        "timeMinuteLeft",
        "DIYnextRunningMode",
        "DIYnextWarmTempset",
        "DIYnextwindDirectionSet",
        "DIYnextwindKindSet",
        "DIYnextTimeSet",
        "DIYnextStepNo",
    }
)

YUBA_STATUS_ALL_FIELD_MAP = {
    "runningMode": "runM",
}

DEFAULT_YUBA_PARAMS = {
    "runM": 255,
    "lightSet": 255,
    "timeSet": 255,
    "timeHourLeft": 255,
    "timeMinuteLeft": 255,
    "alarmStatus": 0,
    "offline": 0,
    "otaStatus": 0,
    "warmTempset": 255,
    "windDirectionSet": 255,
    "windKindSet": 255,
}

YUBA_SET_DEFAULT_PARAMS = {
    "runningMode": 255,
    "warmTempset": 255,
    "windDirectionSet": 255,
    "windKindSet": 255,
    "timeSet": 255,
    "lightSet": 255,
    "DIYnextRunningMode": 255,
    "DIYnextWarmTempset": 255,
    "DIYnextwindDirectionSet": 255,
    "DIYnextwindKindSet": 255,
    "DIYnextTimeSet": 255,
    "DIYnextStepNo": 2,
}

YUBA_54BA1C_SET_DEFAULT_PARAMS = {
    "runningMode": 255,
    "warmTempset": 255,
    "windDirectionSet": 255,
    "windKindSet": 255,
    "timeSet": 255,
    "gasCheckSet": 255,
    "DIYnextRunningMode": 255,
    "DIYnextWarmTempset": 255,
    "DIYnextwindDirectionSet": 255,
    "DIYnextwindKindSet": 255,
    "DIYnextTimeSet": 255,
    "DIYnextStepNo": 5,
}

YUBA_SET_FIELD_NAME_MAP = {
    "runM": "runningMode",
}

YUBA_SAFE_CONTROL_KEYS = [
    "runningMode",
    "timeSet",
    "lightSet",
]

YUBA_JDBQVL2_SAFE_CONTROL_KEYS = [
    "runningMode",
    "timeSet",
    "lightSet",
    "windDirectionSet",
    "windKindSet",
]

YUBA_54BA1C_SAFE_CONTROL_KEYS = [
    "runningMode",
    "warmTempset",
    "windDirectionSet",
    "windKindSet",
    "timeSet",
    "gasCheckSet",
]

YUBA_CONTROL_BEAN_KEYS = tuple(YUBA_SET_DEFAULT_PARAMS.keys())
YUBA_54BA1C_CONTROL_BEAN_KEYS = tuple(YUBA_54BA1C_SET_DEFAULT_PARAMS.keys())

YUBA_EXTRA_SELECTS = (
    {
        "field": "timeSet",
        "options": YUBA_TIME_SET_OPTIONS,
        "options_by_field_value": {
            "field": "runM",
            "allowed_values": YUBA_MODE_ALLOWED_TIME_SETS,
        },
        "suffix": "timer",
        "name_suffix": "定时",
        "icon": "mdi:timer-outline",
    },
)

YUBA_JDBQVL2_EXTRA_SELECTS = (
    {
        "field": "timeSet",
        "options": YUBA_TIME_SET_OPTIONS,
        "options_by_field_value": {
            "field": "runM",
            "allowed_values": YUBA_JDBQVL2_MODE_ALLOWED_TIME_SETS,
        },
        "suffix": "timer",
        "name_suffix": "定时",
        "icon": "mdi:timer-outline",
    },
)

YUBA_LIGHTS = (
    DeclarativeLightSpec(
        field="lightSet",
        name_suffix="照明",
        unique_suffix="light",
    ),
)

YUBA_PROTOCOLS = {
    DEVICE_SUBTYPE_YUBA_54BA1C: {
        "label": "YUBA-54BA1C",
        "categories": frozenset({CATEGORY_YUBA}),
        "verification": VERIFICATION_LIVE,
        "get_url": f"{API_BASE}ADevGetStatusInfoFV54BA1C",
        "set_url": f"{API_BASE}ADevSetStatusInfoFV54BA1C",
        "default_params": {**DEFAULT_YUBA_PARAMS, "gasCheckSet": 255},
        "control_params": YUBA_54BA1C_SET_DEFAULT_PARAMS,
        "merge_current_status_for_control": False,
        "single_field_commands": True,
        "safe_control_keys": YUBA_54BA1C_SAFE_CONTROL_KEYS,
        "control_bean_keys": YUBA_54BA1C_CONTROL_BEAN_KEYS,
        "preset_to_air_volume": {},
        "air_volume_to_preset": {},
        "air_volume_steps": [],
        "run_mode_to_option": YUBA_54BA1C_RUN_MODE_TO_OPTION,
        "option_to_run_mode": YUBA_54BA1C_OPTION_TO_RUN_MODE,
        "run_mode_linked_changes": YUBA_54BA1C_RUN_MODE_LINKED_CHANGES,
        "power_via_run_mode": True,
        "standby_run_mode": 32,
        "default_on_run_mode": 37,
        "signature_keys": YUBA_SIGNATURE_KEYS,
        "dev_sub_type_prefixes": ("54BA1C", "FV-54BA1C"),
        "pin_by_dev_sub_type": True,
        "extra_selects": (),
        "status_request_id": 100,
        "set_request_id": 52,
        "uses_status_all": False,
        "status_all_field_map": YUBA_STATUS_ALL_FIELD_MAP,
        "status_identity_top_level": True,
        "set_field_name_map": YUBA_SET_FIELD_NAME_MAP,
        "set_identity_top_level": True,
        "use_xtoken_header": True,
        "referer_template": (
            "https://app.psmartcloud.com/ca/cn/0820/54BA1C/index.html"
            "?deviceId={device_id}&devType=FV-54BA1C"
        ),
        "supports_fan_entity": False,
        "supports_holiday_switch": False,
        "has_yuba_sensors": True,
    },
    DEVICE_SUBTYPE_YUBA: {
        "label": "YUBA",
        "categories": frozenset({CATEGORY_YUBA}),
        "verification": VERIFICATION_PROTOCOL,
        "get_url": f"{API_BASE}ADevGetStatusInfoFV54BA1C",
        "set_url": f"{API_BASE}ADevSetStatusInfoFV54BA1C",
        "default_params": DEFAULT_YUBA_PARAMS,
        "control_params": YUBA_SET_DEFAULT_PARAMS,
        "merge_current_status_for_control": False,
        "single_field_commands": True,
        "safe_control_keys": YUBA_SAFE_CONTROL_KEYS,
        "control_bean_keys": YUBA_CONTROL_BEAN_KEYS,
        "preset_to_air_volume": {},
        "air_volume_to_preset": {},
        "air_volume_steps": [],
        "run_mode_to_option": YUBA_RUN_MODE_TO_OPTION,
        "option_to_run_mode": YUBA_OPTION_TO_RUN_MODE,
        "power_via_run_mode": True,
        "standby_run_mode": 0x00,
        "default_on_run_mode": 0x26,
        "signature_keys": YUBA_SIGNATURE_KEYS,
        "raw_signature_keys": YUBA_SIGNATURE_KEYS,
        "min_signature_score": 2,
        "probe_priority": 1,
        "pin_by_dev_sub_type": True,
        "dev_sub_type_prefixes": (
            "AIRCLE",
            "RB20VL1",
            "FV-RB20VL1",
            "RB20VD1",
            "FV-RB20VD1",
        ),
        "run_mode_time_fields": YUBA_RUN_MODE_TIME_FIELDS,
        "extra_selects": YUBA_EXTRA_SELECTS,
        "lights": YUBA_LIGHTS,
        "status_request_id": 2,
        "set_request_id": 0,
        "uses_status_all": False,
        "status_all_field_map": YUBA_STATUS_ALL_FIELD_MAP,
        "status_identity_top_level": True,
        "set_field_name_map": YUBA_SET_FIELD_NAME_MAP,
        "set_identity_top_level": True,
        "use_xtoken_header": True,
        "referer_template": (
            "https://app.psmartcloud.com/ca/cn/0820/RB20VL1/index.html"
            "?deviceId={device_id}&usrId={usr_id}&SSID={ssid}"
            "&devType={dev_type}&deviceName={device_name}"
        ),
        "supports_fan_entity": False,
        "supports_holiday_switch": False,
        "has_yuba_sensors": True,
    },
    DEVICE_SUBTYPE_YUBA_JDBQVL2: {
        "label": "YUBA-JDBQVL2",
        "categories": frozenset({CATEGORY_YUBA}),
        "verification": VERIFICATION_EXPERIMENTAL,
        "get_url": f"{API_BASE}UsrGetBindDevInfo",
        "set_url": f"{API_BASE}ADevSetStatusInfoFV54BA1C",
        "default_params": DEFAULT_YUBA_PARAMS,
        "control_params": YUBA_SET_DEFAULT_PARAMS,
        "merge_current_status_for_control": False,
        "single_field_commands": True,
        "safe_control_keys": YUBA_JDBQVL2_SAFE_CONTROL_KEYS,
        "control_bean_keys": YUBA_CONTROL_BEAN_KEYS,
        "preset_to_air_volume": {},
        "air_volume_to_preset": {},
        "air_volume_steps": [],
        "run_mode_to_option": YUBA_JDBQVL2_RUN_MODE_TO_OPTION,
        "option_to_run_mode": YUBA_OPTION_TO_RUN_MODE,
        "run_mode_remembered_fields": YUBA_JDBQVL2_RUN_MODE_REMEMBERED_FIELDS,
        "power_via_run_mode": True,
        "standby_run_mode": 0x00,
        "default_on_run_mode": 0x26,
        "signature_keys": YUBA_SIGNATURE_KEYS,
        "raw_signature_keys": YUBA_SIGNATURE_KEYS,
        "min_signature_score": 2,
        "probe_priority": 1,
        "dev_sub_type_prefixes": ("JDBQVL2", "FV-JDBQVL2"),
        "pin_by_dev_sub_type": True,
        "extra_selects": YUBA_JDBQVL2_EXTRA_SELECTS,
        "lights": YUBA_LIGHTS,
        "status_request_id": 2,
        "set_request_id": 0,
        "uses_status_all": True,
        "status_all_only": True,
        "status_all_field_map": YUBA_STATUS_ALL_FIELD_MAP,
        "status_identity_top_level": True,
        "set_field_name_map": YUBA_SET_FIELD_NAME_MAP,
        "set_identity_top_level": True,
        "use_xtoken_header": True,
        "referer_template": (
            "https://app.psmartcloud.com/ca/cn/0820/RB20VL1/index.html"
            "?deviceId={device_id}&usrId={usr_id}&SSID={ssid}"
            "&devType={dev_type}&deviceName={device_name}"
        ),
        "supports_fan_entity": False,
        "supports_holiday_switch": False,
        "has_yuba_sensors": True,
    },
}

YUBA_SENSOR_KEYS_BY_SUBTYPE = {
    DEVICE_SUBTYPE_YUBA: (),
    DEVICE_SUBTYPE_YUBA_54BA1C: (),
    DEVICE_SUBTYPE_YUBA_JDBQVL2: (),
}
