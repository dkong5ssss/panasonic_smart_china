"""Category 0100 refrigerator protocol (W472 / Fridge-42, Fridge-43, Fridge-55, NR-W461BF-TC).

Sources:
- Official 0100/Fridge-42 web control page on app.psmartcloud.com
- Real-device verified community implementations:
  rudyll/panasonic_smart_china_r PR #12 & PR #15,
  nichwang88/panasonic_smart_china, mcdona1d/panasonic_smart_china PR #12.
- IMPORTANT: Real-device testing confirmed ``FDevSetStatusInfo`` executes writes
  while ``FDevSetStatusInfoMqtt`` returns empty success and is ignored.
"""
from __future__ import annotations

from dataclasses import replace

from .base import (
    API_BASE,
    CATEGORY_FRIDGE,
    VERIFICATION_LIVE,
    VERIFICATION_PROTOCOL,
    DeclarativeBinarySensorSpec,
    DeclarativeNumberSpec,
    DeclarativeSensorSpec,
    DeclarativeSwitchSpec,
)

DEVICE_SUBTYPE_FRIDGE_0100 = "FRIDGE_0100"

FRIDGE_SAFE_CONTROL_KEYS = [
    "PCTempSet",
    "PCTempCur",
    "PCTempCurAlarm",
    "SCS1TempSet",
    "SCS1TempCur",
    "SCS1TempCurAlarm",
    "SCS2TempSet",
    "SCS2TempCur",
    "SCS2TempCurAlarm",
    "SCB1TempSet",
    "SCB1TempCur",
    "SCB1TempCurAlarm",
    "SCB2TempSet",
    "SCB2TempCur",
    "SCB2TempCurAlarm",
    "FCTempSet",
    "FCTempCur",
    "FCTempCurAlarm",
    "quickFreeze",
    "quickCooling",
    "vacation",
    "quickicing",
    "icingStop",
    "icingDeice",
    "eraseOdor",
    "ecoNaviSet",
    "speed",
    "RAModeCur",
    "SAModeCur",
    "bodyOperating",
    "iceDetection",
    "waterLack",
    "silver",
    "preservation",
    "nanoe",
    "freshFrozen",
    "smartHumi",
    "autoIcing",
    "WCModeCur",
    "SCB1ModeCur",
    "SCB2ModeCur",
    "SCB1ExtraMode",
    "SCB2ExtraMode",
    "PCGate1",
    "PCGate2",
    "SCGate",
    "SCB1Gate",
    "SCB2Gate",
    "FCGate1",
    "FCGate2",
    "ICGate",
    "gateAlarm",
    "ecoMode",
    "bodyOffline",
    "waterFresh",
    "PCMicroFreeze",
    "SCS1DryStore",
    "PCMilkStore",
]

FRIDGE_SCB1_EXTRA_MODES = {
    0: "直接设温",
    1: "-3°c微冻",
    2: "养生五谷",
    3: "高级干货",
}

FRIDGE_EXTRA_SELECTS = (
    {
        "field": "SCB1ExtraMode",
        "options": FRIDGE_SCB1_EXTRA_MODES,
        "require_present": True,
        "suffix": "scb1_extra_mode",
        "name_suffix": "变温室档位",
        "icon": "mdi:fridge-variant",
    },
)

FRIDGE_NUMBERS = (
    DeclarativeNumberSpec(
        key="PCTempSet",
        name_suffix="冷藏室设定温度",
        unique_suffix="pc_temp_set",
        min_value=2,
        max_value=7,
        step=1,
        unit="°C",
        icon="mdi:thermometer",
        device_class="temperature",
    ),
    DeclarativeNumberSpec(
        key="FCTempSet",
        name_suffix="冷冻室设定温度",
        unique_suffix="fc_temp_set",
        min_value=-25,
        max_value=-14,
        step=1,
        unit="°C",
        icon="mdi:snowflake-thermometer",
        device_class="temperature",
    ),
    DeclarativeNumberSpec(
        key="SCB1TempSet",
        name_suffix="变温室设定温度",
        unique_suffix="scb1_temp_set",
        min_value=-25,
        max_value=5,
        step=1,
        unit="°C",
        icon="mdi:thermometer",
        device_class="temperature",
        extra_mode_key="SCB1ExtraMode",
        extra_mode_writable_value=0,
        floor_key="FCTempSet",
    ),
    DeclarativeNumberSpec(
        key="SCS1TempSet",
        name_suffix="变温室1设定温度",
        unique_suffix="scs1_temp_set",
        min_value=-25,
        max_value=5,
        step=1,
        unit="°C",
        icon="mdi:thermometer",
        device_class="temperature",
        floor_key="FCTempSet",
    ),
)

FRIDGE_SWITCHES = (
    DeclarativeSwitchSpec("nanoe", "纳诺怡", "nanoe", icon="mdi:atom"),
    DeclarativeSwitchSpec("quickCooling", "快速冷却", "quick_cooling", icon="mdi:snowflake"),
    DeclarativeSwitchSpec("quickFreeze", "极冻锁鲜", "quick_freeze", icon="mdi:snowflake-alert"),
    DeclarativeSwitchSpec("autoIcing", "自动制冰", "auto_icing", icon="mdi:cube-outline"),
    DeclarativeSwitchSpec("icingDeice", "制冰清洁", "icing_deice", icon="mdi:shimmer"),
    DeclarativeSwitchSpec("smartHumi", "智能控湿", "smart_humi", icon="mdi:water-percent"),
    DeclarativeSwitchSpec("ecoNaviSet", "节能导航", "eco_navi", icon="mdi:leaf"),
)

FRIDGE_SENSORS = (
    DeclarativeSensorSpec("PCTempCur", "冷藏室温度", "pc_temp_cur", device_class="temperature", unit="°C", state_class="measurement", invalid_values=frozenset({127, 255})),
    DeclarativeSensorSpec("PCTempSet", "冷藏室设定", "pc_temp_set_val", device_class="temperature", unit="°C", invalid_values=frozenset({127, 255})),
    DeclarativeSensorSpec("FCTempCur", "冷冻室温度", "fc_temp_cur", device_class="temperature", unit="°C", state_class="measurement", invalid_values=frozenset({127, 255})),
    DeclarativeSensorSpec("FCTempSet", "冷冻室设定", "fc_temp_set_val", device_class="temperature", unit="°C", invalid_values=frozenset({127, 255})),
    DeclarativeSensorSpec("SCB1TempCur", "变温室温度", "scb1_temp_cur", device_class="temperature", unit="°C", state_class="measurement", invalid_values=frozenset({127, 255})),
    DeclarativeSensorSpec("SCB2TempCur", "变温室2温度", "scb2_temp_cur", device_class="temperature", unit="°C", state_class="measurement", invalid_values=frozenset({127, 255})),
    DeclarativeSensorSpec("SCS1TempCur", "变温室S1温度", "scs1_temp_cur", device_class="temperature", unit="°C", state_class="measurement", invalid_values=frozenset({127, 255})),
    DeclarativeSensorSpec("SCS2TempCur", "变温室S2温度", "scs2_temp_cur", device_class="temperature", unit="°C", state_class="measurement", invalid_values=frozenset({127, 255})),
    DeclarativeSensorSpec("bodyOperating", "运行状态", "body_operating", icon="mdi:fridge", invalid_values=frozenset({255})),
)

FRIDGE_BINARY_SENSORS = (
    DeclarativeBinarySensorSpec("PCGate1", "冷藏室门1", "pc_gate_1", device_class="door"),
    DeclarativeBinarySensorSpec("PCGate2", "冷藏室门2", "pc_gate_2", device_class="door"),
    DeclarativeBinarySensorSpec("FCGate1", "冷冻室门1", "fc_gate_1", device_class="door"),
    DeclarativeBinarySensorSpec("FCGate2", "冷冻室门2", "fc_gate_2", device_class="door"),
    DeclarativeBinarySensorSpec("SCB1Gate", "变温室门1", "scb1_gate", device_class="door"),
    DeclarativeBinarySensorSpec("SCB2Gate", "变温室门2", "scb2_gate", device_class="door"),
    DeclarativeBinarySensorSpec("SCGate", "变温室门", "sc_gate", device_class="door"),
    DeclarativeBinarySensorSpec("ICGate", "制冰室门", "ic_gate", device_class="door"),
    DeclarativeBinarySensorSpec("gateAlarm", "门未关报警", "gate_alarm", device_class="problem"),
    DeclarativeBinarySensorSpec("PCTempCurAlarm", "冷藏室温度报警", "pc_temp_alarm", device_class="problem"),
    DeclarativeBinarySensorSpec("FCTempCurAlarm", "冷冻室温度报警", "fc_temp_alarm", device_class="problem"),
    DeclarativeBinarySensorSpec("SCB1TempCurAlarm", "变温室温度报警", "scb1_temp_alarm", device_class="problem"),
    DeclarativeBinarySensorSpec("waterLack", "制冰缺水", "water_lack", device_class="problem"),
    DeclarativeBinarySensorSpec("bodyOffline", "设备离线", "body_offline", device_class="problem"),
)

FRIDGE_PROTOCOLS = {
    DEVICE_SUBTYPE_FRIDGE_0100: {
        "label": "Fridge-0100",
        "categories": frozenset({CATEGORY_FRIDGE}),
        "verification": VERIFICATION_LIVE,
        "get_url": f"{API_BASE}FDevGetStatusInfo",
        "set_url": f"{API_BASE}FDevSetStatusInfo",
        "default_params": {},
        "control_params": {},
        "merge_current_status_for_control": True,
        "single_field_commands": False,
        "safe_control_keys": FRIDGE_SAFE_CONTROL_KEYS,
        "preset_to_air_volume": {},
        "air_volume_to_preset": {},
        "air_volume_steps": [],
        "run_mode_to_option": {},
        "option_to_run_mode": {},
        "signature_keys": frozenset({"PCTempCur", "FCTempCur", "PCTempSet", "FCTempSet"}),
        "dev_sub_type_prefixes": ("FRIDGE", "NR-"),
        "extra_selects": FRIDGE_EXTRA_SELECTS,
        "declarative_numbers": FRIDGE_NUMBERS,
        "declarative_switches": FRIDGE_SWITCHES,
        "declarative_sensors": FRIDGE_SENSORS,
        "declarative_binary_sensors": FRIDGE_BINARY_SENSORS,
        "status_request_id": 1,
        "set_request_id": 200,
        "uses_status_all": False,
        "status_identity_top_level": True,
        "set_identity_top_level": True,
        "use_xtoken_header": False,
        "supports_fan_entity": False,
        "supports_holiday_switch": False,
    },
}

# Fridge-16: common.js#getSendAllStatus and temp_set.js use SCB (large)
# compartments. Do not remap any existing SCS (small) entity to an SCB write.
_FRIDGE_16_BEAN = tuple(
    "PCTempSet FCTempSet SCS1TempSet SCS2TempSet SCB1TempSet SCB2TempSet "
    "quickFreeze vacation quickicing icingStop icingDeice ecoNaviSet RAModeCur "
    "SAModeCur silver preservation nanoe freshFrozen smartHumi autoIcing "
    "WCModeCur SCB1ModeCur SCB2ModeCur zhencaiSet".split()
)
_FRIDGE_16_NUMBERS = (
    replace(FRIDGE_NUMBERS[0], min_value=1),
    replace(FRIDGE_NUMBERS[1], max_value=-17),
    *(DeclarativeNumberSpec(
        f"SCB{i}TempSet", f"变温室（{side}）设定温度", f"scb{i}_temp_set",
        -25, 7, unit="°C", device_class="temperature", floor_key="FCTempSet",
        extra_mode_key=f"SCB{i}ModeCur",
    ) for i, side in ((1, "左"), (2, "右"))),
)
_FRIDGE_16_SELECTS = (
    {
        "field": "WCModeCur",
        "options": {0: "蔬果保鲜", 1: "红酒珍藏"},
        "require_present": True,
        "suffix": "wc_mode",
        "name_suffix": "冷藏区保鲜模式",
        "icon": "mdi:fruit-grapes-outline",
    },
)
FRIDGE_16: dict = {
    **FRIDGE_PROTOCOLS[DEVICE_SUBTYPE_FRIDGE_0100],
    "label": "Fridge-16", "verification": VERIFICATION_PROTOCOL,
    "control_bean_keys": _FRIDGE_16_BEAN,
    "safe_control_keys": tuple(n.key for n in _FRIDGE_16_NUMBERS) + (
        "WCModeCur", "nanoe", "smartHumi", "autoIcing", "icingDeice", "quickFreeze", "ecoNaviSet",
    ),
    "extra_selects": _FRIDGE_16_SELECTS,
    "declarative_numbers": _FRIDGE_16_NUMBERS,
    "declarative_sensors": (
        *(s for s in FRIDGE_SENSORS if not s.key.startswith("SCS")),
        *(DeclarativeSensorSpec(
            f"SCB{i}TempSet", f"变温室（{side}）设定", f"scb{i}_temp_set_val",
            device_class="temperature", unit="°C", invalid_values=frozenset({127, 255, 65535}),
        ) for i, side in ((1, "左"), (2, "右"))),
    ),
    "declarative_binary_sensors": tuple(
        replace(s, name_suffix="智能控湿缺水", translation_key="water_lack")
        if s.key == "waterLack" else s for s in FRIDGE_BINARY_SENSORS
    ),
}


def fridge16_changes(status: dict, changes: dict) -> dict:
    """Check the fresh snapshot and follow temp_set.js freezer linkage."""
    if len(changes) != 1:
        raise ValueError("Fridge-16 requires one action")
    key, target = next(iter(changes.items()))
    if key not in FRIDGE_16["safe_control_keys"] or type(target) is not int:
        raise ValueError("Invalid Fridge-16 action")
    if key == "smartHumi" and target and str(status.get("waterLack")) != "0":
        raise ValueError("Check smart humidity water level")
    if not key.endswith("TempSet"):
        if target not in (0, 1) or str(status.get(key)) not in ("0", "1"):
            raise ValueError("Invalid Fridge-16 mode")
        return changes

    result = dict(changes)
    for zone in _FRIDGE_16_NUMBERS:
        current = int(str(status.get(zone.key)))
        for value in (current, changes.get(zone.key, current)):
            if not zone.min_value <= value <= zone.max_value:
                raise ValueError("Invalid Fridge-16 temperature")
        if not zone.extra_mode_key or key not in (zone.key, "FCTempSet"):
            continue
        mode = int(str(status.get(zone.extra_mode_key)))
        if mode not in range(4):
            raise ValueError("Unknown compartment mode")
        if key == zone.key:
            if mode or target < int(str(status["FCTempSet"])):
                raise ValueError("Check compartment mode and freezer temperature")
        elif not mode and current < target:
            result[zone.key] = target
    return result


# 0100/Fridge-11: temp_set.js, fridge_func_set.js and common.js#getSendAllStatus.
DEVICE_SUBTYPE_FRIDGE_11 = "FRIDGE_11"
_FRIDGE_11_BEAN = tuple(
    "PCTempSet FCTempSet SCS1TempSet SCS2TempSet SCB1TempSet SCB2TempSet "
    "quickFreeze vacation quickicing icingStop icingDeice ecoNaviSet freshFrozen "
    "nanoe zhencaiSet silver preservation RAModeCur SAModeCur".split()
)
_FRIDGE_11_NUMBERS = tuple(
    DeclarativeNumberSpec(key, label + "设定温度", suffix, lo, hi, unit="°C",
                          device_class="temperature", extra_mode_key=block)
    for key, label, suffix, lo, hi, block in (
        ("PCTempSet", "冷藏室", "pc_temp_set", 1, 7, "vacation"),
        ("FCTempSet", "冷冻室", "fc_temp_set", -25, -17, None),
        ("SCB1TempSet", "变温室", "scb1_temp_set", -18, 5, None),
    )
)
FRIDGE_PROTOCOLS[DEVICE_SUBTYPE_FRIDGE_11] = {
    **FRIDGE_PROTOCOLS[DEVICE_SUBTYPE_FRIDGE_0100],
    "label": "Fridge-11", "verification": VERIFICATION_PROTOCOL,
    "dev_sub_type_prefixes": ("FRIDGE-11",), "exact_sub_type": True,
    "pin_by_dev_sub_type": True, "status_request_id": 100,
    "control_params": {},
    "control_bean_keys": _FRIDGE_11_BEAN,
    "safe_control_keys": ("PCTempSet", "FCTempSet", "SCB1TempSet", "quickFreeze",
                          "vacation", "quickicing", "icingStop", "icingDeice"),
    "extra_selects": (), "declarative_numbers": _FRIDGE_11_NUMBERS,
    "declarative_switches": (
        *(s for s in FRIDGE_SWITCHES if s.key in ("quickFreeze", "icingDeice")),
        DeclarativeSwitchSpec("vacation", "假日模式", "vacation"),
        DeclarativeSwitchSpec("quickicing", "快速制冰", "quick_icing"),
        DeclarativeSwitchSpec("icingStop", "停止制冰", "icing_stop"),
    ),
    "referer_template": "https://app.psmartcloud.com/ca/cn/0100/Fridge-11/index.html",
}

FRIDGE_SENSOR_KEYS_BY_SUBTYPE = {
    DEVICE_SUBTYPE_FRIDGE_11: (),
    DEVICE_SUBTYPE_FRIDGE_0100: (),
}

def fridge11_changes(status: dict, changes: dict) -> dict:
    """Validate one action against live state, not previous optimistic writes."""
    if any(str(status.get(k)) in {"None", "", "127", "255", "65535"} for k in _FRIDGE_11_BEAN):
        raise ValueError("Fridge-11 requires a complete, current settings snapshot")
    flags = {"quickFreeze", "vacation", "quickicing", "icingStop", "icingDeice"}
    if len(changes) != 1 or any(str(status.get(k)) not in ("0", "1") for k in flags):
        raise ValueError("Incomplete Fridge-11 mode state")
    key, target = next(iter(changes.items()))
    if key in flags and target not in (0, 1):
        raise ValueError("Invalid Fridge-11 switch state")
    for zone in _FRIDGE_11_NUMBERS:
        value = changes.get(zone.key, status.get(zone.key))
        if not zone.min_value <= int(str(value)) <= zone.max_value:
            raise ValueError("Fridge-11 temperature outside zone limits")
    vacation = int(status["vacation"])
    if key == "PCTempSet" and vacation:
        raise ValueError("Refrigerator temperature locked during vacation")
    ice = {"quickicing", "icingStop", "icingDeice"}
    if key in ice:
        if int(status["icingDeice"]) or str(status.get("iceDetection")) != "0":
            raise ValueError("Ice maker busy or state unknown")
        if vacation and ((key == "quickicing" and target) or (key == "icingStop" and not target)):
            raise ValueError("Ice setting conflicts with vacation")
        if target:
            return {mode: int(mode == key) for mode in ice}
    return changes
