"""Category 0810 air purifiers & category 0830 air cleaners / 6-constant stations.

Sources:
- Official 0810/PXP60C & 0810/VXR110C web control pages on app.psmartcloud.com
  (js/common/api_utility.js, js/index.js, js/detailSetting.js, js/common/common.js)
- Community analysis from Aha-chen/panasonic_smart_cn (0810) and
  rudyll/panasonic_smart_china_r issue #3 (0830 NeedsAP).
"""
from __future__ import annotations

from .base import (
    API_BASE,
    CATEGORY_AIR_CLEANER,
    CATEGORY_PURIFIER,
    VERIFICATION_EXPERIMENTAL,
    VERIFICATION_PROTOCOL,
    DeclarativeSensorSpec,
    DeclarativeSwitchSpec,
)

DEVICE_SUBTYPE_PURIFIER_PXP60C = "PXP60C"
DEVICE_SUBTYPE_PURIFIER_VXR110C = "VXR110C"
DEVICE_SUBTYPE_AIR_CLEANER_0830 = "AIR_CLEANER_0830"

# PXP60C (F-PXP60C / F-63C8PX) — official 0810/PXP60C/js/common/api_utility.js:
# runningStatus: 0=OFF, 1=ON; airVolume: 0=Auto, 1=Lo, 2=Mid, 3=Hi;
# nanoe: 0=ON, 1=OFF (inverted!); led: 1=明, 3=关; sensorSensitivity: 0=低/1=中/2=高
PXP60C_SET_DEFAULT_PARAMS = {
    "runningStatus": 255,
    "airVolume": 255,
    "nanoe": 255,
    "led": 255,
    "sensorSensitivity": 255,
}

PXP60C_STATUS_FIELD_MAP = {
    "runningStatus": "runSta",
    "airVolume": "airVo",
}

PXP60C_SET_FIELD_NAME_MAP = {
    "runSta": "runningStatus",
    "airVo": "airVolume",
}

PXP60C_EXTRA_SELECTS = (
    {
        "field": "airVo",
        "options": {0: "自动", 1: "低", 2: "中", 3: "高"},
        "suffix": "purifier_speed",
        "name_suffix": "风量档位",
        "icon": "mdi:fan",
    },
    {
        "field": "sensorSensitivity",
        "options": {0: "低", 1: "中", 2: "高"},
        "suffix": "dust_sensitivity",
        "name_suffix": "灰尘传感器灵敏度",
        "icon": "mdi:blur",
    },
)

PXP60C_SWITCHES = (
    DeclarativeSwitchSpec(
        key="nanoe",
        name_suffix="纳诺怡",
        unique_suffix="nanoe",
        icon="mdi:atom",
        on_value=0,
        off_value=1,
    ),
    DeclarativeSwitchSpec(
        key="led",
        name_suffix="面板指示灯",
        unique_suffix="led",
        icon="mdi:led-on",
        on_value=1,
        off_value=3,
    ),
)

PXP60C_SENSORS = (
    DeclarativeSensorSpec(
        key="filterTimeLeft",
        name_suffix="滤网剩余",
        unique_suffix="filter_life",
        unit="%",
        icon="mdi:air-filter",
        state_class="measurement",
        invalid_values=frozenset({255, 65535}),
    ),
    DeclarativeSensorSpec(
        key="PM25Cur",
        name_suffix="PM2.5等级",
        unique_suffix="pm25_level",
        icon="mdi:blur",
        invalid_values=frozenset({255, 65535}),
    ),
    DeclarativeSensorSpec(
        key="houseDustCur",
        name_suffix="室内灰尘等级",
        unique_suffix="house_dust_level",
        icon="mdi:weather-dust",
        invalid_values=frozenset({255, 65535}),
    ),
)

# VXR110C (F-VXR110C / F-113C8VX) — official 0810/VXR110C JS:
# runningMode: 0=手动, 1=舒缓模式, 11=儿童模式, 12=风量自动
# airVolume: 1=轻柔, 2=中速, 3=高速, 4=急速 (writes runningMode=0 on manual speed)
# humidification: 0=关, 1=开; childLock: 0=关, 1=开; nanoe: 0=开, 1=关 (inverted!)
# led: 1=明, 2=暗, 3=关
VXR110C_SET_DEFAULT_PARAMS = {
    "runningStatus": 255,
    "runningMode": 255,
    "airVolume": 255,
    "childLock": 255,
    "nanoe": 255,
    "led": 255,
    "dustSensorSensitivity": 255,
    "gasSensorSensitivity": 255,
    "humidification": 255,
}

VXR110C_STATUS_FIELD_MAP = {
    "runningStatus": "runSta",
    "runningMode": "runM",
    "airVolume": "airVo",
}

VXR110C_SET_FIELD_NAME_MAP = {
    "runSta": "runningStatus",
    "runM": "runningMode",
    "airVo": "airVolume",
}

VXR110C_RUN_MODE_TO_OPTION = {
    0: "手动",
    1: "舒缓模式",
    11: "儿童模式",
    12: "风量自动",
}

VXR110C_OPTION_TO_RUN_MODE = {
    option: mode for mode, option in VXR110C_RUN_MODE_TO_OPTION.items()
}

VXR110C_EXTRA_SELECTS = (
    {
        "field": "led",
        "options": {1: "明", 2: "暗", 3: "关"},
        "suffix": "led_mode",
        "name_suffix": "指示灯亮度",
        "icon": "mdi:brightness-6",
    },
    {
        "field": "dustSensorSensitivity",
        "options": {0: "低", 1: "中", 2: "高"},
        "suffix": "dust_sensitivity",
        "name_suffix": "灰尘传感器灵敏度",
        "icon": "mdi:blur",
    },
    {
        "field": "gasSensorSensitivity",
        "options": {0: "低", 1: "中", 2: "高"},
        "suffix": "gas_sensitivity",
        "name_suffix": "异味传感器灵敏度",
        "icon": "mdi:scent",
    },
)

VXR110C_SWITCHES = (
    DeclarativeSwitchSpec(
        key="humidification",
        name_suffix="加湿",
        unique_suffix="humidification",
        icon="mdi:air-humidifier",
        on_value=1,
        off_value=0,
    ),
    DeclarativeSwitchSpec(
        key="childLock",
        name_suffix="儿童锁",
        unique_suffix="child_lock",
        icon="mdi:lock",
        on_value=1,
        off_value=0,
    ),
    DeclarativeSwitchSpec(
        key="nanoe",
        name_suffix="纳诺怡",
        unique_suffix="nanoe",
        icon="mdi:atom",
        on_value=0,
        off_value=1,
    ),
)

VXR110C_SENSORS = (
    DeclarativeSensorSpec(
        key="pm25Quti",
        name_suffix="室内 PM2.5",
        unique_suffix="indoor_pm25",
        device_class="pm25",
        unit="µg/m³",
        state_class="measurement",
        invalid_values=frozenset({65535}),
    ),
    DeclarativeSensorSpec(
        key="humiCur",
        name_suffix="室内湿度",
        unique_suffix="indoor_humidity",
        device_class="humidity",
        unit="%",
        state_class="measurement",
        invalid_values=frozenset({255}),
    ),
    DeclarativeSensorSpec(
        key="filterTimeLeft",
        name_suffix="滤网剩余",
        unique_suffix="filter_life",
        unit="%",
        icon="mdi:air-filter",
        state_class="measurement",
        invalid_values=frozenset({255, 65535}),
    ),
)

# 0830 NeedsAP (rudyll #3 APK analysis, experimental until live-device verified)
AIR_CLEANER_0830_SET_DEFAULT_PARAMS = {
    "runSta": 255,
    "airVo": 255,
    "nanoe": 255,
    "led": 255,
    "dust": 255,
    "gas": 255,
    "sensiTVOC": 255,
    "childLock": 255,
    "lcdSwitch": 255,
    "fliterRemind": 255,
}

AIR_CLEANER_0830_SAFE_CONTROL_KEYS = [
    "deviceId",
    "token",
    "usrId",
    *AIR_CLEANER_0830_SET_DEFAULT_PARAMS.keys(),
]

AIR_CLEANER_0830_SWITCHES = (
    DeclarativeSwitchSpec(
        key="nanoe",
        name_suffix="纳诺怡",
        unique_suffix="nanoe",
        icon="mdi:atom",
        on_value=1,
        off_value=0,
    ),
    DeclarativeSwitchSpec(
        key="childLock",
        name_suffix="儿童锁",
        unique_suffix="child_lock",
        icon="mdi:lock",
        on_value=1,
        off_value=0,
    ),
    DeclarativeSwitchSpec(
        key="lcdSwitch",
        name_suffix="屏幕显示",
        unique_suffix="lcd_switch",
        icon="mdi:monitor",
        on_value=1,
        off_value=0,
    ),
)

AIR_CLEANER_0830_SENSORS = (
    DeclarativeSensorSpec(
        key="raPMC",
        name_suffix="室内 PM2.5",
        unique_suffix="indoor_pm25",
        device_class="pm25",
        unit="µg/m³",
        state_class="measurement",
        invalid_values=frozenset({65535}),
    ),
    DeclarativeSensorSpec(
        key="raHumC",
        name_suffix="室内湿度",
        unique_suffix="indoor_humidity",
        device_class="humidity",
        unit="%",
        state_class="measurement",
        invalid_values=frozenset({255}),
    ),
    DeclarativeSensorSpec(
        key="raTeC",
        name_suffix="室内温度",
        unique_suffix="indoor_temperature",
        device_class="temperature",
        unit="°C",
        state_class="measurement",
        invalid_values=frozenset({127, 255}),
    ),
    DeclarativeSensorSpec(
        key="raTVC",
        name_suffix="室内 TVOC",
        unique_suffix="indoor_tvoc",
        icon="mdi:air-filter",
        invalid_values=frozenset({255, 65535}),
    ),
)

PURIFIER_PROTOCOLS = {
    DEVICE_SUBTYPE_PURIFIER_VXR110C: {
        "label": "Purifier-VXR110C",
        "categories": frozenset({CATEGORY_PURIFIER}),
        "verification": VERIFICATION_PROTOCOL,
        "get_url": f"{API_BASE}ADevGetStatusInfoVXR110C",
        "set_url": f"{API_BASE}ADevSetStatusInfoVXR110C",
        "default_params": {
            "runSta": 0,
            "runM": 255,
            "airVo": 255,
            "childLock": 255,
            "nanoe": 255,
            "led": 255,
            "dustSensorSensitivity": 255,
            "gasSensorSensitivity": 255,
            "humidification": 255,
        },
        "control_params": VXR110C_SET_DEFAULT_PARAMS,
        "merge_current_status_for_control": False,
        "single_field_commands": True,
        "safe_control_keys": list(VXR110C_SET_DEFAULT_PARAMS.keys()),
        "control_bean_keys": tuple(VXR110C_SET_DEFAULT_PARAMS.keys()),
        "preset_to_air_volume": {"low": 1, "medium": 2, "high": 3, "turbo": 4},
        "air_volume_to_preset": {1: "low", 2: "medium", 3: "high", 4: "turbo"},
        "air_volume_steps": [1, 2, 3, 4],
        "speed_linked_changes": {"runM": 0},
        "run_mode_to_option": VXR110C_RUN_MODE_TO_OPTION,
        "option_to_run_mode": VXR110C_OPTION_TO_RUN_MODE,
        "signature_keys": frozenset(
            {"humidification", "dustSensorSensitivity", "gasSensorSensitivity", "pm25Quti"}
        ),
        "dev_sub_type_prefixes": ("VXR110C", "F-VXR110C", "113C8VX", "F-113C8VX"),
        "pin_by_dev_sub_type": True,
        "extra_selects": VXR110C_EXTRA_SELECTS,
        "declarative_switches": VXR110C_SWITCHES,
        "declarative_sensors": VXR110C_SENSORS,
        "status_request_id": 100,
        "set_request_id": 200,
        "uses_status_all": False,
        "status_all_field_map": VXR110C_STATUS_FIELD_MAP,
        "status_identity_top_level": True,
        "set_field_name_map": VXR110C_SET_FIELD_NAME_MAP,
        "set_identity_top_level": True,
        "use_xtoken_header": True,
        "supports_fan_entity": True,
        "supports_holiday_switch": False,
    },
    DEVICE_SUBTYPE_PURIFIER_PXP60C: {
        "label": "Purifier-PXP60C",
        "categories": frozenset({CATEGORY_PURIFIER}),
        "verification": VERIFICATION_PROTOCOL,
        "get_url": f"{API_BASE}ADevGetStatusInfoPXP60C",
        "set_url": f"{API_BASE}ADevSetStatusInfoPXP60C",
        "default_params": {
            "runSta": 0,
            "airVo": 255,
            "nanoe": 255,
            "led": 255,
            "sensorSensitivity": 255,
        },
        "control_params": PXP60C_SET_DEFAULT_PARAMS,
        "merge_current_status_for_control": False,
        "single_field_commands": True,
        "safe_control_keys": list(PXP60C_SET_DEFAULT_PARAMS.keys()),
        "control_bean_keys": tuple(PXP60C_SET_DEFAULT_PARAMS.keys()),
        "preset_to_air_volume": {"low": 1, "medium": 2, "high": 3},
        "air_volume_to_preset": {1: "low", 2: "medium", 3: "high"},
        "air_volume_steps": [1, 2, 3],
        "run_mode_to_option": {},
        "option_to_run_mode": {},
        "signature_keys": frozenset({"sensorSensitivity", "houseDustCur", "filterTimeLeft"}),
        "dev_sub_type_prefixes": ("PXP60C", "F-PXP60C", "63C8PX", "F-63C8PX"),
        "pin_by_dev_sub_type": True,
        "extra_selects": PXP60C_EXTRA_SELECTS,
        "declarative_switches": PXP60C_SWITCHES,
        "declarative_sensors": PXP60C_SENSORS,
        "status_request_id": 100,
        "set_request_id": 200,
        "uses_status_all": False,
        "status_all_field_map": PXP60C_STATUS_FIELD_MAP,
        "status_identity_top_level": True,
        "set_field_name_map": PXP60C_SET_FIELD_NAME_MAP,
        "set_identity_top_level": True,
        "use_xtoken_header": True,
        "supports_fan_entity": True,
        "supports_holiday_switch": False,
    },
    DEVICE_SUBTYPE_AIR_CLEANER_0830: {
        "label": "AirCleaner-0830",
        "categories": frozenset({CATEGORY_AIR_CLEANER}),
        "verification": VERIFICATION_EXPERIMENTAL,
        "get_url": f"{API_BASE}ADevGetStatusNeedsAP",
        "set_url": f"{API_BASE}ADevSetStatusNeedsAP",
        "default_params": {**AIR_CLEANER_0830_SET_DEFAULT_PARAMS, "runSta": 0},
        "control_params": AIR_CLEANER_0830_SET_DEFAULT_PARAMS,
        "merge_current_status_for_control": False,
        "single_field_commands": True,
        "safe_control_keys": AIR_CLEANER_0830_SAFE_CONTROL_KEYS,
        "preset_to_air_volume": {},
        "air_volume_to_preset": {},
        "air_volume_steps": [],
        "run_mode_to_option": {},
        "option_to_run_mode": {},
        "signature_keys": frozenset({"sensiTVOC", "lcdSwitch", "fliterRemind"}),
        "dev_sub_type_prefixes": ("AIRCLE",),
        "extra_selects": (),
        "declarative_switches": AIR_CLEANER_0830_SWITCHES,
        "declarative_sensors": AIR_CLEANER_0830_SENSORS,
        "status_request_id": 2,
        "set_request_id": 0,
        "uses_status_all": False,
        "status_identity_top_level": False,
        "set_identity_top_level": False,
        "use_xtoken_header": False,
        "supports_fan_entity": True,
        "supports_holiday_switch": False,
    },
}

PURIFIER_SENSOR_KEYS_BY_SUBTYPE = {
    DEVICE_SUBTYPE_PURIFIER_PXP60C: (),
    DEVICE_SUBTYPE_PURIFIER_VXR110C: (),
    DEVICE_SUBTYPE_AIR_CLEANER_0830: (),
}
