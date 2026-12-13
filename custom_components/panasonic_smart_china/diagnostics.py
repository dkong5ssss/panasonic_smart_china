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
import hashlib
import logging
import re
from typing import Any

from aiohttp import ClientTimeout
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .account import get_account
from .const import DOMAIN
from .protocols.base import CATEGORY_LABELS, extract_device_category

_LOGGER = logging.getLogger(__name__)

URL_GET_DEV = "https://app.psmartcloud.com/App/UsrGetBindDevInfo"
WEB_ROOT = "https://app.psmartcloud.com/ca/cn/"
_PROBE_TIMEOUT_SECONDS = 8

# Sensitive key names that must never reach a diagnostics download.
_SENSITIVE_KEY_RE = re.compile(
    r"^(ss?sid|token|password|passwd|pwd|tel|mobile|phone|usr_?id|user_?id|"
    r"family_?id|real_?family_?id|device_?id|mac|device_?mac|sn|serial_?num|"
    r"device_?name|username)$"
)


def _normalized_key(key: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(key).lower())


_DEVICE_ID_RE = re.compile(
    r"\b[0-9a-f]{12}_[0-9a-z]{4}_[0-9a-z.\-]+\b", re.IGNORECASE
)


def _redact_sensitive_keys(value: Any) -> Any:
    """Recursively replace known-identifying fields and full device IDs."""
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            if _SENSITIVE_KEY_RE.match(_normalized_key(key)):
                redacted[key] = "<redacted>"
            else:
                redacted[key] = _redact_sensitive_keys(item)
        return redacted
    if isinstance(value, (list, tuple)):
        return [_redact_sensitive_keys(item) for item in value]
    if isinstance(value, str):
        value = _DEVICE_ID_RE.sub(_redact_device_id, value)
    return value


def _redact_device_id(device_id: str | None) -> str | None:
    """Keep the category segment while hashing the MAC half of a device ID."""
    if not device_id:
        return None
    parts = str(device_id).split("_")
    if len(parts) >= 3:
        digest = hashlib.sha256(str(device_id).encode()).hexdigest()[:10]
        return f"<mac:{digest}>_{parts[1]}_{parts[2]}"
    return f"<redacted:{hashlib.sha256(str(device_id).encode()).hexdigest()[:10]}>"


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

    async def _probe(path: str) -> dict[str, Any]:
        url = f"{WEB_ROOT}{path}/index.html"
        try:
            async with session.get(url, timeout=timeout) as response:
                text = await response.text()
                is_real = (
                    response.status == 200 and "<title>404" not in text.lower()
                )
                return {"url": url, "http_status": response.status, "available": is_real}
        except Exception as err:  # noqa: BLE001 - record transport failures
            return {"url": url, "http_status": 0, "available": False, "error": str(err)}

    return await asyncio.gather(*(_probe(path) for path in candidates))


async def _fetch_cloud_device_list(session: Any, entry: ConfigEntry) -> list[dict[str, Any]]:
    """Fetch every cloud-bound device with the existing session (read-only)."""
    data = entry.data
    payload = {
        "id": 3,
        "uiVersion": 4.0,
        "params": {
            "realFamilyId": data.get("realFamilyId"),
            "familyId": data.get("familyId"),
            "usrId": data.get("usrId"),
        },
    }
    try:
        async with session.post(
            URL_GET_DEV,
            json=payload,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "SmartApp",
                "Cookie": f"SSID={data.get('SSID') or ''}",
            },
            timeout=ClientTimeout(total=_PROBE_TIMEOUT_SECONDS),
        ) as response:
            body = await response.json()
    except Exception as err:  # noqa: BLE001 - diagnostics must never fail setup
        _LOGGER.debug("Diagnostics cloud device-list fetch failed: %s", err)
        return []
    results = body.get("results") if isinstance(body, dict) else None
    dev_list = (results or {}).get("devList") if isinstance(results, dict) else None
    return [item for item in (dev_list or []) if isinstance(item, dict)]


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Bundle account metadata, every bound device, and live read-only probes."""
    account = get_account(hass, entry)
    session = account.session
    client_session = async_get_clientsession(hass)

    cloud_devices = await _fetch_cloud_device_list(client_session, entry)
    cloud_device_summary = []
    for dev in cloud_devices:
        dev_id = dev.get("deviceId") or ""
        params = dev.get("params") if isinstance(dev.get("params"), dict) else {}
        status_all = params.get("statusAll")
        cloud_device_summary.append(
            {
                "device_ref": _redact_device_id(dev_id),
                "category": extract_device_category(dev_id),
                "dev_sub_type_id": _redact_sensitive_keys(params.get("devSubTypeId")),
                "status_all_field_count": (
                    len(status_all) if isinstance(status_all, dict) else None
                ),
            }
        )

    coordinators = account.coordinators
    device_reports = [coordinator.diagnostics_snapshot() for coordinator in coordinators.values()]

    # Live read-only cloud status probe (status endpoint only, never a SET).
    async def _probe_coordinator(coordinator: Any) -> dict[str, Any]:
        try:
            json_data = await coordinator._request_status_endpoint(coordinator._protocol)
            results = json_data.get("results") if isinstance(json_data, dict) else None
            return {
                "status": "ok" if isinstance(results, dict) and results else "empty_or_error",
                "field_count": len(results) if isinstance(results, dict) else 0,
            }
        except Exception as err:  # noqa: BLE001
            return {"status": "error", "error": str(err)[:200]}

    probe_results = await asyncio.gather(
        *(_probe_coordinator(coord) for coord in coordinators.values())
    )
    for report, result in zip(device_reports, probe_results, strict=False):
        report["live_status_probe"] = result

    # Device reports carry raw device IDs; scrub every string value, keeping
    # the device reference in its hashed "<mac:...>_<category>_<suffix>" form.
    scrubbed_reports: list[dict[str, Any]] = []
    for report in device_reports:
        scrubbed = _redact_sensitive_keys(report)
        scrubbed["device_id"] = _redact_device_id(report.get("device_id"))
        scrubbed_reports.append(scrubbed)
    device_reports = scrubbed_reports

    # Reachability of the official web control pages for each device.
    web_probes = await asyncio.gather(
        *(
            probe_web_control_pages(
                hass,
                coordinator.device_category,
                coordinator._dev_sub_type_id,
            )
            for coordinator in coordinators.values()
        )
    )
    for report, pages in zip(device_reports, web_probes, strict=False):
        report["web_control_pages"] = pages

    entry_data = _redact_device_id_keys(_redact_sensitive_keys(dict(entry.data)))
    entry_data.pop("password", None)  # never export the account password
    entry_data.pop("SSID", None)
    entry_data.pop("usrId", None)
    entry_data.pop("familyId", None)
    entry_data.pop("realFamilyId", None)

    return {
        "integration": {
            "domain": DOMAIN,
            "version": entry.version,
            "minor_version": entry.minor_version,
            "title": entry.title,
        },
        "account": _redact_sensitive_keys(
            {
                "username_set": bool(entry.data.get("username")),
                "session_generation": session.generation,
                "cloud_device_list": cloud_device_summary,
            }
        ),
        "entry_data_redacted": entry_data,
        "devices": device_reports,
    }


def _device_for_entry(hass: HomeAssistant, entry: ConfigEntry, device: dr.DeviceEntry) -> Any:
    coordinators = get_account(hass, entry).coordinators
    for _domain, identifier in device.identifiers:
        if _domain == DOMAIN and identifier in coordinators:
            return coordinators[identifier]
    return None


async def async_get_device_info_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry, device: dr.DeviceEntry
) -> dict[str, Any]:
    """Single-device diagnostics bundle for the device-page download button."""
    coordinator = _device_for_entry(hass, entry, device)
    if coordinator is None:
        return {}
    category = coordinator.device_category
    web_pages = await probe_web_control_pages(hass, category, coordinator._dev_sub_type_id)
    snapshot = coordinator.diagnostics_snapshot()
    scrubbed = _redact_sensitive_keys(snapshot)
    scrubbed["device_id"] = _redact_device_id(snapshot.get("device_id"))
    scrubbed["raw_status_fields_redacted"] = _redact_sensitive_keys(
        coordinator._last_params or {}
    )
    scrubbed["web_control_pages"] = web_pages
    scrubbed["category_label"] = CATEGORY_LABELS.get(category)
    return scrubbed
