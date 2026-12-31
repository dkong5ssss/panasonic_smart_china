"""Unified Panasonic Smart China multi-appliance protocol registry.

Pure Python stdlib (no Home Assistant imports) so protocol detection,
registration, and payload definitions can be tested standalone.
"""
from __future__ import annotations

from typing import Any

from .ac import (
    RESTRICTED_SPLIT_IDS,
    AC_DUCTED_CLIMATE_SPEC,
    AC_DUCTED_SAFE_CONTROL_KEYS,
    AC_PROTOCOLS,
    AC_SENSOR_KEYS_BY_SUBTYPE,
    AC_SPLIT_CLIMATE_SPEC,
    AC_SPLIT_SAFE_CONTROL_KEYS,
    DEVICE_SUBTYPE_AC_DUCTED_0900,
    DEVICE_SUBTYPE_AC_SPLIT_0900,
)
from .base import (
    API_BASE,
    CATEGORY_AC,
    CATEGORY_AIR_CLEANER,
    CATEGORY_DRYER,
    CATEGORY_ERV,
    CATEGORY_ERV_ALT,
    CATEGORY_FRIDGE,
    CATEGORY_HUMIDIFIER,
    CATEGORY_KNOB,
    CATEGORY_LABELS,
    CATEGORY_PURIFIER,
    CATEGORY_WASHER,
    CATEGORY_YUBA,
    ERV_CATEGORIES,
    SUPPORTED_DEVICE_CATEGORIES,
    VERIFICATION_EXPERIMENTAL,
    VERIFICATION_LIVE,
    VERIFICATION_PROTOCOL,
    ClimateSpec,
    DeclarativeBinarySensorSpec,
    DeclarativeButtonSpec,
    DeclarativeLightSpec,
    DeclarativeNumberSpec,
    DeclarativeSensorSpec,
    DeclarativeSwitchSpec,
    HumidifierSpec,
    extract_device_category,
)
from . import double_laundry
from .erv import *  # noqa: F401, F403
from .erv import (
    DEVICE_SUBTYPE_AUTO,
    DEVICE_SUBTYPE_LD5C_X,
    ERV_PROTOCOL_SIGNATURES,
    ERV_PROTOCOLS,
    ERV_SENSOR_INVALID_VALUES,
    ERV_SENSOR_KEYS_BY_SUBTYPE,
    SUPPORTED_ERV_DEVICE_HINTS,
)
from .fridge import (
    DEVICE_SUBTYPE_FRIDGE_0100,
    DEVICE_SUBTYPE_FRIDGE_11,
    FRIDGE_PROTOCOLS,
    FRIDGE_SAFE_CONTROL_KEYS,
    FRIDGE_SCB1_EXTRA_MODES,
    FRIDGE_SENSOR_KEYS_BY_SUBTYPE,
)
from .humidifier import (
    DEVICE_SUBTYPE_HUMIDIFIER_0840,
    HUMIDIFIER_0840_GEAR_OPTIONS,
    HUMIDIFIER_0840_MODES,
    HUMIDIFIER_0840_SPEC,
    HUMIDIFIER_PROTOCOLS,
    HUMIDIFIER_SENSOR_KEYS_BY_SUBTYPE,
)
from .laundry import (
    DEVICE_SUBTYPE_DRYER_0610,
    DEVICE_SUBTYPE_KNOB_0630,
    DEVICE_SUBTYPE_WASHER_0600,
    DRY_MODE_MAP,
    DRY_STYLE_MAP,
    DRY_TEMP_MAP,
    LAUNDRY_PROGRAMS,
    LAUNDRY_PROTOCOLS,
    LAUNDRY_RUN_STAGE,
    LAUNDRY_RUN_STATUS,
    LAUNDRY_SENSOR_KEYS_BY_SUBTYPE,
    LAUNDRY_STATUS_TO_SET_MAP,
    PARAMS_DRYER_TEMPLATE,
    PARAMS_WASHER_TEMPLATE,
)
from .purifier import (
    DEVICE_SUBTYPE_AIR_CLEANER_0830,
    DEVICE_SUBTYPE_PURIFIER_PXP60C,
    DEVICE_SUBTYPE_PURIFIER_VXR110C,
    PURIFIER_PROTOCOLS,
    PURIFIER_SENSOR_KEYS_BY_SUBTYPE,
    PXP60C_SET_DEFAULT_PARAMS,
    VXR110C_RUN_MODE_TO_OPTION,
    VXR110C_SET_DEFAULT_PARAMS,
)
from .yuba import (
    DEFAULT_YUBA_PARAMS,
    DEVICE_SUBTYPE_YUBA,
    DEVICE_SUBTYPE_YUBA_54BA1C,
    DEVICE_SUBTYPE_YUBA_54BDT1C,
    DEVICE_SUBTYPE_YUBA_JDBQVL2,
    DEVICE_SUBTYPE_YUBA_TB30KL1,
    RUN_MODE_COOL_DRY,
    RUN_MODE_EXAIR,
    RUN_MODE_HEAT,
    RUN_MODE_HEAT_DRY,
    RUN_MODE_NANOE,
    RUN_MODE_STANDBY,
    YUBA_54BA1C_OPTION_TO_RUN_MODE,
    YUBA_54BA1C_RUN_MODE_TO_OPTION,
    YUBA_54BA1C_SET_DEFAULT_PARAMS,
    YUBA_ALARM_STATUS_MAP,
    YUBA_CONTROL_BEAN_KEYS,
    YUBA_DEVICE_CATEGORY,
    YUBA_EXTRA_SELECTS,
    YUBA_JDBQVL2_EXTRA_SELECTS,
    YUBA_JDBQVL2_LIGHT_MODE_OPTIONS,
    YUBA_JDBQVL2_MODE_ALLOWED_TIME_SETS,
    YUBA_JDBQVL2_OPTION_TO_RUN_MODE,
    YUBA_JDBQVL2_RUN_MODE_REMEMBERED_FIELDS,
    YUBA_JDBQVL2_RUN_MODE_TO_OPTION,
    YUBA_JDBQVL2_SAFE_CONTROL_KEYS,
    YUBA_LEFT_TIME_CONTINUOUS,
    YUBA_MODE_ALLOWED_TIME_SETS,
    YUBA_OPTION_TO_RUN_MODE,
    YUBA_PROTOCOLS,
    YUBA_RUN_MODE_TO_OPTION,
    YUBA_SAFE_CONTROL_KEYS,
    YUBA_SENSOR_KEYS_BY_SUBTYPE,
    YUBA_SET_DEFAULT_PARAMS,
    YUBA_SET_FIELD_NAME_MAP,
    YUBA_SIGNATURE_KEYS,
    YUBA_STATUS_ALL_FIELD_MAP,
    YUBA_TIME_CONTINUOUS,
    YUBA_TIME_CONTINUOUS_TEXT,
    YUBA_TIME_SET_OPTIONS,
)

# Sentinel subtype for devices belonging to a Panasonic category that does not
# have a protocol adapter yet (prevents unsafe fallback to SmallERV).
DEVICE_SUBTYPE_UNSUPPORTED = "UNSUPPORTED"

# Unified registry across all supported Panasonic Smart China appliances.
# Category buckets ensure ERV probing only touches ERV protocols and never
# misroutes other categories.
SUPPORTED_PROTOCOLS: dict[str, dict[str, Any]] = {
    **YUBA_PROTOCOLS,
    **PURIFIER_PROTOCOLS,
    **HUMIDIFIER_PROTOCOLS,
    **AC_PROTOCOLS,
    **FRIDGE_PROTOCOLS,
    **LAUNDRY_PROTOCOLS,
    double_laundry.DOUBLE_WASHER: double_laundry.PROTOCOL,
    **ERV_PROTOCOLS,
}

# Backward-compatibility alias kept for existing tests and imports.
SUPPORTED_ERV_SUBTYPES = SUPPORTED_PROTOCOLS

PROTOCOL_SIGNATURES: dict[str, Any] = {
    DEVICE_SUBTYPE_YUBA: YUBA_SIGNATURE_KEYS,
    **{
        subtype: proto["signature_keys"]
        for subtype, proto in (
            *PURIFIER_PROTOCOLS.items(),
            *HUMIDIFIER_PROTOCOLS.items(),
            *AC_PROTOCOLS.items(),
            *FRIDGE_PROTOCOLS.items(),
            *LAUNDRY_PROTOCOLS.items(),
        )
        if proto.get("signature_keys")
    },
    **ERV_PROTOCOL_SIGNATURES,
}

SENSOR_KEYS_BY_SUBTYPE: dict[str, tuple[str, ...]] = {
    **ERV_SENSOR_KEYS_BY_SUBTYPE,
    **YUBA_SENSOR_KEYS_BY_SUBTYPE,
    **PURIFIER_SENSOR_KEYS_BY_SUBTYPE,
    **HUMIDIFIER_SENSOR_KEYS_BY_SUBTYPE,
    **AC_SENSOR_KEYS_BY_SUBTYPE,
    **FRIDGE_SENSOR_KEYS_BY_SUBTYPE,
    **LAUNDRY_SENSOR_KEYS_BY_SUBTYPE,
    double_laundry.DOUBLE_WASHER: (),
}

SENSOR_INVALID_VALUES = dict(ERV_SENSOR_INVALID_VALUES)

# Default protocol per non-ERV category when devSubTypeId is not pinned to a
# specialized variant (e.g. category 0100 defaults to FDevGetStatusInfo,
# category 0900 defaults to ducted AC unless AirconCommon is detected).
CATEGORY_DEFAULT_SUBTYPE: dict[str, str] = {
    CATEGORY_FRIDGE: DEVICE_SUBTYPE_FRIDGE_0100,
    CATEGORY_WASHER: DEVICE_SUBTYPE_WASHER_0600,
    CATEGORY_DRYER: DEVICE_SUBTYPE_DRYER_0610,
    CATEGORY_KNOB: DEVICE_SUBTYPE_KNOB_0630,
    CATEGORY_AIR_CLEANER: DEVICE_SUBTYPE_AIR_CLEANER_0830,
    CATEGORY_HUMIDIFIER: DEVICE_SUBTYPE_HUMIDIFIER_0840,
    CATEGORY_AC: DEVICE_SUBTYPE_AC_DUCTED_0900,
}

# Explicit devSubTypeId prefix -> subtype map for non-ERV pinned models
# (checked in declaration order inside the matching category bucket).
NON_ERV_PREFIX_MAP: tuple[tuple[str, str, str], ...] = (
    (CATEGORY_YUBA, "FV-TB30KL1", DEVICE_SUBTYPE_YUBA_TB30KL1),
    (CATEGORY_YUBA, "TB30KL1", DEVICE_SUBTYPE_YUBA_TB30KL1),
    (CATEGORY_YUBA, "FV-54BA1C", DEVICE_SUBTYPE_YUBA_54BA1C),
    (CATEGORY_YUBA, "54BA1C", DEVICE_SUBTYPE_YUBA_54BA1C),
    (CATEGORY_YUBA, "FV-JDBQVL2", DEVICE_SUBTYPE_YUBA_JDBQVL2),
    (CATEGORY_YUBA, "JDBQVL2", DEVICE_SUBTYPE_YUBA_JDBQVL2),
    (CATEGORY_YUBA, "FV-RB20VL1", DEVICE_SUBTYPE_YUBA),
    (CATEGORY_YUBA, "RB20VL1", DEVICE_SUBTYPE_YUBA),
    (CATEGORY_YUBA, "FV-RB20VD1", DEVICE_SUBTYPE_YUBA),
    (CATEGORY_YUBA, "RB20VD1", DEVICE_SUBTYPE_YUBA),
    (CATEGORY_PURIFIER, "F-VXR110C", DEVICE_SUBTYPE_PURIFIER_VXR110C),
    (CATEGORY_PURIFIER, "VXR110C", DEVICE_SUBTYPE_PURIFIER_VXR110C),
    (CATEGORY_PURIFIER, "F-113C8VX", DEVICE_SUBTYPE_PURIFIER_VXR110C),
    (CATEGORY_PURIFIER, "113C8VX", DEVICE_SUBTYPE_PURIFIER_VXR110C),
    (CATEGORY_PURIFIER, "F-PXP60C", DEVICE_SUBTYPE_PURIFIER_PXP60C),
    (CATEGORY_PURIFIER, "PXP60C", DEVICE_SUBTYPE_PURIFIER_PXP60C),
    (CATEGORY_PURIFIER, "F-63C8PX", DEVICE_SUBTYPE_PURIFIER_PXP60C),
    (CATEGORY_PURIFIER, "63C8PX", DEVICE_SUBTYPE_PURIFIER_PXP60C),
    (CATEGORY_AC, "AIRCONCOMMON", DEVICE_SUBTYPE_AC_SPLIT_0900),
    (CATEGORY_HUMIDIFIER, "FE-Z16C", DEVICE_SUBTYPE_HUMIDIFIER_0840),
)


def protocols_for_category(category: str | None) -> list[str]:
    """Return all registered subtype keys eligible for ``category``."""
    if not category:
        return list(SUPPORTED_PROTOCOLS.keys())
    return [
        subtype
        for subtype, proto in SUPPORTED_PROTOCOLS.items()
        if category in proto.get("categories", ())
    ]


def _match_erv_hint(value: str) -> str | None:
    """Match an ERV subtype hint prefix (longest first), including LD5C-X."""
    upper = value.upper()
    if upper.startswith(("LD5C-X", "LD5CX")):
        return DEVICE_SUBTYPE_LD5C_X
    for hint in sorted(SUPPORTED_ERV_DEVICE_HINTS, key=len, reverse=True):
        if upper.startswith(hint):
            return hint
    return None


def _match_signature_in_bucket(
    info: dict[str, Any],
    allowed_subtypes: set[str] | None,
) -> str | None:
    """Match raw statusAll / info keys against PROTOCOL_SIGNATURES."""
    candidate_dicts = [info]
    status_all = info.get("statusAll")
    if isinstance(status_all, dict):
        candidate_dicts.append(status_all)

    best_subtype: str | None = None
    best_score = 0
    sub_type_id = str(info.get("devSubTypeId", "")).upper()

    for subtype, signature_keys in PROTOCOL_SIGNATURES.items():
        if allowed_subtypes is not None and subtype not in allowed_subtypes:
            continue
        protocol = SUPPORTED_PROTOCOLS.get(subtype, {})
        prefixes = protocol.get("dev_sub_type_prefixes")
        if prefixes and not any(sub_type_id.startswith(prefix) for prefix in prefixes):
            continue
        score = max(
            sum(1 for key in signature_keys if key in candidate)
            for candidate in candidate_dicts
        )
        if score > best_score:
            best_subtype = subtype
            best_score = score

    return best_subtype if best_score >= 2 else None


def detect_device_subtype(device_id: str, info: dict[str, Any] | None) -> str:
    """Three-tier data-driven device protocol inference:
      1. Category bucket from ``device_id`` (``<MAC>_<CATEGORY>_<SUFFIX>``).
      2. Authoritative ``devSubTypeId`` prefix within that category.
      3. Raw ``statusAll`` / metadata signature scoring within that category.
      4. Category default (for single-family categories like 0100/0600/0610/
         0630/0840/0900) or ``AUTO`` (for unknown ERV models) or
         ``UNSUPPORTED`` (for categories without any adapter yet).
    """
    category = extract_device_category(device_id)
    if category is not None and category not in SUPPORTED_DEVICE_CATEGORIES:
        return DEVICE_SUBTYPE_UNSUPPORTED

    allowed_subtypes = set(protocols_for_category(category)) if category else None
    sub_type_id = str((info or {}).get("devSubTypeId") or "").strip().upper()

    if category == CATEGORY_YUBA and sub_type_id in ("54BDT1C", "FV-54BDT1C"):
        return DEVICE_SUBTYPE_YUBA_54BDT1C
    if category == CATEGORY_AC and sub_type_id in RESTRICTED_SPLIT_IDS:
        return DEVICE_SUBTYPE_AC_SPLIT_0900
    if category == CATEGORY_FRIDGE and sub_type_id == "FRIDGE-11":
        return DEVICE_SUBTYPE_FRIDGE_11

    # Numeric laundry IDs are exact: 400 must not route to 40.
    if double_laundry.matches(category, sub_type_id):
        return double_laundry.DOUBLE_WASHER

    # Tier 1: Explicit non-ERV devSubTypeId prefix match inside the category.
    if category is not None and category not in ERV_CATEGORIES and sub_type_id:
        for cat, prefix, subtype in NON_ERV_PREFIX_MAP:
            if cat == category and sub_type_id.startswith(prefix):
                return subtype

    # Tier 1b: ERV devSubTypeId prefix match (only for ERV or uncategorized IDs).
    if (category is None or category in ERV_CATEGORIES) and sub_type_id:
        matched_erv = _match_erv_hint(sub_type_id)
        if matched_erv:
            return matched_erv

    # Tier 2: Signature scoring restricted to the category bucket.
    if info:
        matched_sig = _match_signature_in_bucket(info, allowed_subtypes)
        if matched_sig:
            return matched_sig

    # Tier 3: Legacy fallback checking device_id text for ERV hints.
    if category is None or category in ERV_CATEGORIES:
        matched_from_id = _match_erv_hint(str(device_id))
        if matched_from_id:
            return matched_from_id

    # Tier 4: Category default (e.g. 0100 fridge, 0600 washer, 0900 ducted AC).
    if category in CATEGORY_DEFAULT_SUBTYPE:
        default_subtype = CATEGORY_DEFAULT_SUBTYPE[category]
        proto = SUPPORTED_PROTOCOLS[default_subtype]
        prefixes = proto.get("dev_sub_type_prefixes")
        # When a protocol declares prefixes and devSubTypeId is known,
        # require a matching prefix before applying the category default.
        if not prefixes or not sub_type_id or any(
            sub_type_id.startswith(p) for p in prefixes
        ):
            return default_subtype

    if category is None or category in ERV_CATEGORIES:
        return DEVICE_SUBTYPE_AUTO

    # Category 0810/0820 without a matched subtype falls back to AUTO so
    # runtime probe (within that category bucket) can still inspect it.
    return DEVICE_SUBTYPE_AUTO


def is_protocol_verified(subtype: str) -> bool:
    """Return True when the subtype has live-device verification."""
    return SUPPORTED_PROTOCOLS.get(subtype, {}).get("verification") == VERIFICATION_LIVE
