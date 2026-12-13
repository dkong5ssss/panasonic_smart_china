"""Generate a redacted multi-category Panasonic Smart China diagnostic report.

Usage:
    PMS_USER='phone' PMS_PASS='password' python tools/probe_endpoints.py --report

The script scans bound devices across all Panasonic Smart China categories
(ERV 0800/0850, purifiers 0810/0830, bathroom heaters 0820, humidifiers 0840,
air conditioners 0900, refrigerators 0100, washers/dryers/knobs 0600/0610/0630,
and unknown categories), probes category-relevant read-only GET endpoints and
public official web control page availability, and redacts all account, session,
token, and device identifiers before writing a report suitable for GitHub issues.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.util
import json
import os
import re
import ssl
import sys
import time
from pathlib import Path
from typing import Any

import aiohttp

REPO_ROOT = Path(__file__).resolve().parents[1]
TLS_PATH = REPO_ROOT / "custom_components" / "panasonic_smart_china" / "tls.py"

_TLS_SPEC = importlib.util.spec_from_file_location("panasonic_tls", TLS_PATH)
if _TLS_SPEC is None or _TLS_SPEC.loader is None:
    raise RuntimeError(f"Unable to load TLS helper from {TLS_PATH}")
_TLS_MODULE = importlib.util.module_from_spec(_TLS_SPEC)
_TLS_SPEC.loader.exec_module(_TLS_MODULE)
psmartcloud_fingerprint = _TLS_MODULE.psmartcloud_fingerprint

BASE_URL = "https://app.psmartcloud.com/App/"
WEB_ROOT = "https://app.psmartcloud.com/ca/cn/"
URL_GET_TOKEN = BASE_URL + "UsrGetToken"
URL_LOGIN = BASE_URL + "UsrLogin"
URL_GET_DEV = BASE_URL + "UsrGetBindDevInfo"

FRESH_AIR_CATEGORIES = {"0800", "0850"}

# (endpoint_name, top_level_identity, use_xtoken, request_id)
CATEGORY_ENDPOINTS: dict[str, tuple[tuple[str, bool, bool, int], ...]] = {
    "0800": (
        ("ADevGetStatusDCERV", False, False, 1),
        ("ADevGetStatusNewDCERV", False, False, 1),
        ("ADevGetStatusMidERV", False, False, 2),
        ("ADevGetStatusSmallERV", False, False, 2),
        ("ADevGetStatusLD6C", False, False, 1),
        ("ADevGetStatusInfoLD5C", True, True, 2),
        ("ADevGetStatusInfoLD5CX", True, True, 2),
        ("ADevGetStatusInfoERV", True, True, 2),
        ("ADevGetStatusInfoFloorPlacedERV", True, True, 2),
    ),
    "0850": (
        ("ADevGetStatusSmallERV", False, False, 2),
        ("ADevGetStatusMidERV", False, False, 2),
        ("ADevGetStatusDCERV", False, False, 1),
    ),
    "0810": (
        ("ADevGetStatusInfoPXP60C", True, True, 100),
        ("ADevGetStatusInfoVXR110C", True, True, 100),
    ),
    "0820": (
        ("ADevGetStatusInfoFV54BA1C", True, True, 100),
    ),
    "0830": (
        ("ADevGetStatusNeedsAP", False, False, 2),
        ("ADevGetStatusJDNeedsAP", False, False, 2),
    ),
    "0840": (
        ("ADevGetStatusHumi", False, False, 1065),
    ),
    "0900": (
        ("ACDevGetStatusInfoAW", True, False, 100),
    ),
    "0100": (
        ("FDevGetStatusInfo", True, False, 1),
    ),
    "0600": (
        ("WDevGetStatusInfoBD158", True, True, 100),
    ),
    "0610": (
        ("WDevGetStatusInfoBD158", True, True, 100),
    ),
    "0630": (
        ("WDevGetKnobStatus", True, True, 100),
    ),
}

# Kept for backward compatibility with tools/get_web_url.py and callers.
GET_ENDPOINTS = tuple(ep[0] for ep in CATEGORY_ENDPOINTS["0800"])

SENSITIVE_KEYS = {
    "deviceid",
    "devid",
    "devicename",
    "devname",
    "deviceuuid",
    "mac",
    "devicemac",
    "sn",
    "devicesn",
    "usrid",
    "userid",
    "ssid",
    "token",
    "password",
    "pwd",
    "tel",
    "mobile",
    "familyid",
    "realfamilyid",
}
DEVICE_ID_RE = re.compile(r"\b[0-9a-f]{12}_\d{4}_[a-z0-9.-]+\b", re.IGNORECASE)


def redact(value: Any) -> Any:
    """Recursively redact account, session, token, and device identifiers."""
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
            result[key] = "<redacted>" if normalized in SENSITIVE_KEYS else redact(item)
        return result
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return DEVICE_ID_RE.sub(redact_device_match, value)
    return value


def redact_device_match(match: re.Match) -> str:
    digest = hashlib.sha256(match.group(0).encode()).hexdigest()[:10]
    return f"<device:{digest}>"


def device_category(device_id: str) -> str | None:
    parts = device_id.split("_")
    return parts[1] if len(parts) >= 2 else None


def device_token(device_id: str) -> str | None:
    parts = device_id.split("_")
    if len(parts) != 3:
        return None
    mac, category, suffix = parts[0].upper(), parts[1].upper(), parts[2]
    inner = hashlib.sha512(
        f"{mac[6:]}_{category}_{mac[:6]}".encode()
    ).hexdigest()
    return hashlib.sha512(f"{inner}_{suffix}".encode()).hexdigest()


def headers(ssid: str | None = None, *, use_xtoken: bool = False) -> dict[str, str]:
    result = {"User-Agent": "SmartApp", "Content-Type": "application/json"}
    if ssid:
        result["Cookie"] = f"SSID={ssid}"
        if use_xtoken:
            result["xtoken"] = f"SSID={ssid}"
    return result


async def post_json(
    session: aiohttp.ClientSession,
    url: str,
    payload: dict[str, Any],
    ssid: str | None = None,
    *,
    use_xtoken: bool = False,
) -> tuple[int, Any]:
    async with session.post(
        url,
        json=payload,
        headers=headers(ssid, use_xtoken=use_xtoken),
        ssl=psmartcloud_fingerprint(),
    ) as response:
        try:
            body = await response.json(content_type=None)
        except Exception:  # noqa: BLE001 - diagnostic report records raw text
            body = {"rawText": (await response.text())[:500]}
        return response.status, body


async def login(
    session: aiohttp.ClientSession,
    username: str,
    password: str,
) -> tuple[str, str, Any, Any]:
    _, token_response = await post_json(
        session,
        URL_GET_TOKEN,
        {"id": 1, "uiVersion": 4.0, "params": {"usrId": username}},
    )
    if not isinstance(token_response, dict) or "results" not in token_response:
        raise RuntimeError(f"GetToken failed: {redact(token_response)}")

    token_start = token_response["results"]["token"]
    pwd_md5 = hashlib.md5(password.encode()).hexdigest().upper()
    inter_md5 = hashlib.md5((pwd_md5 + username).encode()).hexdigest().upper()
    final_token = hashlib.md5((inter_md5 + token_start).encode()).hexdigest().upper()

    _, login_response = await post_json(
        session,
        URL_LOGIN,
        {
            "id": 2,
            "uiVersion": 4.0,
            "params": {
                "telId": "00:00:00:00:00:00",
                "checkFailCount": 0,
                "usrId": username,
                "pwd": final_token,
            },
        },
    )
    if not isinstance(login_response, dict) or "results" not in login_response:
        raise RuntimeError(f"Login failed: {redact(login_response)}")

    results = login_response["results"]
    return (
        str(results["usrId"]),
        str(results["ssId"]),
        results.get("familyId"),
        results.get("realFamilyId"),
    )


async def get_devices(
    session: aiohttp.ClientSession,
    usr_id: str,
    ssid: str,
    family_id: Any,
    real_family_id: Any,
) -> list[dict[str, Any]]:
    _, response = await post_json(
        session,
        URL_GET_DEV,
        {
            "id": 3,
            "uiVersion": 4.0,
            "params": {
                "realFamilyId": real_family_id,
                "familyId": family_id,
                "usrId": usr_id,
            },
        },
        ssid=ssid,
    )
    if not isinstance(response, dict):
        return []
    return list(response.get("results", {}).get("devList", []))


async def probe_endpoint(
    session: aiohttp.ClientSession,
    endpoint: str,
    device_id: str,
    usr_id: str,
    ssid: str,
    token: str,
    *,
    top_level_identity: bool = False,
    use_xtoken: bool = False,
    request_id: int = 1,
) -> dict[str, Any]:
    if top_level_identity:
        payload: dict[str, Any] = {
            "id": request_id,
            "usrId": usr_id,
            "deviceId": device_id,
            "token": token,
        }
    else:
        payload = {
            "id": request_id,
            "uiVersion": 4.0,
            "params": {
                "deviceId": device_id,
                "token": token,
                "usrId": usr_id,
            },
        }
    try:
        status, body = await post_json(
            session,
            BASE_URL + endpoint,
            payload,
            ssid=ssid,
            use_xtoken=use_xtoken,
        )
    except Exception as err:  # noqa: BLE001 - diagnostic report records transport errors
        return {"status": "error", "error": str(err)}

    results = body.get("results") if isinstance(body, dict) else None
    field_count = len(results) if isinstance(results, dict) else 0
    return {
        "httpStatus": status,
        "status": "ok" if field_count else "empty_or_error",
        "fieldCount": field_count,
        "body": redact(body),
    }


async def probe_web_pages(
    session: aiohttp.ClientSession,
    category: str | None,
    subtype: str | None,
) -> list[dict[str, Any]]:
    """Check public official web control page existence without leaking SSID."""
    if not category or not subtype:
        return []
    candidates: list[str] = []
    for raw in (
        subtype,
        subtype[3:] if subtype.upper().startswith("FV-") else subtype,
        subtype.replace("-", ""),
    ):
        if raw and raw not in candidates:
            candidates.append(raw)

    ssl_ctx = ssl.create_default_context()
    ssl_ctx.check_hostname = False
    ssl_ctx.verify_mode = ssl.CERT_NONE
    results = []
    for cand in candidates:
        url = f"{WEB_ROOT}{category}/{cand}/index.html"
        try:
            async with session.get(
                url, ssl=ssl_ctx, timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                text = await resp.text()
                is_real = resp.status == 200 and "<title>404" not in text.lower()
                results.append(
                    {"url": url, "httpStatus": resp.status, "available": is_real}
                )
        except Exception as err:  # noqa: BLE001
            results.append({"url": url, "httpStatus": 0, "available": False, "error": str(err)})
    return results


def select_devices(
    devices: list[dict[str, Any]],
    *,
    category_filter: str | None = None,
    device_index: int | None = None,
) -> list[dict[str, Any]]:
    candidates = devices
    if category_filter:
        candidates = [
            dev
            for dev in devices
            if device_category(str(dev.get("deviceId", ""))) == category_filter
        ]
    if device_index is None:
        return candidates
    if device_index < 1 or device_index > len(candidates):
        raise RuntimeError(
            f"--device-index must be between 1 and {len(candidates)}"
        )
    return [candidates[device_index - 1]]


def device_snapshot(device: dict[str, Any]) -> dict[str, Any]:
    params = device.get("params", {})
    return {
        "category": device_category(str(device.get("deviceId", ""))),
        "model": params.get("deviceMNO"),
        "devSubTypeId": params.get("devSubTypeId"),
        "statusAll": redact(params.get("statusAll") or {}),
    }


def endpoints_for_device(category: str | None, subtype: str | None) -> list[tuple[str, bool, bool, int]]:
    specs = list(CATEGORY_ENDPOINTS.get(category or "", ()))
    if subtype and re.fullmatch(r"[A-Za-z0-9_]+", subtype):
        dyn = (f"ADevGetStatus{subtype}", False, False, 1)
        dyn_info = (f"ADevGetStatusInfo{subtype}", True, True, 100)
        for item in (dyn, dyn_info):
            if item[0] not in {s[0] for s in specs}:
                specs.append(item)
    return specs


async def run(args: argparse.Namespace) -> dict[str, Any]:
    username = os.environ.get("PMS_USER")
    password = os.environ.get("PMS_PASS")
    if not username or not password:
        raise RuntimeError("Please set PMS_USER and PMS_PASS environment variables")

    timeout = aiohttp.ClientTimeout(total=15)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        print("Logging in to Panasonic Smart China...")
        usr_id, ssid, family_id, real_family_id = await login(
            session, username, password
        )
        devices = await get_devices(session, usr_id, ssid, family_id, real_family_id)
        selected = select_devices(
            devices,
            category_filter=args.category,
            device_index=args.device_index,
        )
        print(f"Found {len(devices)} devices; probing {len(selected)} device(s).")

        report: dict[str, Any] = {
            "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "mode": f"category:{args.category}" if args.category else "all_devices",
            "devices": [],
        }
        for index, device in enumerate(selected, 1):
            device_id = str(device.get("deviceId", ""))
            token = device_token(device_id)
            snapshot = device_snapshot(device)
            cat = snapshot.get("category")
            sub = snapshot.get("devSubTypeId")
            print(
                f"[{index}] category={cat or '?'} model={snapshot.get('model') or '?'} "
                f"subtype={sub or '?'}"
            )
            endpoint_results: dict[str, Any] = {}
            if token is None:
                endpoint_results["token"] = {"status": "token_generation_failed"}
            else:
                for ep_name, top_level, use_xtoken, req_id in endpoints_for_device(cat, sub):
                    result = await probe_endpoint(
                        session,
                        ep_name,
                        device_id,
                        usr_id,
                        ssid,
                        token,
                        top_level_identity=top_level,
                        use_xtoken=use_xtoken,
                        request_id=req_id,
                    )
                    endpoint_results[ep_name] = result
                    print(
                        f"  {ep_name}: {result.get('status')}"
                        f" fields={result.get('fieldCount', 0)}"
                    )

            web_pages = await probe_web_pages(session, cat, sub)
            report["devices"].append(
                {**snapshot, "endpoints": endpoint_results, "webControlPages": web_pages}
            )
        return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--report",
        nargs="?",
        const="",
        help="Write a redacted JSON report. Optionally pass an output path.",
    )
    parser.add_argument(
        "--category",
        help="Optional 4-digit category filter (e.g. 0800, 0820, 0900, 0100, 0600).",
    )
    parser.add_argument(
        "--all-devices",
        action="store_true",
        help="Deprecated compatibility flag (all categories are now probed by default).",
    )
    parser.add_argument(
        "--device-index",
        type=int,
        help="Probe only one selected device from the filtered list.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        report = asyncio.run(run(args))
    except Exception as error:  # noqa: BLE001 - CLI boundary
        print(f"Error: {error}", file=sys.stderr)
        return 1

    if args.report is not None:
        path = (
            Path(args.report)
            if args.report
            else Path(f"endpoint_report_{time.strftime('%Y%m%d-%H%M%S')}.json")
        )
        path.write_text(
            json.dumps(redact(report), ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        print(f"Redacted report written to {path}")
    else:
        print(json.dumps(redact(report), ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
