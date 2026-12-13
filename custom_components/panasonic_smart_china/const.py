"""Core constants for Panasonic Smart China Home Assistant integration.

All category-specific protocol definitions live under ``protocols/`` and are
re-exported here so existing imports and regression tests remain compatible.
"""
from __future__ import annotations

DOMAIN = "panasonic_smart_china"

CONF_USR_ID = "usrId"
CONF_DEVICE_ID = "deviceId"
CONF_TOKEN = "token"
CONF_SSID = "SSID"
CONF_DEVICE_SUBTYPE = "device_subtype"
CONF_DEV_SUB_TYPE_ID = "devSubTypeId"
CONF_DEVICE_TOKEN_OVERRIDE = "device_token_override"
CONF_FAMILY_ID = "familyId"
CONF_REAL_FAMILY_ID = "realFamilyId"
CONF_DEVICES = "devices"
CONF_DEVICE_NAME = "device_name"

# One config entry per Panasonic account (v1.8.0+).
ACCOUNT_UNIQUE_ID_PREFIX = "panasonic_account_"

# Cloud auth failures that mean the SSID/session was kicked or expired.
AUTH_ERROR_CODES = frozenset({"4102", "3003", "3004"})

# Minimum seconds between silent re-logins triggered by runtime self-healing.
# Re-login kicks the previous cloud session (e.g. the phone app), so it must
# stay rare. One login refreshes the shared account session for every device.
RELOGIN_COOLDOWN_SECONDS = 300

# Re-export unified multi-appliance protocol registry & constants.
from .protocols import *  # noqa: E402, F401, F403
