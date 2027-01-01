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
RUN_MODE_NANOE = "纳诺怡"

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

# Live-verified from 7 FV-JDBQVL2-W device-level diagnostic dumps (issue #27):
#   0=待机, 3=换气, 4=凉干燥, 5=热干燥, 6=纳诺怡.
# 取暖 / 全暖(宝宝模式) are omitted until a live dump confirms 1 vs 2
# (national regulation disables remote heating in the official App).
# Ventilation exposes only timer and volume. Direction and kind persist even
# in standby, so leave them at the no-change sentinel for this mode (#27).
YUBA_JDBQVL2_RUN_MODE_TO_OPTION = {
    0: RUN_MODE_STANDBY,
    3: RUN_MODE_EXAIR,
    4: RUN_MODE_COOL_DRY,
    5: RUN_MODE_HEAT_DRY,
    6: RUN_MODE_NANOE,
}

YUBA_JDBQVL2_OPTION_TO_RUN_MODE = {
    RUN_MODE_STANDBY: 0,
    RUN_MODE_EXAIR: 3,
    RUN_MODE_COOL_DRY: 4,
    RUN_MODE_HEAT_DRY: 5,
    RUN_MODE_NANOE: 6,
}

YUBA_JDBQVL2_MODE_ALLOWED_TIME_SETS = {
    0: (),
    3: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    4: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
    5: (3, 6, 12, 16, 22),
    6: (3, 6, 12, 16, 22, YUBA_TIME_CONTINUOUS),
}

# Live-verified from 开黄灯/开白灯/开夜灯 diagnostic dumps (issue #27).
YUBA_JDBQVL2_LIGHT_MODE_OPTIONS = {
    0: "关闭",
    1: "黄灯",
    2: "白灯",
    3: "夜灯",
}

# Field names verified from the 48-field JDBQVL2 status_all dumps (issues #16 / #27)
# and companion-field contract from official 0820/54BA1C menuPage.js &
# 0820/RB20VL1 index.js.
YUBA_JDBQVL2_RUN_MODE_REMEMBERED_FIELDS = {
    3: {
        "timeSet": "remVentilationTimeSet",
        "windVoSet": "remVentilationWindVoSet",
    },
    4: {
        "timeSet": "remCoolDryTimeSet",
        "windDirectionSet": "remCoolDryWindDirec",
        "windKindSet": "remCoolDryWindKind",
    },
    5: {
        "timeSet": "remHotDryTimeSet",
        "windDirectionSet": "remHotDryWindDirec",
        "windKindSet": "remHotDryWindKind",
    },
    6: {
        "timeSet": "remNanoeTimeSet",
    },
}

# Companion fields observed in live FV-JDBQVL2-W dumps (issue #27) and official
# 0820/54BA1C menuPage.js case 6 (WINDDIR_VAL.AUTO=6, WIND_KIND.PROLIFERATION=2).
# 换气(3) and 纳诺怡(6) do not expose rem*WindDirec / rem*WindKind in statusAll.
YUBA_JDBQVL2_RUN_MODE_LINKED_CHANGES = {
    6: {"windDirectionSet": 6, "windKindSet": 2},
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
    "windVoSet",
]

YUBA_JDBQVL2_SET_DEFAULT_PARAMS = {
    **YUBA_SET_DEFAULT_PARAMS,
    "windVoSet": 255,
}

YUBA_54BA1C_SAFE_CONTROL_KEYS = [
    "runningMode",
    "warmTempset",
    "windDirectionSet",
    "windKindSet",
    "timeSet",
    "gasCheckSet",
]

YUBA_CONTROL_BEAN_KEYS = tuple(YUBA_SET_DEFAULT_PARAMS.keys())
YUBA_JDBQVL2_CONTROL_BEAN_KEYS = tuple(YUBA_JDBQVL2_SET_DEFAULT_PARAMS.keys())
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

# Panel readbacks confirm identical lightSet values for JDBQVL2 (#27) and 54BDT1C (#60).
_YUBA_LIGHT_MODE_SELECT = {
    "field": "lightSet",
    "options": YUBA_JDBQVL2_LIGHT_MODE_OPTIONS,
    "suffix": "light_mode",
    "name_suffix": "照明模式",
    "icon": "mdi:lightbulb-outline",
}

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
    _YUBA_LIGHT_MODE_SELECT,
    {
        "field": "windVoSet",
        # #27: both values are supported by the memory field; panel labels pending.
        "options": {0: "档位 0", 1: "档位 1"},
        "options_by_field_value": {"field": "runM", "allowed_values": {3: (0, 1)}},
        "require_present": True,
        "suffix": "ventilation_volume",
        "name_suffix": "换气风量",
        "icon": "mdi:fan",
    },
    {
        "field": "windKindSet",
        "options": {1: "集中", 2: "扩散"},
        "options_by_field_value": {
            "field": "runM", "allowed_values": {4: (1, 2), 5: (1, 2)},
        },
        "require_present": True,
        "suffix": "dry_wind_kind",
        "name_suffix": "干燥风种",
        "icon": "mdi:weather-windy",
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
        "control_params": YUBA_JDBQVL2_SET_DEFAULT_PARAMS,
        "merge_current_status_for_control": False,
        "single_field_commands": True,
        "safe_control_keys": YUBA_JDBQVL2_SAFE_CONTROL_KEYS,
        "control_bean_keys": YUBA_JDBQVL2_CONTROL_BEAN_KEYS,
        "preset_to_air_volume": {},
        "air_volume_to_preset": {},
        "air_volume_steps": [],
        "run_mode_to_option": YUBA_JDBQVL2_RUN_MODE_TO_OPTION,
        "option_to_run_mode": YUBA_JDBQVL2_OPTION_TO_RUN_MODE,
        "run_mode_linked_changes": YUBA_JDBQVL2_RUN_MODE_LINKED_CHANGES,
        "run_mode_remembered_fields": YUBA_JDBQVL2_RUN_MODE_REMEMBERED_FIELDS,
        "power_via_run_mode": True,
        "standby_run_mode": 0,
        "default_on_run_mode": 3,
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

# Community wire capture: mcdona1d/panasonic_smart_china#20 (CoolBuff).
# Same sentinel bean as RB20, but both status and commands use small integers.
DEVICE_SUBTYPE_YUBA_TB30KL1 = "YUBA_TB30KL1"
_TB30_MODES = {0: RUN_MODE_STANDBY, 4: RUN_MODE_HEAT, 6: RUN_MODE_EXAIR,
               8: RUN_MODE_COOL_DRY, 10: RUN_MODE_HEAT_DRY}
YUBA_PROTOCOLS[DEVICE_SUBTYPE_YUBA_TB30KL1] = {
    **YUBA_PROTOCOLS[DEVICE_SUBTYPE_YUBA],
    "label": "YUBA-TB30KL1",
    "verification": VERIFICATION_EXPERIMENTAL,
    "dev_sub_type_prefixes": ("TB30KL1", "FV-TB30KL1"),
    "run_mode_to_option": _TB30_MODES,
    "option_to_run_mode": {v: k for k, v in _TB30_MODES.items()},
    "default_on_run_mode": 6,
    "status_request_id": 100,
    "set_request_id": 52,
    "referer_template": None,
    "run_mode_time_fields": {4: "remWarmHighTimeSet", 6: "remAirHighTimeSet",
                             8: "remCoolHighTimeSet", 10: "remHotHighTimeSet"},
    "extra_selects": ({**YUBA_EXTRA_SELECTS[0], "options_by_field_value": None},),
    "lights": (DeclarativeLightSpec("lightSet", "照明", "light", on_value=2),),
}

# #60: physical panel and HA readback confirm mode 13 only with both wind fields.
DEVICE_SUBTYPE_YUBA_54BDT1C = "YUBA_54BDT1C"
_BDT_MODES = {**_TB30_MODES, 13: "nanoeX（除菌）"}
YUBA_PROTOCOLS[DEVICE_SUBTYPE_YUBA_54BDT1C] = {
    **YUBA_PROTOCOLS[DEVICE_SUBTYPE_YUBA_TB30KL1],
    "label": "YUBA-54BDT1C",
    "extra_selects": (
        *YUBA_PROTOCOLS[DEVICE_SUBTYPE_YUBA_TB30KL1]["extra_selects"],
        _YUBA_LIGHT_MODE_SELECT,
    ),
    "dev_sub_type_prefixes": ("54BDT1C", "FV-54BDT1C"),
    "exact_sub_type": True,
    "run_mode_to_option": _BDT_MODES,
    "option_to_run_mode": {v: k for k, v in _BDT_MODES.items()},
    "safe_control_keys": [*YUBA_SAFE_CONTROL_KEYS, "windDirectionSet", "windKindSet"],
    "run_mode_linked_changes": {13: {"windDirectionSet": 6, "windKindSet": 2}},
    "run_mode_time_fields": {
        **YUBA_PROTOCOLS[DEVICE_SUBTYPE_YUBA_TB30KL1]["run_mode_time_fields"],
        13: "remDegermTimeSet",
    },
}

YUBA_SENSOR_KEYS_BY_SUBTYPE = {
    DEVICE_SUBTYPE_YUBA_54BDT1C: (),
    DEVICE_SUBTYPE_YUBA_TB30KL1: (),
    DEVICE_SUBTYPE_YUBA: (),
    DEVICE_SUBTYPE_YUBA_54BA1C: (),
    DEVICE_SUBTYPE_YUBA_JDBQVL2: (),
}
