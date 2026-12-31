"""Category 0900 air conditioner protocols (ducted AC & AirconCommon split AC).

Sources:
- Ducted AC (CZ-RD501DW2 etc.): mcdona1d/panasonic_smart_china,
  rudyll/panasonic_smart_china_r, zz23/panasonic_smart_china_ac.
- Split AC (2024 AirconCommon): official 0900/AirconCommon web control page on
  app.psmartcloud.com + hamo/panasonic_smart_china (mcdona1d PR #14).
"""
from __future__ import annotations

import json
from copy import deepcopy

from .base import (
    API_BASE,
    CATEGORY_AC,
    VERIFICATION_LIVE,
    ClimateSpec,
    DeclarativeBinarySensorSpec,
    DeclarativeSensorSpec,
    DeclarativeSwitchSpec,
)

DEVICE_SUBTYPE_AC_DUCTED_0900 = "AC_DUCTED_0900"
DEVICE_SUBTYPE_AC_SPLIT_0900 = "AC_SPLIT_0900"


def whole_degree_intake(dev_sub_type_id: str | None) -> bool:
    """Two VRF units in #57: intake 18/19°C, but targets 56/52 mean 28/26°C."""
    return str(dev_sub_type_id).strip().upper() == "AIRCONVRF-2022-01"


def is_stuck_return_air(dev_sub_type_id: str | None, raw: int) -> bool:
    """Exclude the persistent 125 observed on two ARC units (#57), not all ACs."""
    return raw == 125 and str(dev_sub_type_id).strip().upper() == "AIRCONARC-01-01"


# Official page initializes timerSwitch to 0 and never mutates it; it uses
# runStatus (48/49), not timerSwitch, for ON/OFF. Other values are opaque.
TIMER_COPY_FIELDS = ("runMode", "setTemperature", "windSet", "orientationWindSet",
                     "portraitWindSet", "nanoe", "nanoeX", "o2Set", "scene",
                     "ervWind", "ervMode", "highCool", "elecHeat", "sceneDehumidify")


def validate_week_list(weeks):
    """Refuse malformed or ambiguous schedules without dropping any fields."""
    if not isinstance(weeks, list):
        raise ValueError("weekList is not a list")
    seen = set()
    for day in weeks:
        if not isinstance(day, dict):
            raise ValueError("Invalid weekday")
        week = day.get("week")
        if type(week) is not int or week not in range(1, 8) or week in seen:
            raise ValueError("Invalid or duplicated weekday")
        seen.add(week)
        timers = day.get("timerList")
        if not isinstance(timers, list):
            raise ValueError("Invalid timerList")
        minutes = set()
        for timer in timers:
            if not isinstance(timer, dict):
                raise ValueError("Invalid timer")
            minute = timer.get("startTime")
            if type(minute) is not int or not 0 <= minute < 1440 or minute in minutes:
                raise ValueError("Invalid or duplicated timer time")
            minutes.add(minute)
            if type(timer.get("runStatus")) is not int or timer["runStatus"] not in (48, 49):
                raise ValueError("Unknown timer runStatus")
    return weeks


def canonical_week_list(weeks):
    """Ignore ordering only; preserve and compare all fields and values."""
    result = deepcopy(validate_week_list(weeks))
    for day in result:
        day["timerList"].sort(key=lambda timer: timer["startTime"])
    result.sort(key=lambda day: day["week"])
    return json.dumps(result, sort_keys=True, ensure_ascii=False, separators=(",", ":"))

# Ducted AC (CZ-RD501DW2) safe keys for Read-Modify-Write on ACDevSetStatusInfoAW.
AC_DUCTED_SAFE_CONTROL_KEYS = [
    "runMode",
    "forceRunning",
    "runStatus",
    "remoteForbidMode",
    "remoteMode",
    "setTemperature",
    "setHumidity",
    "windSet",
    "exchangeWindSet",
    "portraitWindSet",
    "orientationWindSet",
    "nanoeG",
    "nanoe",
    "ecoMode",
    "muteMode",
    "filterReset",
    "powerful",
    "powerfulMode",
    "thermoMode",
    "buzzer",
    "autoRunMode",
    "unusualPresent",
    "runForbidden",
    "inhaleTemperature",
    "outsideTemperature",
    "insideHumidity",
    "alarmCode",
    "nanoeModule",
    "TDWindModule",
]

AC_DUCTED_HVAC_TO_WIRE = {
    "auto": 0,
    "dry": 2,
    "cool": 3,
    "heat": 4,
    # Official 0900/AirconET constants.js: RUN_MODE.FAN == 0x06,
    # RUN_MODE_STR[6] == "nanoe" — the standalone nanoe (fan-only) mode that
    # the official app shows as a separate menu entry.
    "fan_only": 6,
}

AC_DUCTED_FAN_TO_WIRE = {
    "auto": 10,
    "Min": 3,
    "low": 4,
    "medium": 5,
    "high": 6,
    "Max": 7,
    "Quiet": 10,
}

AC_DUCTED_CLIMATE_SPEC = ClimateSpec(
    power_field="runStatus",
    power_on_value=1,
    power_off_value=0,
    mode_field="runMode",
    hvac_to_wire=AC_DUCTED_HVAC_TO_WIRE,
    wire_to_hvac={wire: mode for mode, wire in AC_DUCTED_HVAC_TO_WIRE.items()},
    temp_field="setTemperature",
    temp_scale=2.0,
    min_temp=16.0,
    max_temp=30.0,
    temp_step=1.0,
    current_temp_keys=("inhaleTemperature", "insideTemperature", "preTemperature"),
    fan_field="windSet",
    fan_to_wire=AC_DUCTED_FAN_TO_WIRE,
    wire_to_fan={10: "auto", 3: "Min", 4: "low", 5: "medium", 6: "high", 7: "Max"},
    default_hvac_mode="cool",
    fan_payload_overrides={"Quiet": {"windSet": 10, "muteMode": 1}},
    mute_field="muteMode",
    mute_on_value=1,
    mute_fan_mode="Quiet",
)

AC_DUCTED_SENSORS = (
    DeclarativeSensorSpec(
        key="inhaleTemperature",
        name_suffix="回风温度",
        unique_suffix="intake_temperature",
        device_class="temperature",
        unit="°C",
        state_class="measurement",
        scale=0.5,
        invalid_values=frozenset({255, 65535}),
    ),
    DeclarativeSensorSpec(
        key="outsideTemperature",
        name_suffix="室外温度",
        unique_suffix="outside_temperature",
        device_class="temperature",
        unit="°C",
        state_class="measurement",
        scale=0.5,
        invalid_values=frozenset({255, 65535}),
    ),
    DeclarativeSensorSpec(
        key="insideHumidity",
        name_suffix="室内湿度",
        unique_suffix="inside_humidity",
        device_class="humidity",
        unit="%",
        state_class="measurement",
        invalid_values=frozenset({255, 65535}),
    ),
    DeclarativeSensorSpec(
        key="alarmCode",
        name_suffix="故障码",
        unique_suffix="alarm_code",
        icon="mdi:alert-circle-outline",
        invalid_values=frozenset(),
    ),
)

# Official 0900/AirconET constants.js + common_contents.js rule:
# DEV_TYPE_02 (devType=1: 4749-4755, 6788-6792) and DEV_TYPE_04 (devType=3: 6795)
# always expose nanoe even when nanoeModule == 0 (no optional W-nanoeX toggle).
AC_DUCTED_BUILTIN_NANOE_SUFFIXES = frozenset(
    {
        "4749",
        "4750",
        "4751",
        "4752",
        "4753",
        "4754",
        "4755",
        "6788",
        "6789",
        "6790",
        "6791",
        "6792",
        "6795",
    }
)

AC_DUCTED_SWITCHES = (
    DeclarativeSwitchSpec(
        key="nanoe",
        name_suffix="纳诺怡",
        unique_suffix="nanoe",
        icon="mdi:atom",
        capability_key="nanoeModule",
        capability_exempt_suffixes=AC_DUCTED_BUILTIN_NANOE_SUFFIXES,
    ),
    DeclarativeSwitchSpec(
        key="ecoMode",
        name_suffix="节能模式",
        unique_suffix="eco_mode",
        icon="mdi:leaf",
    ),
)

# 2024 AirconCommon split AC — verified from official 0900/AirconCommon + hamo:
# GET ACDevGetStatusInfoAW, SET ACDevSetStatusNewProtocol
# runStatus is inverted ASCII code: 48 ('0') = ON, 49 ('1') = OFF.
# runMode: 65=auto, 66=cool, 67=heat, 68=dry, 69=fan_only
# windSet: 65=auto, 49=20%, 50=40%, 52=60%, 54=80%, 55=100%
AC_SPLIT_SAFE_CONTROL_KEYS = [
    "buzzer",
    "runStatus",
    "setTemperature",
    "runMode",
    "windSet",
    "portraitWindSet",
    "orientationWindSet",
    "cleanSet",
    "ervWind",
    "ervMode",
    "scene",
    "cool",
    "highCool",
    "elecHeat",
    "lamp",
    "uvc",
    "voiceSet",
    "spaceClean",
]

def moist_cool_command(status: dict, enabled: bool) -> dict:
    """AirconCommon MorePage clickAbility(2); preserve a valid wire setpoint."""
    if (str(status.get("coolEx")) != "1" or str(status.get("runStatus")) not in ("48", "49")):
        raise ValueError("Moist cooling requires a supported AC and fresh power state")
    if not enabled:
        # Unlike the app, never power on a standby unit to clear an option.
        return {"buzzer": 65, "runStatus": int(status["runStatus"]), "cool": 0}
    if wh_temp_type(status) is None:
        raise ValueError("Moist cooling requires a valid setpoint")
    return {
        "buzzer": 65, "runStatus": 48, "runMode": 66, "cool": 1,
        "setTemperature": int(status["setTemperature"]), "highCool": 0,
        "sleep": 0, "nanoeX": 0, "elecHeat": 0, "aidSleep": 0,
    }


# MorePage clickAbility(7/8) + app.648b9fc8.js constants. This action uses
# ILLUMINATION.ON == 1 even though the legacy lamp switch uses the inverse.
def split_ac_sleep_command(status: dict, enabled: bool) -> dict | None:
    """Build the official AirconCommon sleep command, or refuse unsafe state."""
    try:
        if (int(status.get("runStatus")) != 48
                or int(status.get("sleepEx")) != 1
                or int(status.get("sleep")) not in (0, 1)):
            return None
    except (TypeError, ValueError):
        return None
    if not enabled:
        return {"buzzer": 65, "runStatus": 48, "sleep": 0}
    return {
        "buzzer": 65, "runStatus": 48, "highCool": 0, "sleep": 1,
        "cool": 0, "lamp": 1, "windSet": 49, "rd": 0, "aidSleep": 0,
    }


# AirconCommon MorePage: one boost bit, disambiguated by the active HVAC mode.
SPLIT_BOOST_MODES = {
    "powerful_cool": (66, "highCoolEx"),
    "powerful_heat": (67, "highWarmEx"),
}


def split_ac_boost_state(status: dict, target: str) -> bool | None:
    """Unknown status must never authorize a power-on or mode change."""
    if target not in SPLIT_BOOST_MODES:
        return None
    mode, capability = SPLIT_BOOST_MODES[target]
    if str(status.get(capability)) != "1":
        return None
    power = str(status.get("runStatus"))
    if power == "49":
        return False
    current = str(status.get("runMode"))
    boost = str(status.get("highCool"))
    if (power != "48" or current not in {str(v) for v in AC_SPLIT_HVAC_TO_WIRE.values()}
            or boost not in ("0", "1")):
        return None
    return current == str(mode) and boost == "1"


def split_ac_boost_command(status: dict, target: str, enabled: bool) -> dict | None:
    """Return the next sparse step, {} for no-op, None for unsafe inputs."""
    active = split_ac_boost_state(status, target)
    if active is None:
        return None
    if active == enabled:
        return {}
    command = {"buzzer": 65, "runStatus": 48}
    if str(status["runStatus"]) == "49":
        return command  # Wait for a confirmed ON before sending the requested mode.
    if enabled:
        command["runMode"] = SPLIT_BOOST_MODES[target][0]
    command["highCool"] = int(enabled)
    return command


AC_SPLIT_HVAC_TO_WIRE = {
    "auto": 65,
    "cool": 66,
    "heat": 67,
    "dry": 68,
    "fan_only": 69,
}

AC_SPLIT_FAN_TO_WIRE = {
    "auto": 65,
    "20%": 49,
    "40%": 50,
    "60%": 52,
    "80%": 54,
    "100%": 55,
}

# Official 0900/AirconCommon JS (Home/Timer/Graph chunks):
# tempType == 1 encodes setTemperature in 0.5°C units (scale=2, step=0.5);
# tempType == 0 encodes setTemperature in 1°C integer units (scale=1, step=1).
AC_SPLIT_CLIMATE_SPEC = ClimateSpec(
    power_field="runStatus",
    power_on_value=48,
    power_off_value=49,
    mode_field="runMode",
    hvac_to_wire=AC_SPLIT_HVAC_TO_WIRE,
    wire_to_hvac={wire: mode for mode, wire in AC_SPLIT_HVAC_TO_WIRE.items()},
    temp_field="setTemperature",
    temp_scale=2.0,
    min_temp=16.0,
    max_temp=30.0,
    temp_step=0.5,
    current_temp_keys=("inhaleTemperature", "insideTemperature"),
    fan_field="windSet",
    fan_to_wire=AC_SPLIT_FAN_TO_WIRE,
    wire_to_fan={wire: mode for mode, wire in AC_SPLIT_FAN_TO_WIRE.items()},
    default_hvac_mode="cool",
    command_extra={"buzzer": 1},
    temp_scale_field="tempType",
    temp_scale_by_value={0: 1.0, 1: 2.0},
    temp_step_by_value={0: 1.0, 1: 0.5},
)

AC_SPLIT_EXTRA_SELECTS: tuple[dict, ...] = (
    {
        "field": "portraitWindSet",
        "options": {
            65: "方向1",
            68: "方向2",
            67: "方向3",
            69: "方向4",
            66: "方向5",
            70: "自动",
        },
        "suffix": "portrait_swing",
        "name_suffix": "垂直扫风",
        "icon": "mdi:arrow-up-down",
    },
    {
        "field": "orientationWindSet",
        "options": {
            66: "最左",
            108: "偏左",
            67: "正对",
            87: "偏右",
            65: "最右",
            64: "自动",
        },
        "capability_key": "leftType",
        "suffix": "orientation_swing",
        "name_suffix": "水平扫风",
        "icon": "mdi:arrow-left-right",
    },
    {
        "field": "scene",
        "options": {64: "关闭", 65: "怡静风", 66: "超远风", 67: "环抱风"},
        "suffix": "scene",
        "name_suffix": "场景",
        "icon": "mdi:weather-windy",
    },
)

AC_SPLIT_SWITCHES = (
    DeclarativeSwitchSpec("sleep", "睡眠", "sleep", icon="mdi:sleep", capability_key="sleepEx"),
    DeclarativeSwitchSpec("cleanSet", "自清洁", "clean_set", icon="mdi:broom", capability_key="cleanSetEx"),
    DeclarativeSwitchSpec("cool", "柔湿制冷", "moist_cool", icon="mdi:snowflake", capability_key="coolEx"),
    DeclarativeSwitchSpec("highCool", "强智冷", "powerful_cool", icon="mdi:snowflake-alert", capability_key="highCoolEx"),
    DeclarativeSwitchSpec("highCool", "强智暖", "powerful_heat", icon="mdi:fire", capability_key="highWarmEx"),
    DeclarativeSwitchSpec("elecHeat", "辅热", "electric_heat", icon="mdi:heating-coil", capability_key="elecHeatEx"),
    DeclarativeSwitchSpec("lamp", "灯光", "lamp", icon="mdi:lightbulb", on_value=0, off_value=1, capability_key="lampEx"),
    DeclarativeSwitchSpec("uvc", "UVC 除菌", "uvc", icon="mdi:shield-sun", capability_key="uvcEx"),
    DeclarativeSwitchSpec("voiceSet", "语音", "voice", icon="mdi:account-voice", capability_key="voiceSetEx"),
    DeclarativeSwitchSpec("spaceClean", "空间净化", "space_clean", icon="mdi:air-purifier", capability_key="spaceCleanEx"),
)

AC_SPLIT_BINARY_SENSORS = (
    DeclarativeBinarySensorSpec("ervMode", "新风运行", "fresh_air_running", device_class="running", on_values=(66,)),
    DeclarativeBinarySensorSpec("alarmCode", "故障", "alarm", device_class="problem", nonzero=True),
    DeclarativeBinarySensorSpec("filterReset", "滤网需更换", "filter_due", device_class="problem", on_values=(1,)),
)

AC_SPLIT_SENSORS = (
    DeclarativeSensorSpec(
        key="inhaleTemperature",
        name_suffix="回风温度",
        unique_suffix="intake_temperature",
        device_class="temperature",
        unit="°C",
        state_class="measurement",
        scale=0.5,
        # 127 (0x7F) and 128 (0x80) are invalid sentinels; 128/2 would render as 64.0°C.
        invalid_values=frozenset({127, 128, 255, 65535}),
    ),
    DeclarativeSensorSpec(
        key="alarmCode",
        name_suffix="故障码",
        unique_suffix="alarm_code",
        icon="mdi:alert-circle-outline",
        invalid_values=frozenset(),
    ),
)

AC_PROTOCOLS = {
    DEVICE_SUBTYPE_AC_SPLIT_0900: {
        "label": "AC-AirconCommon",
        "categories": frozenset({CATEGORY_AC}),
        "verification": VERIFICATION_LIVE,
        "get_url": f"{API_BASE}ACDevGetStatusInfoAW",
        "set_url": f"{API_BASE}ACDevSetStatusNewProtocol",
        "default_params": {
            "runStatus": 49,
            "runMode": 66,
            "setTemperature": 52,
            "windSet": 65,
        },
        "control_params": {},
        "merge_current_status_for_control": True,
        "single_field_commands": False,
        "safe_control_keys": [*AC_SPLIT_SAFE_CONTROL_KEYS, "sleep"],
        "control_bean_keys": AC_SPLIT_SAFE_CONTROL_KEYS,
        "preset_to_air_volume": {},
        "air_volume_to_preset": {},
        "air_volume_steps": [],
        "run_mode_to_option": {},
        "option_to_run_mode": {},
        "signature_keys": frozenset({"portraitWindSet", "cleanSetEx", "lampEx", "scene"}),
        "dev_sub_type_prefixes": ("AIRCONCOMMON",),
        "pin_by_dev_sub_type": True,
        "extra_selects": AC_SPLIT_EXTRA_SELECTS,
        "declarative_switches": AC_SPLIT_SWITCHES,
        "declarative_binary_sensors": AC_SPLIT_BINARY_SENSORS,
        "declarative_sensors": AC_SPLIT_SENSORS,
        "climate_spec": AC_SPLIT_CLIMATE_SPEC,
        "status_request_id": 100,
        "set_request_id": 200,
        "uses_status_all": False,
        "status_identity_top_level": True,
        "set_identity_top_level": True,
        "use_xtoken_header": False,
        "supports_fan_entity": False,
        "supports_holiday_switch": False,
    },
    DEVICE_SUBTYPE_AC_DUCTED_0900: {
        "label": "AC-Ducted",
        "categories": frozenset({CATEGORY_AC}),
        "verification": VERIFICATION_LIVE,
        "get_url": f"{API_BASE}ACDevGetStatusInfoAW",
        "set_url": f"{API_BASE}ACDevSetStatusInfoAW",
        "default_params": {
            "runStatus": 0,
            "runMode": 3,
            "setTemperature": 52,
            "windSet": 10,
            "muteMode": 0,
        },
        "control_params": {},
        "merge_current_status_for_control": True,
        "single_field_commands": False,
        "safe_control_keys": AC_DUCTED_SAFE_CONTROL_KEYS,
        "preset_to_air_volume": {},
        "air_volume_to_preset": {},
        "air_volume_steps": [],
        "run_mode_to_option": {},
        "option_to_run_mode": {},
        "signature_keys": frozenset({"runStatus", "setTemperature", "windSet", "inhaleTemperature"}),
        "extra_selects": (),
        "declarative_switches": AC_DUCTED_SWITCHES,
        "declarative_sensors": AC_DUCTED_SENSORS,
        "climate_spec": AC_DUCTED_CLIMATE_SPEC,
        "status_request_id": 100,
        "set_request_id": 200,
        "uses_status_all": False,
        "status_identity_top_level": True,
        "set_identity_top_level": True,
        "use_xtoken_header": False,
        "supports_fan_entity": False,
        "supports_holiday_switch": False,
    },
}

AC_SENSOR_KEYS_BY_SUBTYPE = {
    DEVICE_SUBTYPE_AC_DUCTED_0900: (),
    DEVICE_SUBTYPE_AC_SPLIT_0900: (),
}

RESTRICTED_SPLIT_IDS = frozenset({"AIRCONWH-2022-02", "AIRCONCABINET-2022-01"})
WH_CONTROL_FIELDS = ("runStatus", "runMode", "setTemperature", "windSet", "buzzer",
                     "portraitWindSet", "orientationWindSet", "elecHeat")


def wh_temp_type(status: dict) -> int | None:
    """AirconWH uses two non-overlapping wire ranges (official home chunk)."""
    try:
        raw = int(str(status.get("setTemperature")))
    except ValueError:
        return None
    inferred = 0 if 16 <= raw <= 30 else 1 if 32 <= raw <= 60 else None
    if "tempType" in status and str(status["tempType"]) != str(inferred):
        return None
    return inferred


PRESET_KEYS = {"hvac_mode", "fan_mode", "temperature", "vertical", "horizontal", "elec_heat"}


def heat_guard(status: dict, changes: dict) -> dict:
    """Never enable electric heat implicitly, including when a stale bit is echoed."""
    supported = str(status.get("elecHeatEx")) == "1"
    heating = (str(changes.get("runMode", status.get("runMode"))) == "67"
               and str(changes.get("runStatus", status.get("runStatus"))) == "48")
    if "elecHeat" in changes:
        if not supported or (changes["elecHeat"] and not heating):
            raise ValueError("Electric heat requires an operating, supported AC in heat mode")
    elif supported and str(status.get("elecHeat")) == "1" and (
        not heating or str(status.get("runMode")) != "67" or str(status.get("runStatus")) != "48"
    ):
        return {**changes, "elecHeat": 0}
    return changes


def preset_changes(status: dict, options: dict) -> dict:
    """Translate one HA action. Never infer power-on from a partial preset."""
    if not options or options.keys() - PRESET_KEYS:
        raise ValueError("Supply one or more supported settings")
    if str(status.get("runStatus")) not in ("48", "49") or str(status.get("runMode")) not in {
            str(value) for value in AC_SPLIT_HVAC_TO_WIRE.values()}:
        raise ValueError("AC status incomplete")
    changes = {"buzzer": 65}
    mode = options.get("hvac_mode")
    if mode == "off":
        if len(options) != 1:
            raise ValueError("Power off must be sent alone")
        changes["runStatus"] = 49
    elif mode is not None:
        if mode not in AC_SPLIT_HVAC_TO_WIRE:
            raise ValueError("Invalid AC mode")
        changes.update(runStatus=48, runMode=AC_SPLIT_HVAC_TO_WIRE[mode])
    elif str(status["runStatus"]) != "48":
        raise ValueError("Select a mode to power on")
    if "temperature" in options:
        temp = options["temperature"]
        scale = {"0": 1, "1": 2}.get(str(status.get("tempType", 1)))
        if (not scale or type(temp) not in (float, int) or not 16 <= temp <= 30
                or temp * scale != int(temp * scale)):
            raise ValueError("Temperature outside supported range or step")
        changes["setTemperature"] = int(temp * scale)
    if "fan_mode" in options:
        if options["fan_mode"] not in AC_SPLIT_FAN_TO_WIRE:
            raise ValueError("Unsupported fan mode")
        changes["windSet"] = AC_SPLIT_FAN_TO_WIRE[options["fan_mode"]]
    for name, spec in zip(("vertical", "horizontal"), AC_SPLIT_EXTRA_SELECTS[:2]):
        if name not in options:
            continue
        field = spec["field"]
        choice = {label: wire for wire, label in spec["options"].items()}
        if (str(status.get(field)) not in {str(k) for k in spec["options"]}
                or options[name] not in choice
                or (name == "horizontal" and str(status.get("leftType")) != "1")):
            raise ValueError("Unsupported wind direction")
        changes[field] = choice[options[name]]
    if "elec_heat" in options:
        if type(options["elec_heat"]) is not bool:
            raise ValueError("Expected a boolean")
        changes["elecHeat"] = int(options["elec_heat"])
    return heat_guard(status, changes)
