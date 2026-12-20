"""Native in-app diagnostics for Panasonic Smart China.

Home Assistant calls the handlers below whenever the user clicks
"Download diagnostics" on the integration page or on a device page, so
non-technical users never need to install Python or run the standalone
``tools/probe_endpoints.py`` script.

Everything exported here is read-only: the module reuses the account's
existing cloud session (it never re-logs in, so the phone app is never
kicked), issues only status/GET-style requests, and redacts phone
numbers, passwords, session SSIDs, user/family IDs, device tokens, and
real MAC addresses before anything leaves Home Assistant.
"""
from __future__ import annotations

import asyncio
from collections.abc import Iterable
import hashlib
import logging
import re
from typing import Any

from aiohttp import ClientTimeout
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .account import get_account
from .account_data import account_unique_id
from .protocols.double_laundry import DOUBLE_WASHER, DoubleStatusError
from .const import (
    CONF_DEVICES,
    CONF_FAMILY_ID,
    CONF_REAL_FAMILY_ID,
    CONF_SSID,
    CONF_TOKEN,
    CONF_USR_ID,
    DOMAIN,
)
from .protocols.base import CATEGORY_LABELS, extract_device_category
from .tls import psmartcloud_fingerprint

_LOGGER = logging.getLogger(__name__)

URL_GET_DEV = "https://app.psmartcloud.com/App/UsrGetBindDevInfo"
WEB_ROOT = "https://app.psmartcloud.com/ca/cn/"
_PROBE_TIMEOUT_SECONDS = 8

# Sensitive key names (compared after stripping non-alphanumeric chars & lowercasing)
# that must never reach a diagnostics download.
_SENSITIVE_KEY_RE = re.compile(
    r"^(ss?sid|token|devtoken|devicetoken|accesstoken|password|passwd|pwd|"
    r"tel|telid|mobile|phone|usrid|userid|familyid|realfamilyid|deviceid|"
    r"mac|devicemac|sn|serialnum|devicename|devname|username|nickname|"
    r"wifissid|bssid|address|ip|latitude|longitude)$"
)

_DEVICE_ID_RE = re.compile(
    r"\b[0-9a-f]{12}_[0-9a-z]{4}_[0-9a-z.\-]+\b", re.IGNORECASE
)
_HEX_TOKEN_RE = re.compile(r"\b[0-9a-f]{64,128}\b", re.IGNORECASE)
_CHINA_MOBILE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")


def _normalized_key(key: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(key).lower())


def _redact_device_id(device_id: str | None) -> str | None:
    """Keep the category & suffix while hashing the MAC half of a device ID."""
    if not device_id:
        return None
    raw = str(device_id)
    parts = raw.split("_")
    digest = hashlib.sha256(raw.encode()).hexdigest()[:10]
    if len(parts) >= 3:
        return f"<mac:{digest}>_{parts[1]}_{'_'.join(parts[2:])}"
    return f"<redacted:{digest}>"


def _collect_secrets(entry: ConfigEntry, account: Any = None) -> tuple[str, ...]:
    """Collect runtime secret strings (len >= 5) to scrub from free-text fields."""
    raw_values: set[str] = set()
    data = getattr(entry, "data", None) or {}
    for key in (
        CONF_USERNAME,
        CONF_PASSWORD,
        CONF_SSID,
        CONF_USR_ID,
        CONF_FAMILY_ID,
        CONF_REAL_FAMILY_ID,
        CONF_TOKEN,
    ):
        val = data.get(key)
        if isinstance(val, str) and len(val) >= 5:
            raw_values.add(val)

    devices = data.get(CONF_DEVICES)
    if isinstance(devices, dict):
        for record in devices.values():
            if isinstance(record, dict):
                token = record.get(CONF_TOKEN)
                if isinstance(token, str) and len(token) >= 5:
                    raw_values.add(token)

    session = getattr(account, "session", None)
    if session is not None:
        for attr in (
            "username",
            "password",
            "ssid",
            "usr_id",
            "family_id",
            "real_family_id",
        ):
            val = getattr(session, attr, None)
            if isinstance(val, str) and len(val) >= 5:
                raw_values.add(val)

    coordinators = getattr(account, "coordinators", None)
    if isinstance(coordinators, dict):
        for coord in coordinators.values():
            token = getattr(coord, "_token", None)
            if isinstance(token, str) and len(token) >= 5:
                raw_values.add(token)

    return tuple(sorted(raw_values, key=len, reverse=True))


def _redact_string(value: str, secrets: Iterable[str] = ()) -> str:
    """Scrub device IDs, long hex tokens, phone numbers, and known secrets."""
    redacted = _DEVICE_ID_RE.sub(
        lambda match: _redact_device_id(match.group(0)) or "<redacted>",
        value,
    )
    redacted = _HEX_TOKEN_RE.sub("<redacted>", redacted)
    redacted = _CHINA_MOBILE_RE.sub("<redacted>", redacted)
    for secret in secrets:
        if secret and secret in redacted:
            redacted = redacted.replace(secret, "<redacted>")
    return redacted


def _redact_title(entry: ConfigEntry, secrets: Iterable[str] = ()) -> str:
    """Redact username/usrId that account_title() embeds in entry.title."""
    title = str(getattr(entry, "title", "") or "")
    data = getattr(entry, "data", None) or {}
    for key in (CONF_USERNAME, CONF_USR_ID):
        val = data.get(key)
        if isinstance(val, str) and val and val in title:
            title = title.replace(val, "<redacted>")
    return _redact_string(title, secrets)


def _redact_sensitive_keys(value: Any, secrets: Iterable[str] = ()) -> Any:
    """Recursively replace known-identifying fields, secrets, and full device IDs."""
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            if _SENSITIVE_KEY_RE.match(_normalized_key(key)):
                redacted[key] = "<redacted>"
            else:
                redacted[key] = _redact_sensitive_keys(item, secrets)
        return redacted
    if isinstance(value, (list, tuple)):
        return [_redact_sensitive_keys(item, secrets) for item in value]
    if isinstance(value, str):
        return _redact_string(value, secrets)
    return value


def _redact_device_id_keys(value: Any) -> Any:
    """Rebuild nested dicts whose keys look like full Panasonic device IDs."""
    if isinstance(value, dict):
        rebuilt: dict[Any, Any] = {}
        for key, item in value.items():
            if isinstance(key, str) and _DEVICE_ID_RE.fullmatch(key):
                key = _redact_device_id(key)
            rebuilt[key] = _redact_device_id_keys(item)
        return rebuilt
    if isinstance(value, (list, tuple)):
        return [_redact_device_id_keys(item) for item in value]
    return value


def _web_control_page_candidates(
    category: str | None, sub_type_id: str | None
) -> list[str]:
    """Build candidate official web control page paths (read-only)."""
    if not category:
        return []
    candidates: list[str] = []
    if sub_type_id:
        raw = str(sub_type_id)
        for variant in (
            raw,
            raw[3:] if raw.upper().startswith("FV-") else raw,
            raw.replace("-", ""),
        ):
            if variant and f"{category}/{variant}" not in candidates:
                candidates.append(f"{category}/{variant}")
    return candidates


async def probe_web_control_pages(
    hass: HomeAssistant,
    category: str | None,
    sub_type_id: str | None,
) -> list[dict[str, Any]]:
    """Check reachability of the official web control pages for one device.

    Only public page URLs and HTTP status codes are recorded; no account
    cookies are sent, so nothing identifying can leak through this probe.
    """
    candidates = _web_control_page_candidates(category, sub_type_id)
    if not candidates:
        return []
    session = async_get_clientsession(hass)
    timeout = ClientTimeout(total=_PROBE_TIMEOUT_SECONDS)
    ssl_fingerprint = psmartcloud_fingerprint()

    async def _probe(path: str) -> dict[str, Any]:
        url = f"{WEB_ROOT}{path}/index.html"
        try:
            async with session.get(
                url, timeout=timeout, ssl=ssl_fingerprint
            ) as response:
                text = await response.text()
                is_real = (
                    response.status == 200 and "<title>404" not in text.lower()
                )
                return {"url": url, "http_status": response.status, "available": is_real}
        except Exception as err:  # noqa: BLE001 - record transport failures
            return {"url": url, "http_status": 0, "available": False, "error": str(err)}

    return list(await asyncio.gather(*(_probe(path) for path in candidates)))


async def _fetch_cloud_device_list(
    client_session: Any,
    entry: ConfigEntry,
    account: Any = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Fetch every cloud-bound device with the existing session (read-only)."""
    data = getattr(entry, "data", None) or {}
    acct_session = getattr(account, "session", None)
    ssid = getattr(acct_session, "ssid", None) or data.get(CONF_SSID) or ""
    usr_id = getattr(acct_session, "usr_id", None) or data.get(CONF_USR_ID)
    family_id = getattr(acct_session, "family_id", None)
    if family_id is None:
        family_id = data.get(CONF_FAMILY_ID)
    real_family_id = getattr(acct_session, "real_family_id", None)
    if real_family_id is None:
        real_family_id = data.get(CONF_REAL_FAMILY_ID)

    payload = {
        "id": 3,
        "uiVersion": 4.0,
        "params": {
            "realFamilyId": real_family_id,
            "familyId": family_id,
            "usrId": usr_id,
        },
    }
    try:
        async with client_session.post(
            URL_GET_DEV,
            json=payload,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "SmartApp",
                "Cookie": f"SSID={ssid}",
            },
            timeout=ClientTimeout(total=_PROBE_TIMEOUT_SECONDS),
            ssl=psmartcloud_fingerprint(),
        ) as response:
            body = await response.json()
    except Exception as err:  # noqa: BLE001 - diagnostics must never fail setup
        _LOGGER.debug("Diagnostics cloud device-list fetch failed: %s", err)
        return [], str(err)[:200]

    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict) and error.get("code"):
            return [], f"cloud error code {error.get('code')}"
        error_code = body.get("errorCode")
        if error_code not in (None, "", "0", 0):
            return [], f"cloud error code {error_code}"
    results = body.get("results") if isinstance(body, dict) else None
    dev_list = (results or {}).get("devList") if isinstance(results, dict) else None
    return [item for item in (dev_list or []) if isinstance(item, dict)], None


async def _probe_coordinator(
    coordinator: Any, secrets: Iterable[str] = ()
) -> dict[str, Any]:
    """Run a single read-only status-endpoint probe for a coordinator."""
    protocol = getattr(coordinator, "_protocol", None) or {}
    if not protocol.get("get_url"):
        return {"status": "skipped_no_get_url", "field_count": 0}
    if protocol.get("label") == DOUBLE_WASHER:
        try:
            fields = await coordinator._read_double_status()
        except Exception as exc:
            detail = str(exc) if isinstance(exc, DoubleStatusError) else type(exc).__name__
            return {"status": "error", "field_count": 0, "error": detail}
        return {"status": "ok", "field_count": len(fields), "drum_count": 2}
    if protocol.get("status_all_only"):
        try:
            status_all = await coordinator._request_status_all()
        except Exception as err:  # noqa: BLE001
            return {
                "status": "error",
                "error": _redact_string(str(err)[:200], secrets),
            }
        return {
            "status": (
                "ok"
                if isinstance(status_all, dict) and status_all
                else "empty_or_error"
            ),
            "field_count": len(status_all) if isinstance(status_all, dict) else 0,
        }
    try:
        json_data = await coordinator._request_status_endpoint(protocol)
        results = json_data.get("results") if isinstance(json_data, dict) else None
        probe: dict[str, Any] = {
            "status": "ok" if isinstance(results, dict) and results else "empty_or_error",
            "field_count": len(results) if isinstance(results, dict) else 0,
        }
        if isinstance(json_data, dict):
            error_code = json_data.get("errorCode")
            if error_code in (None, ""):
                err_obj = json_data.get("error")
                if isinstance(err_obj, dict):
                    error_code = err_obj.get("code")
            if error_code not in (None, "", "0", 0):
                probe["error_code"] = str(error_code)
        return probe
    except Exception as err:  # noqa: BLE001
        return {
            "status": "error",
            "error": _redact_string(str(err)[:200], secrets),
        }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Bundle account metadata, every bound device, and live read-only probes."""
    try:
        account = get_account(hass, entry)
    except KeyError:
        secrets = _collect_secrets(entry)
        return {
            "integration": {
                "domain": DOMAIN,
                "version": getattr(entry, "version", None),
                "minor_version": getattr(entry, "minor_version", None),
                "title": _redact_title(entry, secrets),
            },
            "error": "account_not_loaded",
        }

    secrets = _collect_secrets(entry, account)
    session = getattr(account, "session", None)
    client_session = async_get_clientsession(hass)
    coordinators = getattr(account, "coordinators", None) or {}

    cloud_devices, cloud_list_error = await _fetch_cloud_device_list(
        client_session, entry, account
    )

    # Deduplicate official web control page probes across all cloud & configured devices.
    web_keys: list[tuple[str | None, str | None]] = []
    seen_web_keys: set[tuple[str | None, str | None]] = set()

    def _register_web_key(cat: str | None, sub: str | None) -> tuple[str | None, str | None]:
        key = (cat, sub)
        if key not in seen_web_keys:
            seen_web_keys.add(key)
            web_keys.append(key)
        return key

    cloud_device_meta: list[tuple[dict[str, Any], tuple[str | None, str | None]]] = []
    for dev in cloud_devices:
        dev_id = dev.get("deviceId") or ""
        raw_params = dev.get("params")
        params: dict[str, Any] = raw_params if isinstance(raw_params, dict) else {}
        status_all = params.get("statusAll")
        category = extract_device_category(dev_id)
        sub_type_id = params.get("devSubTypeId")
        web_key = _register_web_key(category, sub_type_id)
        summary: dict[str, Any] = {
            "device_ref": _redact_device_id(dev_id),
            "category": category,
            "category_label": CATEGORY_LABELS.get(category or ""),
            "dev_sub_type_id": _redact_sensitive_keys(sub_type_id, secrets),
            "configured_in_ha": dev_id in coordinators,
            "status_all_field_count": (
                len(status_all) if isinstance(status_all, dict) else None
            ),
            "status_all_keys": (
                sorted(str(k) for k in status_all.keys())
                if isinstance(status_all, dict)
                else None
            ),
        }
        if isinstance(status_all, dict) and status_all:
            summary["status_all_redacted"] = _redact_sensitive_keys(status_all, secrets)
        cloud_device_meta.append((summary, web_key))

    coord_web_keys: list[tuple[str | None, str | None]] = []
    for coord in coordinators.values():
        coord_web_keys.append(
            _register_web_key(
                getattr(coord, "device_category", None),
                getattr(coord, "_dev_sub_type_id", None),
            )
        )

    probe_results, web_probe_lists = await asyncio.gather(
        asyncio.gather(*(_probe_coordinator(coord, secrets) for coord in coordinators.values())),
        asyncio.gather(*(probe_web_control_pages(hass, cat, sub) for cat, sub in web_keys)),
    )
    web_probe_map = dict(zip(web_keys, web_probe_lists, strict=False))

    cloud_device_summary: list[dict[str, Any]] = []
    for summary, web_key in cloud_device_meta:
        summary["web_control_pages"] = _redact_sensitive_keys(
            web_probe_map.get(web_key, []), secrets
        )
        cloud_device_summary.append(summary)

    device_reports: list[dict[str, Any]] = []
    for coord, probe_result, web_key in zip(
        coordinators.values(), probe_results, coord_web_keys, strict=False
    ):
        snapshot = coord.diagnostics_snapshot()
        scrubbed = _redact_sensitive_keys(snapshot, secrets)
        scrubbed["device_id"] = _redact_device_id(snapshot.get("device_id"))
        scrubbed["live_status_probe"] = _redact_sensitive_keys(probe_result, secrets)
        scrubbed["web_control_pages"] = _redact_sensitive_keys(
            web_probe_map.get(web_key, []), secrets
        )
        device_reports.append(scrubbed)

    entry_data = _redact_device_id_keys(
        _redact_sensitive_keys(dict(entry.data), secrets)
    )
    for drop_key in (
        CONF_USERNAME,
        CONF_PASSWORD,
        CONF_SSID,
        CONF_USR_ID,
        CONF_FAMILY_ID,
        CONF_REAL_FAMILY_ID,
    ):
        entry_data.pop(drop_key, None)

    account_section: dict[str, Any] = {
        "username_set": bool(entry.data.get(CONF_USERNAME)),
        "session_generation": getattr(session, "generation", None),
        "cloud_device_list": cloud_device_summary,
    }
    if cloud_list_error:
        account_section["cloud_device_list_error"] = _redact_string(
            cloud_list_error, secrets
        )

    return {
        "integration": {
            "domain": DOMAIN,
            "version": getattr(entry, "version", None),
            "minor_version": getattr(entry, "minor_version", None),
            "title": _redact_title(entry, secrets),
        },
        "account": _redact_sensitive_keys(account_section, secrets),
        "entry_data_redacted": entry_data,
        "devices": device_reports,
    }


def _device_for_entry(account: Any, device: dr.DeviceEntry) -> Any:
    coordinators = getattr(account, "coordinators", None) or {}
    for _domain, identifier in device.identifiers:
        if _domain == DOMAIN and identifier in coordinators:
            return coordinators[identifier]
    return None


def _is_account_hub_device(entry: ConfigEntry, account: Any, device: dr.DeviceEntry) -> bool:
    data = getattr(entry, "data", None) or {}
    session = getattr(account, "session", None)
    hub_id = account_unique_id(
        data.get(CONF_USERNAME) or getattr(session, "username", None),
        data.get(CONF_USR_ID) or getattr(session, "usr_id", None),
    )
    return (DOMAIN, hub_id) in device.identifiers


async def async_get_device_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry, device: dr.DeviceEntry
) -> dict[str, Any]:
    """Single-device diagnostics bundle for the HA device-page download button."""
    try:
        account = get_account(hass, entry)
    except KeyError:
        return {"error": "account_not_loaded"}

    coordinator = _device_for_entry(account, device)
    if coordinator is None:
        if _is_account_hub_device(entry, account, device):
            return await async_get_config_entry_diagnostics(hass, entry)
        return {"error": "device_not_found"}

    secrets = _collect_secrets(entry, account)
    category = getattr(coordinator, "device_category", None)
    live_probe, web_pages = await asyncio.gather(
        _probe_coordinator(coordinator, secrets),
        probe_web_control_pages(
            hass, category, getattr(coordinator, "_dev_sub_type_id", None)
        ),
    )
    snapshot = coordinator.diagnostics_snapshot()
    scrubbed = _redact_sensitive_keys(snapshot, secrets)
    scrubbed["device_id"] = _redact_device_id(snapshot.get("device_id"))
    scrubbed["raw_status_fields_redacted"] = _redact_sensitive_keys(
        getattr(coordinator, "_last_params", None) or {}, secrets
    )
    scrubbed["live_status_probe"] = _redact_sensitive_keys(live_probe, secrets)
    scrubbed["web_control_pages"] = _redact_sensitive_keys(web_pages, secrets)
    scrubbed["category_label"] = CATEGORY_LABELS.get(category)
    return scrubbed
