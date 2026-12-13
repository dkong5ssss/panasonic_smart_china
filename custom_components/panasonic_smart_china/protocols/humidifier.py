"""Category 0840 humidifier protocol (e.g. FE-Z16C / Aircle-17-05).

Source:
- Community real-device verified implementation in
  hlhk2017/panasonic_smart_china (mcdona1d/panasonic_smart_china PR #21).
- Endpoints: ADevGetStatusHumi / ADevSetStatusHumi with identity nested in
  ``params`` and sparse single-field SET payloads (never include ``tH1``).
"""
from __future__ import annotations

from .base import (
    API_BASE,
    CATEGORY_HUMIDIFIER,
    VERIFICATION_LIVE,
    DeclarativeSensorSpec,
    DeclarativeSwitchSpec,
    HumidifierSpec,
)

DEVICE_SUBTYPE_HUMIDIFIER_0840 = "HUMIDIFIER_0840"

HUMIDIFIER_0840_MODES = {
    1: "轻柔模式",
    2: "智能恒湿",
}

HUMIDIFIER_0840_GEAR_OPTIONS = {
    1: "弱",
    2: "中",
    3: "强",
    4: "急速",
}

HUMIDIFIER_0840_WATER_TEXT = {
    0: "缺水",
    1: "水位低",
    2: "水位正常",
    3: "水位高",
}

HUMIDIFIER_0840_ONLINE_TEXT = {
    0: "在线",
    1: "离线",
}

HUMIDIFIER_0840_SPEC = HumidifierSpec(
    power_field="runSta",
    power_on_value=1,
    power_off_value=0,
    mode_field="runningMode",
    mode_to_wire={name: code for code, name in HUMIDIFIER_0840_MODES.items()},
    wire_to_mode=HUMIDIFIER_0840_MODES,
    manual_mode_value=3,
    target_humidity_field="humidSet",
    humidity_scale=5,
    humidity_offset=30,
    min_humidity=40,
    max_humidity=80,
    step=5,
    current_humidity_key="raHumC",
)

HUMIDIFIER_0840_SAFE_CONTROL_KEYS = [
    "deviceId",
    "token",
    "usrId",
    "runSta",
    "runningMode",
    "windVoSet",
    "humidSet",
    "childLock",
    "uvSterilization",
    "led",
]

HUMIDIFIER_0840_EXTRA_SELECTS = (
    {
        "field": "windVoSet",
        "options": HUMIDIFIER_0840_GEAR_OPTIONS,
        "write_extra": {"runningMode": 3},
        "suffix": "gear",
        "name_suffix": "档位",
        "icon": "mdi:fan",
    },
)

HUMIDIFIER_0840_SWITCHES = (
    DeclarativeSwitchSpec(
        key="childLock",
        name_suffix="儿童锁",
        unique_suffix="child_lock",
        icon="mdi:lock",
    ),
    DeclarativeSwitchSpec(
        key="uvSterilization",
        name_suffix="除菌",
        unique_suffix="uv_sterilization",
        icon="mdi:shield-sun",
    ),
    DeclarativeSwitchSpec(
        key="led",
        name_suffix="灯光",
        unique_suffix="led",
        icon="mdi:lightbulb",
    ),
)

HUMIDIFIER_0840_SENSORS = (
    DeclarativeSensorSpec(
        key="raHumC",
        name_suffix="室内湿度",
        unique_suffix="indoor_humidity",
        device_class="humidity",
        unit="%",
        state_class="measurement",
        invalid_values=frozenset({255, 65535}),
    ),
    DeclarativeSensorSpec(
        key="waterCheck",
        name_suffix="当前水位",
        unique_suffix="water_level",
        icon="mdi:water",
        value_map=HUMIDIFIER_0840_WATER_TEXT,
        invalid_values=frozenset({255}),
    ),
    DeclarativeSensorSpec(
        key="filPer",
        name_suffix="滤网剩余",
        unique_suffix="filter_life",
        unit="%",
        icon="mdi:air-filter",
        state_class="measurement",
        invalid_values=frozenset({255, 65535}),
    ),
    DeclarativeSensorSpec(
        key="offline",
        name_suffix="在线状态",
        unique_suffix="online_status",
        icon="mdi:wifi",
        value_map=HUMIDIFIER_0840_ONLINE_TEXT,
        invalid_values=frozenset({255}),
    ),
)

HUMIDIFIER_PROTOCOLS = {
    DEVICE_SUBTYPE_HUMIDIFIER_0840: {
        "label": "Humidifier-0840",
        "categories": frozenset({CATEGORY_HUMIDIFIER}),
        "verification": VERIFICATION_LIVE,
        "get_url": f"{API_BASE}ADevGetStatusHumi",
        "set_url": f"{API_BASE}ADevSetStatusHumi",
        "default_params": {
            "runSta": 0,
            "runningMode": 2,
            "windVoSet": 1,
            "humidSet": 6,
            "childLock": 0,
            "uvSterilization": 0,
            "led": 1,
        },
        "control_params": {},
        "merge_current_status_for_control": False,
        "single_field_commands": True,
        "sparse_control_payload": True,
        "safe_control_keys": HUMIDIFIER_0840_SAFE_CONTROL_KEYS,
        "preset_to_air_volume": {},
        "air_volume_to_preset": {},
        "air_volume_steps": [],
        "run_mode_to_option": {},
        "option_to_run_mode": {},
        "signature_keys": frozenset({"humidSet", "windVoSet", "waterCheck", "uvSterilization"}),
        "dev_sub_type_prefixes": ("FE-Z16C", "AIRCLE"),
        "extra_selects": HUMIDIFIER_0840_EXTRA_SELECTS,
        "declarative_switches": HUMIDIFIER_0840_SWITCHES,
        "declarative_sensors": HUMIDIFIER_0840_SENSORS,
        "humidifier_spec": HUMIDIFIER_0840_SPEC,
        "status_request_id": 1065,
        "set_request_id": 2001,
        "uses_status_all": False,
        "status_identity_top_level": False,
        "set_identity_top_level": False,
        "use_xtoken_header": False,
        "allow_non_json_set_response": True,
        "supports_fan_entity": False,
        "supports_holiday_switch": False,
    },
}

HUMIDIFIER_SENSOR_KEYS_BY_SUBTYPE = {
    DEVICE_SUBTYPE_HUMIDIFIER_0840: (),
}
