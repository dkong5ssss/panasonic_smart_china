"""Category 0600 washer, 0610 dryer, and 0630 auto-dosing knob protocols.

Sources:
- Official 0600/42 web control page on app.psmartcloud.com
- Real-device verified community implementations:
  lxg20082008/panasonic_smart_china_laundry (XQG100-L188 & FDC-L1026D) and
  mcdona1d/panasonic_smart_china PR #12 (briansun92).
"""
from __future__ import annotations

from .base import (
    API_BASE,
    CATEGORY_DRYER,
    CATEGORY_KNOB,
    CATEGORY_WASHER,
    VERIFICATION_LIVE,
    DeclarativeBinarySensorSpec,
    DeclarativeButtonSpec,
    DeclarativeNumberSpec,
    DeclarativeSensorSpec,
    DeclarativeSwitchSpec,
)

DEVICE_SUBTYPE_WASHER_0600 = "WASHER_0600"
DEVICE_SUBTYPE_DRYER_0610 = "DRYER_0610"
DEVICE_SUBTYPE_KNOB_0630 = "KNOB_0630"

LAUNDRY_RUN_STAGE = {
    0: "电源待机",
    1: "初期设定",
    2: "运转中",
    3: "预约中",
    4: "预约中",
    5: "运转终了",
    6: "异常中",
    7: "中途关机",
}

LAUNDRY_RUN_STATUS = {
    0: "暂停",
    1: "运行",
}

LAUNDRY_LEVEL_TEXT = {
    0: "关",
    1: "低",
    2: "中",
    3: "高",
}

LAUNDRY_PROGRAMS = {
    0: "一键智洗",
    1: "棉织物",
    2: "化纤",
    3: "羊毛",
    4: "丝绸内衣",
    5: "运动服",
    6: "衬衫",
    7: "混合",
    8: "羽绒服",
    9: "筒洗净",
    11: "大物",
    12: "顽渍洗",
    13: "超快速",
    15: "95℃除菌",
    16: "节能洗",
    21: "随心洗",
    22: "超柔",
    23: "nanoeX除菌",
    24: "户外服",
    25: "牛仔",
    26: "除螨",
    27: "nanoeX除味",
    28: "nanoeX防霉",
    29: "净漂",
    30: "亮彩",
    32: "单漂洗",
    33: "单脱水",
    34: "自动干衣",
    35: "低温烘干",
    36: "定时烘干",
    37: "单烘干",
    44: "自投入保养",
    45: "清屑洁筒",
    50: "nanoeX防过敏",
    51: "nanoeX除皱",
    52: "nanoeX蓬松",
    53: "nanoeX毛皮养护",
    57: "暖衣",
    58: "空气洗",
    59: "漂+脱",
    60: "除菌空气洗",
    63: "一键智烘",
    70: "快烘",
    71: "毛巾",
    72: "婴童装",
    73: "随心烘",
    74: "nanoeX一键智护",
    75: "定时暖风",
    77: "冷风清新",
    78: "除螨洗",
    79: "焕新空气洗",
    80: "工装校服",
    81: "夜间烘",
    82: "晒被/暖被",
    83: "热风暖衣",
}

WASHER_COMMON_PROGRAMS = {
    k: LAUNDRY_PROGRAMS[k]
    for k in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 15, 16, 21, 22, 24, 25, 29, 30, 32, 33, 59, 78)
}

DRYER_COMMON_PROGRAMS = {
    k: LAUNDRY_PROGRAMS[k]
    for k in (1, 2, 3, 4, 5, 6, 7, 8, 11, 15, 23, 24, 25, 27, 50, 51, 52, 53, 63, 70, 71, 72, 73, 77, 80, 82, 83)
}

DRY_STYLE_MAP = {1: "节能", 2: "快速"}
DRY_MODE_MAP = {0: "无", 1: "熨衣", 2: "即穿", 3: "入柜", 4: "暖衣"}
DRY_TEMP_MAP = {1: "40℃", 2: "45℃", 3: "50℃", 4: "55℃", 5: "60℃", 6: "65℃"}
WASH_TEMP_MAP = {
    0: "冷水",
    1: "30℃",
    2: "40℃",
    3: "50℃",
    4: "60℃",
    6: "70℃",
    7: "80℃",
    8: "90℃",
    9: "95℃",
    10: "100℃",
}

# Status BD158 key -> WDevSetStatusInfoCommon snapshot key
LAUNDRY_STATUS_TO_SET_MAP = {
    "washCycleOrg": "washCycle",
    "rinseCycleOrg": "rinseCycle",
    "spinCycleOrg": "spinCycle",
    "supplyAirCycleStatus": "supplyAirCycle",
    **{f"{key}Org": f"{key}Cycle" for key in (
        "dry", "preWash", "easyIroning", "nanoe", "supplyAir", "cool", "selfPut",
        "bitsClean", "preHandle",
    )},
}

PARAMS_WASHER_TEMPLATE = {
    "washModel": 0,
    "powerStatus": 1,
    "runingStatus": 0,
    "program": 5,
    "washCycle": 1,
    "rinseCycle": 1,
    "spinCycle": 1,
    "dryCycle": 0,
    "preWashCycle": 0,
    "easyIroningCycle": 0,
    "nanoeCycle": 0,
    "supplyAirCycle": 0,
    "coolCycle": 0,
    "selfPutCycle": 0,
    "bitsCleanCycle": 0,
    "preHandleCycle": 0,
    "washTime": 45,
    "rinseTime": 2,
    "spinTime": 6,
    "dryTime": 0,
    "preWash": 0,
    "easyIroning": 0,
    "nanoe": 0,
    "spinSpeed": 4,
    "waterLevel": 1,
    "temperature": 0,
    "mute": 0,
    "activeFoam": 1,
    "cycpump": 1,
    "agPlus": 0,
    "childLock": 0,
    "timeDelayTotal": 0,
    "extraRinse": 0,
    "dryType": 0,
    "selfPut": 0,
    "waterLevelSwitch": 1,
    "runTimeSwitch": 0,
    "detergent": 1,
    "softener": 1,
    "detergentLevel": 2,
    "softenerLevel": 2,
    "rinseType": 0,
    "programType": 0,
    "popupStatus": 0,
    "washType": 0,
    "customizeName": "",
    "cpId": 0,
}

PARAMS_DRYER_TEMPLATE = {
    "washModel": 2,
    "powerStatus": 1,
    "runingStatus": 0,
    "program": 3,
    "washCycle": 0,
    "rinseCycle": 0,
    "spinCycle": 0,
    "dryCycle": 1,
    "preWashCycle": 0,
    "easyIroningCycle": 0,
    "nanoeCycle": 0,
    "supplyAirCycle": 1,
    "coolCycle": 0,
    "selfPutCycle": 0,
    "bitsCleanCycle": 0,
    "preHandleCycle": 0,
    "drySpend": 0,
    "dryMode": 0,
    "dryTemp": 0,
    "dryStyle": 1,
    "washTime": 0,
    "rinseTime": 0,
    "spinTime": 0,
    "dryTime": 20,
    "preWash": 0,
    "easyIroning": 0,
    "nanoe": 0,
    "spinSpeed": 0,
    "waterLevel": 0,
    "temperature": 0,
    "mute": 0,
    "activeFoam": 0,
    "cycpump": 0,
    "agPlus": 0,
    "childLock": 0,
    "timeDelayTotal": 0,
    "extraRinse": 0,
    "dryType": 1,
    "selfPut": 0,
    "waterLevelSwitch": 0,
    "runTimeSwitch": 0,
    "detergent": 0,
    "softener": 0,
    "rinseType": 0,
    "programType": 0,
    "popupStatus": 0,
    "washType": 0,
    "customizeName": "",
    "cpId": 0,
}

# BD158 fields verified against 0600/32 and 0610/29 washPage.js.
# timeDelayResidual is in HOURS; runingTimeResidual is already in minutes.
SPIN_SPEED = {0: "500", 2: "700", 4: "900", 5: "1000", 7: "1200", 9: "1400", 11: "1600", 15: "不脱水"}
WATER_LEVEL = {0: "少量", 1: "低", 2: "中", 4: "高"}
DRY_TYPE = {0: "自动", 1: "低温", **{
    i: f"定时{minutes}分钟" for i, minutes in enumerate((30, 60, 90, 120, 180, 210), 2)
}}


def normalize_status(data: dict) -> None:
    """Preserve legacy entity IDs and never turn missing door data into 'closed'."""
    for dest, source in (("doorStatus", "gateStatus"), ("filterCleanRemind", "filterCleanReminder"),
                         ("waterBoxFull", "waterFullReminder")):
        raw = str(data.get(source))
        if str(data.get(dest)) not in ("0", "1") and raw in ("0", "1"):
            data[dest] = 1 - int(raw) if source == "gateStatus" else int(raw)


def _setting(key, label, options):
    return {"field": key, "name_suffix": label, "options": options,
            "suffix": f"set_{key}", "require_present": True, "require_remote_key": "remoteStatus"}


LAUNDRY_COMMON_SENSORS = (
    DeclarativeSensorSpec("runingTimeTotal", "总运行时间", "duration_total", device_class="duration", unit="min"),
    DeclarativeSensorSpec("timeDelayResidual", "预约剩余", "delay_remaining", device_class="duration", unit="h"),
    DeclarativeSensorSpec("waterTemp", "实际水温", "water_temperature", device_class="temperature", unit="°C", invalid_values=frozenset({127, 255, 65535})),
    DeclarativeSensorSpec("dryType", "烘干类型", "dry_type", value_map=DRY_TYPE),
    DeclarativeSensorSpec("dryTime", "烘干时间", "dry_time", device_class="duration", unit="min"),
    DeclarativeSensorSpec("washModel", "洗涤模式", "wash_model", value_map={0: "洗涤", 1: "洗干", 2: "烘干", 3: "护理", 4: "健康"}),
    DeclarativeSensorSpec("runingStage", "运行阶段", "run_stage", icon="mdi:washing-machine", value_map=LAUNDRY_RUN_STAGE, invalid_values=frozenset({255})),
    DeclarativeSensorSpec("runingStatus", "运行状态", "run_status", icon="mdi:play-pause", value_map=LAUNDRY_RUN_STATUS, invalid_values=frozenset({255})),
    DeclarativeSensorSpec("program", "当前程序", "program", icon="mdi:format-list-bulleted", value_map=LAUNDRY_PROGRAMS, invalid_values=frozenset({255})),
    DeclarativeSensorSpec("timeRemaining", "剩余时间", "time_remaining", device_class="duration", unit="min", icon="mdi:timer-outline", invalid_values=frozenset({65535}), fallback_keys=("runingTimeResidual", "remainTime")),
    DeclarativeSensorSpec("temperature", "设定温度", "temperature", icon="mdi:thermometer", value_map=WASH_TEMP_MAP, invalid_values=frozenset({255})),
    DeclarativeSensorSpec("errorCode", "故障码", "error_code", icon="mdi:alert-circle-outline", invalid_values=frozenset()),
)

WASHER_SENSORS = LAUNDRY_COMMON_SENSORS + (
    DeclarativeSensorSpec("spinSpeed", "脱水转速 (rpm)", "spin_speed", value_map=SPIN_SPEED),
    DeclarativeSensorSpec("waterLevel", "水位", "water_level", value_map=WATER_LEVEL),
    DeclarativeSensorSpec("washTime", "洗涤时间", "wash_time", device_class="duration", unit="min"),
    DeclarativeSensorSpec("spinTime", "脱水时间", "spin_time", device_class="duration", unit="min"),
    DeclarativeSensorSpec("rinseTime", "漂洗次数", "rinse_count"),
    DeclarativeSensorSpec("detergentResidual", "洗衣液余量", "detergent_residual", icon="mdi:cup-water", value_map=LAUNDRY_LEVEL_TEXT, invalid_values=frozenset({255})),
    DeclarativeSensorSpec("softenerResidual", "柔软剂余量", "softener_residual", icon="mdi:cup-water", value_map=LAUNDRY_LEVEL_TEXT, invalid_values=frozenset({255})),
)

DRYER_SENSORS = LAUNDRY_COMMON_SENSORS + (
    DeclarativeSensorSpec("drySpend", "干衣度", "dry_level"),
    DeclarativeSensorSpec("airVo", "风量档位", "dry_air_volume"),
    DeclarativeSensorSpec("dryStyle", "烘干风格", "dry_style", icon="mdi:tumble-dryer", value_map=DRY_STYLE_MAP, invalid_values=frozenset({255})),
    DeclarativeSensorSpec("dryMode", "烘干模式", "dry_mode", icon="mdi:tumble-dryer", value_map=DRY_MODE_MAP, invalid_values=frozenset({255})),
    DeclarativeSensorSpec("dryTemp", "烘干温度", "dry_temp", icon="mdi:thermometer", value_map=DRY_TEMP_MAP, invalid_values=frozenset({255})),
)

LAUNDRY_COMMON_BINARY_SENSORS = (
    DeclarativeBinarySensorSpec("runingStage", "预约中", "delay_active", on_values=(3, 4)),
    DeclarativeBinarySensorSpec("runingStage", "运转中", "running", device_class="running", on_values=(2,)),
    DeclarativeBinarySensorSpec("runingStage", "运转终了", "finished", icon="mdi:check-circle-outline", on_values=(5,)),
    DeclarativeBinarySensorSpec("runingStage", "运行异常", "fault", device_class="problem", on_values=(6,)),
    DeclarativeBinarySensorSpec("doorStatus", "机门打开", "door_open", device_class="door"),
    DeclarativeBinarySensorSpec("childLock", "童锁状态", "child_lock_state", device_class="lock"),
    DeclarativeBinarySensorSpec("remoteStatus", "远程控制就绪", "remote_ready", device_class="connectivity"),
    DeclarativeBinarySensorSpec("filterCleanRemind", "滤网需清洁", "filter_clean_remind", device_class="problem"),
)

WASHER_BINARY_SENSORS = LAUNDRY_COMMON_BINARY_SENSORS + (
    *(DeclarativeBinarySensorSpec(key, name, f"washer_{key}") for key, name in (
        ("extraRinse", "加漂洗"), ("mute", "静音"), ("preWash", "预洗"), ("agPlus", "光动银"),
        ("activeFoam", "水氧泡沫净"), ("cycpump", "离心净水洗"), ("easyIroning", "免熨烫"),
        ("nanoe", "nanoeX"), ("detergent", "洗衣液投放"), ("softener", "柔软剂投放"),
    )),
    DeclarativeBinarySensorSpec("detergentLack", "洗衣液不足", "detergent_lack", device_class="problem"),
    DeclarativeBinarySensorSpec("softenerLack", "柔软剂不足", "softener_lack", device_class="problem"),
)

DRYER_BINARY_SENSORS = LAUNDRY_COMMON_BINARY_SENSORS + (
    *(DeclarativeBinarySensorSpec(key, name, f"dryer_{key}") for key, name in (
        ("careAgentLack", "护理剂不足"), ("careAgentBuyRemind", "护理剂购买提醒"),
        ("delayClothes", "防皱保持"), ("washLinkSync", "洗烘联动"), ("keepFreshen", "清新保持"),
    )),
    DeclarativeBinarySensorSpec("waterBoxFull", "水箱已满", "water_box_full", device_class="problem"),
)

LAUNDRY_SWITCHES = (
    DeclarativeSwitchSpec("powerStatus", "电源", "power", icon="mdi:power", require_present=False, require_remote_key="remoteStatus"),
    DeclarativeSwitchSpec("childLock", "童锁", "child_lock", icon="mdi:lock", require_remote_key="remoteStatus"),
)

LAUNDRY_BUTTONS = (
    DeclarativeButtonSpec(
        unique_suffix="start",
        name_suffix="启动",
        overrides={"runingStatus": 1, "startType": 1, "smartCloudProgram": 0},
        icon="mdi:play",
        require_remote_key="remoteStatus",
    ),
    DeclarativeButtonSpec(
        unique_suffix="pause",
        name_suffix="暂停",
        overrides={"runingStatus": 0},
        icon="mdi:pause",
        require_remote_key="remoteStatus",
    ),
)

WASHER_EXTRA_SELECTS = (
    _setting("temperature", "设置水温", WASH_TEMP_MAP),
    _setting("waterLevel", "设置水位", WATER_LEVEL),
    _setting("spinSpeed", "设置转速 (rpm)", SPIN_SPEED),
    _setting("dryType", "设置烘干类型", DRY_TYPE),
    {
        "field": "program",
        "options": WASHER_COMMON_PROGRAMS,
        "suffix": "wash_program",
        "name_suffix": "洗涤程序",
        "icon": "mdi:washing-machine",
        "require_remote_key": "remoteStatus",
    },
)

DRYER_EXTRA_SELECTS = (
    _setting("dryType", "设置烘干类型", DRY_TYPE),
    {
        "field": "program",
        "options": DRYER_COMMON_PROGRAMS,
        "suffix": "dry_program",
        "name_suffix": "烘干程序",
        "icon": "mdi:tumble-dryer",
        "require_remote_key": "remoteStatus",
    },
    {
        "field": "dryStyle",
        "options": DRY_STYLE_MAP,
        "suffix": "dry_style_select",
        "name_suffix": "烘干风格",
        "icon": "mdi:tumble-dryer",
        "require_remote_key": "remoteStatus",
    },
)

KNOB_SENSORS = (
    DeclarativeSensorSpec("electricity", "电量", "battery", device_class="battery", unit="%", state_class="measurement", invalid_values=frozenset({255})),
    DeclarativeSensorSpec("chargeStatus", "充电状态", "charge_status", icon="mdi:battery-charging", value_map={0: "未充电", 1: "充电中"}, invalid_values=frozenset({255})),
    DeclarativeSensorSpec("adsorbedStatus", "吸附状态", "adsorbed_status", icon="mdi:magnet", value_map={0: "未吸附", 1: "已吸附"}, invalid_values=frozenset({255})),
    DeclarativeSensorSpec("knobOfflineStatus", "在线状态", "online_status", icon="mdi:wifi", value_map={0: "在线", 1: "离线"}, invalid_values=frozenset({255})),
)

KNOB_SWITCHES = (
    DeclarativeSwitchSpec("findStatus", "找一找", "find", icon="mdi:bell-ring-outline", require_present=False),
)

KNOB_BUTTONS = (
    DeclarativeButtonSpec(
        unique_suffix="find_beep",
        name_suffix="蜂鸣寻物",
        overrides={"findStatus": 1},
        icon="mdi:bell-ring",
    ),
)

LAUNDRY_PROTOCOLS: dict[str, dict] = {
    DEVICE_SUBTYPE_WASHER_0600: {
        "label": "Washer-0600",
        "categories": frozenset({CATEGORY_WASHER}),
        "verification": VERIFICATION_LIVE,
        "get_url": f"{API_BASE}WDevGetStatusInfoBD158",
        "set_url": f"{API_BASE}WDevSetStatusInfoCommon",
        "default_params": {},
        "control_params": PARAMS_WASHER_TEMPLATE,
        "merge_current_status_for_control": True,
        "single_field_commands": False,
        "status_to_set_snapshot_map": LAUNDRY_STATUS_TO_SET_MAP,
        "safe_control_keys": [
            *PARAMS_WASHER_TEMPLATE.keys(),
            "startType",
            "smartCloudProgram",
        ],
        "preset_to_air_volume": {},
        "air_volume_to_preset": {},
        "air_volume_steps": [],
        "run_mode_to_option": {},
        "option_to_run_mode": {},
        "signature_keys": frozenset({"runingStage", "runingStatus", "washCycleOrg", "detergentResidual"}),
        "extra_selects": WASHER_EXTRA_SELECTS,
        "declarative_numbers": (
            DeclarativeNumberSpec("washTime", "设置洗涤时间", "set_wash_time", 5, 75, 5, "min"),
            DeclarativeNumberSpec("rinseTime", "设置漂洗次数", "set_rinse_count", 1, 3),
            DeclarativeNumberSpec("spinTime", "设置脱水时间", "set_spin_time", 1, 15, unit="min"),
        ),
        "declarative_switches": LAUNDRY_SWITCHES,
        "declarative_buttons": LAUNDRY_BUTTONS,
        "declarative_sensors": WASHER_SENSORS,
        "declarative_binary_sensors": WASHER_BINARY_SENSORS,
        "status_request_id": 100,
        "set_request_id": 200,
        "uses_status_all": False,
        "status_identity_top_level": True,
        "set_identity_top_level": True,
        "use_xtoken_header": True,
        "allow_non_json_set_response": True,
        "supports_fan_entity": False,
        "supports_holiday_switch": False,
    },
    DEVICE_SUBTYPE_DRYER_0610: {
        "label": "Dryer-0610",
        "categories": frozenset({CATEGORY_DRYER}),
        "verification": VERIFICATION_LIVE,
        "get_url": f"{API_BASE}WDevGetStatusInfoBD158",
        "set_url": f"{API_BASE}WDevSetStatusInfoCommon",
        "default_params": {},
        "control_params": PARAMS_DRYER_TEMPLATE,
        "merge_current_status_for_control": True,
        "single_field_commands": False,
        "status_to_set_snapshot_map": LAUNDRY_STATUS_TO_SET_MAP,
        "safe_control_keys": [
            *PARAMS_DRYER_TEMPLATE.keys(),
            "startType",
            "smartCloudProgram",
        ],
        "preset_to_air_volume": {},
        "air_volume_to_preset": {},
        "air_volume_steps": [],
        "run_mode_to_option": {},
        "option_to_run_mode": {},
        "signature_keys": frozenset({"runingStage", "runingStatus", "dryStyle", "dryMode"}),
        "extra_selects": DRYER_EXTRA_SELECTS,
        "declarative_numbers": (
            DeclarativeNumberSpec("dryTime", "设置烘干时间", "set_dry_time", 10, 120, 5, "min"),
        ),
        "declarative_switches": LAUNDRY_SWITCHES,
        "declarative_buttons": LAUNDRY_BUTTONS,
        "declarative_sensors": DRYER_SENSORS,
        "declarative_binary_sensors": DRYER_BINARY_SENSORS,
        "status_request_id": 100,
        "set_request_id": 200,
        "uses_status_all": False,
        "status_identity_top_level": True,
        "set_identity_top_level": True,
        "use_xtoken_header": True,
        "allow_non_json_set_response": True,
        "supports_fan_entity": False,
        "supports_holiday_switch": False,
    },
    DEVICE_SUBTYPE_KNOB_0630: {
        "label": "Knob-0630",
        "categories": frozenset({CATEGORY_KNOB}),
        "verification": VERIFICATION_LIVE,
        "get_url": f"{API_BASE}WDevGetKnobStatus",
        "set_url": f"{API_BASE}WDevSetKnobStatus",
        "default_params": {"electricity": 100, "findStatus": 0},
        "control_params": {},
        "merge_current_status_for_control": False,
        "single_field_commands": True,
        "sparse_control_payload": True,
        "safe_control_keys": ["findStatus"],
        "preset_to_air_volume": {},
        "air_volume_to_preset": {},
        "air_volume_steps": [],
        "run_mode_to_option": {},
        "option_to_run_mode": {},
        "signature_keys": frozenset({"electricity", "chargeStatus", "adsorbedStatus", "knobOfflineStatus"}),
        "extra_selects": (),
        "declarative_switches": KNOB_SWITCHES,
        "declarative_buttons": KNOB_BUTTONS,
        "declarative_sensors": KNOB_SENSORS,
        "status_request_id": 100,
        "set_request_id": 200,
        "uses_status_all": False,
        "status_identity_top_level": True,
        "set_identity_top_level": True,
        "use_xtoken_header": True,
        "supports_fan_entity": False,
        "supports_holiday_switch": False,
    },
}

LAUNDRY_SENSOR_KEYS_BY_SUBTYPE = {
    DEVICE_SUBTYPE_WASHER_0600: (),
    DEVICE_SUBTYPE_DRYER_0610: (),
    DEVICE_SUBTYPE_KNOB_0630: (),
}

# Only expose new controls on the BD158 subtypes with a documented control page.
SETTINGS_SUBTYPES = {DEVICE_SUBTYPE_WASHER_0600: "32", DEVICE_SUBTYPE_DRYER_0610: "29"}
SETTING_KEYS = {"dryType", "waterLevel", "spinSpeed", "temperature", "washTime",
                "spinTime", "rinseTime", "dryTime"}


def can_adjust(status: dict, key: str) -> bool:
    """No edits during a cycle, even if the physical remote switch is on."""
    return (str(status.get("remoteStatus")) == "1"
            and str(status.get("runingStage")) == "1"
            and str(status.get("runingStatus")) == "0"
            and str(status.get("forbidSetting", 0)) == "0"
            and str(status.get("program")) not in ("None", "", "255", "65535")
            and str(status.get(key)) not in ("None", "", "255", "65535"))


def setting_changes(subtype: str, status: dict, changes: dict) -> dict:
    """Validate one BD158 setting and supply official companion flags."""
    if len(changes) != 1:
        raise ValueError("Only one laundry setting can change at a time")
    key, value = next(iter(changes.items()))
    if type(value) is not int or not can_adjust(status, key):
        raise ValueError("Laundry setting unavailable; check remote control and program state")
    cfg = LAUNDRY_PROTOCOLS[subtype]
    for option in cfg["extra_selects"]:
        if key == option["field"] and value in option["options"]:
            return {**changes, "waterLevelSwitch": 1} if key == "waterLevel" else changes
    for number in cfg["declarative_numbers"]:
        if (key == number.key and number.min_value <= value <= number.max_value
                and (value - number.min_value) % number.step == 0):
            if key in ("washTime", "spinTime"):
                return {**changes, "runTimeSwitch": 1}
            return changes
    raise ValueError("Unsupported laundry setting or step")
