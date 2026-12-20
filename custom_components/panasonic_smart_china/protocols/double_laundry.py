"""Read-only 0600/40 panel, including NA-G3D57.

Source: Panasonic /ca/cn/0600/40/js/{common/common,common/collocation,index}.js.
The online panel reads faults first, then statusList in upper/lower order.
Do not use the single-drum endpoint used by the panel's offline demo.
"""
from __future__ import annotations

from .base import (
    API_BASE,
    CATEGORY_WASHER,
    VERIFICATION_LIVE,
    DeclarativeBinarySensorSpec,
    DeclarativeSensorSpec,
)
from .laundry import LAUNDRY_PROGRAMS, LAUNDRY_RUN_STAGE

DOUBLE_WASHER = "WASHER_DOUBLE_0600_40"
DRUMS = (("upper", "上筒", "mdi:tumble-dryer"), ("lower", "下筒", "mdi:washing-machine"))
PAUSED = 8  # Local display value only. Never accept 8 as a wire stage.
STAGES = {**LAUNDRY_RUN_STAGE, 1: "待机中", PAUSED: "暂停中"}
# The panel's DOUBLE program table differs from the single-drum catalog.
PROGRAMS = {
    **{k: v for k, v in LAUNDRY_PROGRAMS.items() if k != 63},
    7: "混合洗", 12: "浸泡洗", 14: "快洗30", 16: "智洗", 19: "单脱水模式",
    35: "低温干衣", 36: "定时干衣", 37: "单干衣模式", 44: "智能投放保养",
    54: "nanoeX 婴童暖衣", 64: "羊绒", 65: "针织", 66: "高档衬衫",
    67: "雪纺", 68: "内衣", 69: "晶钻蕾丝", 76: "NanoeX护衣", 82: "晒被",
}


def matches(category: str | None, subtype: object) -> bool:
    return category == CATEGORY_WASHER and str(subtype).strip() == "40"


def _sensors():
    for key, label, icon in DRUMS:
        yield DeclarativeSensorSpec(
            f"{key}_stage", f"{label}状态", f"{key}_stage",
            icon=icon, value_map=STAGES, require_present=False,
        )
        yield DeclarativeSensorSpec(
            f"{key}_program", f"{label}程序", f"{key}_program",
            icon=icon, value_map=PROGRAMS, require_present=False,
        )
        yield DeclarativeSensorSpec(
            f"{key}_minutes", f"{label}剩余时间", f"{key}_minutes",
            device_class="duration", unit="min", icon="mdi:timer-outline",
            invalid_values=frozenset({65535}), require_present=False,
        )


FAULT_QUERY = {
    "get_url": f"{API_BASE}WDevGetStatusDouble",
    "status_identity_top_level": True,
    "use_xtoken_header": True,
    "status_request_id": 1,
}
PROTOCOL = {
    **FAULT_QUERY,
    "label": DOUBLE_WASHER,
    "categories": frozenset({CATEGORY_WASHER}),
    "verification": VERIFICATION_LIVE,
    "get_url": f"{API_BASE}WDevGetStatusInfoDouble",
    "status_request_id": 2,
    "set_url": "",
    "control_params": {},
    "default_params": {},
    "safe_control_keys": [],
    "merge_current_status_for_control": False,
    "single_field_commands": False,
    "preset_to_air_volume": {},
    "air_volume_to_preset": {},
    "air_volume_steps": [],
    "run_mode_to_option": {},
    "option_to_run_mode": {},
    "supports_fan_entity": False,
    "supports_holiday_switch": False,
    "declarative_sensors": tuple(_sensors()),
    "declarative_binary_sensors": tuple(
        DeclarativeBinarySensorSpec(
            f"{key}_running", f"{label}运行", f"{key}_running",
            device_class="running", icon=icon, require_present=False,
        )
        for key, label, icon in DRUMS
    ),
}


class DoubleStatusError(ValueError):
    """Safe, locally generated error suitable for the HA diagnostics card."""


def _number(value: object) -> int | None:
    if type(value) is int:
        return value
    if isinstance(value, str) and len(value) <= 5 and value.isascii() and value.isdecimal():
        return int(value)
    return None


def parse_status(faults: dict, results: dict) -> dict:
    """Extract only known fields. Never guess a drum from a lone record."""
    items = results.get("statusList")
    if not isinstance(items, list) or len(items) != 2:
        raise DoubleStatusError("双筒状态列表缺失或数量异常")
    values = {}
    for (key, label, _), item in zip(DRUMS, items):
        fault = faults.get(f"{key}Code")
        if fault == "OFFLINE":
            raise DoubleStatusError(f"{label}离线")
        if fault:
            values[f"{key}_stage"] = 6
            continue
        if not isinstance(item, dict):
            raise DoubleStatusError(f"{label}状态缺失")
        stage = _number(item.get("runingStage"))
        if stage not in LAUNDRY_RUN_STAGE:
            raise DoubleStatusError(f"{label}阶段未知")
        running = _number(item.get("runingStatus"))
        values[f"{key}_stage"] = PAUSED if stage == 2 and running == 0 else stage
        if stage == 2:
            if running in (0, 1):
                values[f"{key}_running"] = running
            minutes = _number(item.get("runingTimeResidual"))
            if minutes is not None and 0 <= minutes < 65535:
                values[f"{key}_minutes"] = minutes
        elif stage != 6:
            values[f"{key}_running"] = 0
        if stage in (2, 3, 4, 5):
            program = _number(item.get("program"))
            if program is not None and 0 <= program < 255:
                values[f"{key}_program"] = program
    return values
