"""Shared protocol definitions and declarative entity descriptors (pure stdlib).

Keep this package free of ``homeassistant`` imports so protocol definitions,
category matching, and payload builders remain unit-testable without Home
Assistant installed.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

API_BASE = "https://app.psmartcloud.com/App/"

# Panasonic Smart China cloud device categories (middle segment of deviceId:
# ``<MAC>_<CATEGORY>_<SUFFIX>``).
CATEGORY_FRIDGE = "0100"
CATEGORY_WASHER = "0600"
CATEGORY_DRYER = "0610"
CATEGORY_KNOB = "0630"
CATEGORY_ERV = "0800"
CATEGORY_PURIFIER = "0810"
CATEGORY_YUBA = "0820"
CATEGORY_AIR_CLEANER = "0830"
CATEGORY_HUMIDIFIER = "0840"
CATEGORY_ERV_ALT = "0850"
CATEGORY_AC = "0900"

CATEGORY_LABELS: dict[str, str] = {
    CATEGORY_FRIDGE: "冰箱",
    CATEGORY_WASHER: "洗衣机",
    CATEGORY_DRYER: "烘护干衣机",
    CATEGORY_KNOB: "智能投放旋钮",
    CATEGORY_ERV: "新风机",
    CATEGORY_ERV_ALT: "小型新风机",
    CATEGORY_PURIFIER: "空气净化器",
    CATEGORY_YUBA: "风暖浴霸",
    CATEGORY_AIR_CLEANER: "空气净化/气候站",
    CATEGORY_HUMIDIFIER: "加湿器",
    CATEGORY_AC: "空调/风管机",
}

ERV_CATEGORIES = frozenset({CATEGORY_ERV, CATEGORY_ERV_ALT})

SUPPORTED_DEVICE_CATEGORIES = frozenset(
    {
        CATEGORY_FRIDGE,
        CATEGORY_WASHER,
        CATEGORY_DRYER,
        CATEGORY_KNOB,
        CATEGORY_ERV,
        CATEGORY_PURIFIER,
        CATEGORY_YUBA,
        CATEGORY_AIR_CLEANER,
        CATEGORY_HUMIDIFIER,
        CATEGORY_ERV_ALT,
        CATEGORY_AC,
    }
)

# Verification status tags exposed in docs and diagnostics.
VERIFICATION_LIVE = "verified"
VERIFICATION_PROTOCOL = "protocol_verified"
VERIFICATION_EXPERIMENTAL = "experimental"


def extract_device_category(device_id: str | None) -> str | None:
    """Return the 4-digit category code from ``<MAC>_<CATEGORY>_<SUFFIX>``."""
    if not device_id:
        return None
    parts = str(device_id).split("_")
    if len(parts) >= 2 and parts[1].isdigit() and len(parts[1]) == 4:
        return parts[1]
    return None


@dataclass(frozen=True)
class DeclarativeSensorSpec:
    """Declarative sensor descriptor for non-ERV (and generic) appliances."""

    key: str
    name_suffix: str
    unique_suffix: str
    device_class: str | None = None
    unit: str | None = None
    icon: str | None = None
    state_class: str | None = None
    value_map: dict[int, str] | None = None
    scale: float = 1.0
    invalid_values: frozenset[int] = frozenset({255, 65535})
    require_present: bool = True
    fallback_keys: tuple[str, ...] = ()
    extra_attr_keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class DeclarativeBinarySensorSpec:
    """Declarative binary_sensor descriptor."""

    key: str
    name_suffix: str
    unique_suffix: str
    device_class: str | None = None
    icon: str | None = None
    on_values: tuple[int, ...] = (1,)
    nonzero: bool = False
    require_present: bool = True
    translation_key: str | None = None


@dataclass(frozen=True)
class DeclarativeSwitchSpec:
    """Declarative switch descriptor."""

    key: str
    name_suffix: str
    unique_suffix: str
    icon: str | None = None
    on_value: int = 1
    off_value: int = 0
    capability_key: str | None = None
    capability_exempt_suffixes: frozenset[str] = frozenset()
    require_present: bool = True
    require_remote_key: str | None = None
    device_class: str | None = None


@dataclass(frozen=True)
class DeclarativeNumberSpec:
    """Declarative number descriptor (e.g. refrigerator zone temperature)."""

    key: str
    name_suffix: str
    unique_suffix: str
    min_value: float
    max_value: float
    step: float = 1.0
    unit: str | None = None
    icon: str | None = None
    device_class: str | None = None
    scale: float = 1.0
    extra_mode_key: str | None = None
    extra_mode_writable_value: int = 0
    floor_key: str | None = None
    require_present: bool = True


@dataclass(frozen=True)
class DeclarativeButtonSpec:
    """Declarative button descriptor (e.g. start/pause laundry, find knob)."""

    unique_suffix: str
    name_suffix: str
    overrides: dict[str, Any]
    icon: str | None = None
    require_remote_key: str | None = None


@dataclass(frozen=True)
class DeclarativeLightSpec:
    """Declarative binary on/off light descriptor."""

    field: str
    name_suffix: str
    unique_suffix: str
    on_value: int = 1
    off_value: int = 0
    require_present: bool = True


@dataclass(frozen=True)
class ClimateSpec:
    """Declarative climate descriptor for category 0900 AC / ducted AC."""

    power_field: str
    power_on_value: int
    power_off_value: int
    mode_field: str
    hvac_to_wire: dict[str, int]
    wire_to_hvac: dict[int, str]
    temp_field: str
    temp_scale: float
    min_temp: float
    max_temp: float
    temp_step: float
    current_temp_keys: tuple[str, ...]
    fan_field: str
    fan_to_wire: dict[str, int]
    wire_to_fan: dict[int, str]
    default_hvac_mode: str = "cool"
    fan_payload_overrides: dict[str, dict[str, Any]] = None  # type: ignore[assignment]
    mute_field: str | None = None
    mute_on_value: int = 1
    mute_fan_mode: str | None = None
    command_extra: dict[str, Any] | None = None
    temp_scale_field: str | None = None
    temp_scale_by_value: dict[int, float] | None = None
    temp_step_by_value: dict[int, float] | None = None


@dataclass(frozen=True)
class HumidifierSpec:
    """Declarative humidifier descriptor for category 0840 humidifiers."""

    power_field: str
    power_on_value: int
    power_off_value: int
    mode_field: str
    mode_to_wire: dict[str, int]
    wire_to_mode: dict[int, str]
    manual_mode_value: int | None
    target_humidity_field: str
    humidity_scale: int
    humidity_offset: int
    min_humidity: int
    max_humidity: int
    step: int
    current_humidity_key: str
    invalid_humidity_values: frozenset[int] = frozenset({255, 65535})
