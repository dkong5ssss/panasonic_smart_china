"""Pure-Python tests for the in-app diagnostics module.

Verifies redaction (no phone/password/SSID/token/MAC leaks), the read-only
cloud device-list fetch, and the per-device bundle, all without a real
Panasonic account or Home Assistant install:
    python3 -m unittest tests/test_diagnostics.py -v
"""
from __future__ import annotations

import asyncio
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PKG_DIR = ROOT / "custom_components" / "panasonic_smart_china"


def _install_ha_stubs() -> None:
    """Register minimal HA/aiohttp stand-ins so diagnostics.py can import."""
    def module(name: str, **attrs) -> types.ModuleType:
        mod = types.ModuleType(name)
        for key, value in attrs.items():
            setattr(mod, key, value)
        sys.modules[name] = mod
        return mod

    if "homeassistant" in sys.modules:
        return

    module("homeassistant")
    module("aiohttp")
    sys.modules["aiohttp"].ClientTimeout = types.SimpleNamespace

    class _HomeAssistant:
        pass

    ha_core = module("homeassistant.core", HomeAssistant=_HomeAssistant)
    ha_ce = module(
        "homeassistant.config_entries",
        ConfigEntry=type("ConfigEntry", (), {}),
    )
    ha_helpers = module("homeassistant.helpers")
    ha_dr = module("homeassistant.helpers.device_registry")
    ha_aiohttp = module("homeassistant.helpers.aiohttp_client")
    ha_helpers.device_registry = ha_dr
    ha_helpers.aiohttp_client = ha_aiohttp
    ha = sys.modules["homeassistant"]
    ha.core = ha_core
    ha.config_entries = ha_ce
    ha.helpers = ha_helpers
    ha_const = module(
        "homeassistant.const",
        CONF_PASSWORD="password",
        CONF_USERNAME="username",
    )
    ha.const = ha_const

    class _FakeClientSession:
        def get(self, *args, **kwargs):
            raise AssertionError("web probes must not be called in this test")

    ha_aiohttp.async_get_clientsession = lambda hass: _FakeClientSession()
    return


def _load(name: str):
    from tests.test_account_data import _load_package_module

    return _load_package_module(name, f"{name}.py")


class _FakeCoordinator:
    """Just enough of PanasonicDeviceCoordinator for the diagnostics handlers."""

    def __init__(self, device_id: str, protocol: dict | None = None) -> None:
        self.device_id = device_id
        self.device_name = "测试设备"
        self.device_category = device_id.split("_")[1]
        self._dev_sub_type_id = "RB20VL1"
        self._protocol = protocol or {
            "categories": ("0820",),
            "verification": "protocol_verified",
            "get_url": "https://app.psmartcloud.com/App/ADevGetStatusInfoFV54BA1C",
            "set_url": "https://app.psmartcloud.com/App/ADevSetStatusInfoFV54BA1C",
        }
        self._last_params = {
            "deviceId": device_id,
            "token": "SECRET-TOKEN",
            "usrId": "SECRET-USER",
            "lightSet": 0,
            "runM": 37,
        }
        self.last_status_ok = None
        self.last_status_error = None
        self.last_command_ok = None
        self.last_command_error = "cloud error code 4102: {'errorCode': '4102'}"

    @property
    def ha_device_info(self) -> dict:
        return {"identifiers": {("panasonic_smart_china", self.device_id)}}

    def diagnostics_snapshot(self) -> dict:
        return {
            "device_id": self.device_id,
            "device_name": self.device_name,
            "device_category": self.device_category,
            "dev_sub_type_id": self._dev_sub_type_id,
            "protocol": "YUBA",
            "verification": self._protocol.get("verification"),
            "verification_label": "协议已验证·待实机确认",
            "status_get_url": self._protocol["get_url"],
            "status_set_url": self._protocol["set_url"],
            "raw_status_field_count": len(self._last_params),
        }

    async def _request_status_endpoint(self, protocol: dict):
        return {"results": {"lightSet": 0, "runM": 37}}


def _run(coro):
    return asyncio.run(coro)


class DiagnosticsRedactionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _install_ha_stubs()
        cls.diagnostics = _load("diagnostics")

    def test_sensitive_keys_are_redacted_recursively(self) -> None:
        module = self.diagnostics
        payload = {
            "SSID": "abc",
            "usrId": "u1",
            "realFamilyId": "f1",
            "familyId": "f2",
            "password": "hunter2",
            "tel": "13800000000",
            "mobile": "13900000000",
            "token": "tok",
            "deviceId": "AABBCCDDEEFF_0800_1",
            "nested": {"SSID": "abc", "devSubTypeId": "RB20VL1"},
        }
        redacted = module._redact_sensitive_keys(payload)
        for key in (
            "SSID",
            "usrId",
            "realFamilyId",
            "familyId",
            "password",
            "tel",
            "mobile",
            "token",
            "deviceId",
        ):
            self.assertEqual(redacted[key], "<redacted>", key)
        # Model codes stay visible so maintainers can identify the appliance.
        self.assertEqual(redacted["nested"]["devSubTypeId"], "RB20VL1")

    def test_full_device_ids_are_hashed_in_strings_and_keys(self) -> None:
        module = self.diagnostics
        device_id = "AABBCCDDEEFF_0820_Aircle-05-15"
        text = f"device {device_id} here"
        redacted_text = module._redact_sensitive_keys(text)
        self.assertIn("<mac:", redacted_text)
        self.assertNotIn("AABBCCDDEEFF", redacted_text)

        nested = {"devices": {device_id: {"token": "tok", "device_name": "n"}}}
        redacted = module._redact_device_id_keys(module._redact_sensitive_keys(nested))
        self.assertNotIn(device_id, redacted["devices"])
        keys = list(redacted["devices"].keys())
        self.assertEqual(len(keys), 1)
        self.assertTrue(keys[0].startswith("<mac:"))
        self.assertTrue(keys[0].endswith("_0820_Aircle-05-15"))
        self.assertEqual(redacted["devices"][keys[0]]["token"], "<redacted>")

    def test_redacted_device_id_preserves_case_sensitive_suffix(self) -> None:
        module = self.diagnostics
        redacted = module._redact_device_id("AABBCCDDEEFF_0100_Fridge-42")
        self.assertNotIn("AABBCCDDEEFF", redacted)
        self.assertTrue(redacted.startswith("<mac:"))
        self.assertTrue(redacted.endswith("_0100_Fridge-42"))


class DiagnosticsHandlerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _install_ha_stubs()
        cls.diagnostics = _load("diagnostics")
        cls.const = _load("const")

    def _fake_session(self, dev_list: list[dict]) -> object:
        class _Response:
            def __init__(self, body: dict) -> None:
                self._body = body

            async def json(self) -> dict:
                return self._body

        class _PostContext:
            def __init__(self, response: _Response) -> None:
                self._response = response

            async def __aenter__(self) -> _Response:
                return self._response

            async def __aexit__(self, *exc_info) -> bool:
                return False

        class _Session:
            def post(self, url, json=None, headers=None, timeout=None):
                self.last_post = {"url": url, "json": json, "headers": headers}
                return _PostContext(_Response({"results": {"devList": dev_list}}))

        return _Session()

    def test_config_entry_diagnostics_bundle_is_read_only_and_redacted(self) -> None:
        module = self.diagnostics
        device_id = "AABBCCDDEEFF_0820_Aircle-05-15"
        coordinator = _FakeCoordinator(device_id)
        entry = types.SimpleNamespace(
            data={
                "username": "13800000000",
                "password": "hunter2",
                "SSID": "secret-ssid",
                "usrId": "secret-usr",
                "familyId": "secret-family",
                "realFamilyId": "secret-real-family",
                "devices": {
                    device_id: {
                        "device_name": "测试设备",
                        "device_subtype": "YUBA",
                        "devSubTypeId": "RB20VL1",
                        "token": "SECRET-TOKEN",
                    }
                },
            },
            version=2,
            minor_version=0,
            title="松下智能家电",
            entry_id="entry-1",
        )
        account = types.SimpleNamespace(
            session=types.SimpleNamespace(generation=3),
            coordinators={device_id: coordinator},
        )
        hass = types.SimpleNamespace(data={})
        session = self._fake_session([{"deviceId": device_id}])

        with mock.patch.object(
            module, "get_account", return_value=account
        ), mock.patch.object(
            module, "async_get_clientsession", return_value=session
        ):
            bundle = _run(module.async_get_config_entry_diagnostics(hass, entry))

        raw = str(bundle)
        for leaked in (
            "secret-ssid",
            "secret-usr",
            "secret-family",
            "secret-real-family",
            "hunter2",
            "13800000000",
            "SECRET-TOKEN",
            "AABBCCDDEEFF",
        ):
            self.assertNotIn(leaked, raw, f"leaked sensitive value: {leaked}")

        self.assertEqual(len(bundle["devices"]), 1)
        report = bundle["devices"][0]
        self.assertEqual(report["live_status_probe"]["status"], "ok")
        self.assertEqual(report["live_status_probe"]["field_count"], 2)
        self.assertEqual(bundle["account"]["session_generation"], 3)
        self.assertEqual(bundle["account"]["cloud_device_list"][0]["category"], "0820")
        # Only the read-only status endpoint may be probed, never a SET.
        self.assertEqual(coordinator.last_command_error, "cloud error code 4102: {'errorCode': '4102'}")
        self.assertIsNone(coordinator.last_command_ok)

    def test_device_diagnostics_redacts_raw_params(self) -> None:
        module = self.diagnostics
        device_id = "AABBCCDDEEFF_0820_Aircle-05-15"
        coordinator = _FakeCoordinator(device_id)
        entry = types.SimpleNamespace(data={"devices": {}}, entry_id="entry-1")
        account = types.SimpleNamespace(session=None, coordinators={device_id: coordinator})
        hass = types.SimpleNamespace(data={})
        device = types.SimpleNamespace(
            identifiers={("panasonic_smart_china", device_id)}
        )

        async def _no_pages(hass, category, sub_type_id):
            return []

        with mock.patch.object(module, "get_account", return_value=account), mock.patch.object(
            module, "probe_web_control_pages", new=_no_pages
        ):
            bundle = _run(
                module.async_get_device_info_diagnostics(hass, entry, device)
            )

        raw = str(bundle)
        for leaked in ("SECRET-TOKEN", "SECRET-USER", "AABBCCDDEEFF"):
            self.assertNotIn(leaked, raw, f"leaked sensitive value: {leaked}")
        self.assertEqual(bundle["protocol"], "YUBA")
        self.assertEqual(bundle["raw_status_fields_redacted"]["lightSet"], 0)

    def test_web_candidates_cover_official_paths(self) -> None:
        module = self.diagnostics
        candidates = module._web_control_page_candidates("0820", "FV-RB20VL1")
        self.assertIn("0820/FV-RB20VL1", candidates)
        self.assertIn("0820/RB20VL1", candidates)
        self.assertEqual(module._web_control_page_candidates("0820", None), [])
        self.assertEqual(module._web_control_page_candidates(None, "RB20VL1"), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
