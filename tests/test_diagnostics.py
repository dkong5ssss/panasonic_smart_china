"""Pure-Python tests for the in-app diagnostics module.

Verifies redaction (no phone/password/SSID/token/MAC leaks, including inside
entry.title and error strings), TLS fingerprint pinning, read-only cloud
device-list fetch, and both config-entry and device-level HA hooks, all
without a real Panasonic account or Home Assistant install:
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
    """Register minimal HA/aiohttp stand-ins when Home Assistant is absent."""
    try:
        import aiohttp  # noqa: F401
        import homeassistant  # noqa: F401
        return
    except ImportError:
        pass

    def module(name: str, **attrs) -> types.ModuleType:
        mod = types.ModuleType(name)
        for key, value in attrs.items():
            setattr(mod, key, value)
        sys.modules[name] = mod
        return mod

    if "homeassistant" in sys.modules:
        return

    module("homeassistant")
    aiohttp_mod = module("aiohttp")
    aiohttp_mod.ClientTimeout = types.SimpleNamespace
    aiohttp_mod.Fingerprint = lambda digest: ("fingerprint", digest)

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


def _load(name: str):
    from tests.test_account_data import _load_package_module

    return _load_package_module(name, f"{name}.py")


class _FakeCoordinator:
    """Just enough of PanasonicDeviceCoordinator for the diagnostics handlers."""

    def __init__(
        self,
        device_id: str,
        protocol: dict | None = None,
        *,
        subtype: str = "YUBA",
        sub_type_id: str | None = "RB20VL1",
    ) -> None:
        self.device_id = device_id
        self.device_name = "测试设备"
        self.device_category = device_id.split("_")[1]
        self._dev_sub_type_id = sub_type_id
        self._token = "SECRET-TOKEN"
        self._subtype = subtype
        self._protocol = (
            protocol
            if protocol is not None
            else {
                "categories": ("0820",),
                "verification": "protocol_verified",
                "get_url": "https://app.psmartcloud.com/App/ADevGetStatusInfoFV54BA1C",
                "set_url": "https://app.psmartcloud.com/App/ADevSetStatusInfoFV54BA1C",
            }
        )
        self._last_params = {
            "deviceId": device_id,
            "token": "SECRET-TOKEN",
            "usrId": "secret-usr",
            "lightSet": 0,
            "runM": 37,
        }
        self.last_status_ok = None
        self.last_status_error = None
        self.last_command_ok = None
        self.last_command_error = (
            f"cloud error code 4102 for {device_id} (SSID=secret-ssid, tel=13800000000)"
        )

    @property
    def ha_device_info(self) -> dict:
        return {"identifiers": {("panasonic_smart_china", self.device_id)}}

    def diagnostics_snapshot(self) -> dict:
        return {
            "device_id": self.device_id,
            "device_name": self.device_name,
            "device_category": self.device_category,
            "dev_sub_type_id": self._dev_sub_type_id,
            "protocol": self._subtype,
            "verification": self._protocol.get("verification"),
            "verification_label": "协议已验证·待实机确认",
            "status_get_url": self._protocol.get("get_url"),
            "status_set_url": self._protocol.get("set_url"),
            "last_command_error": self.last_command_error,
            "raw_status_field_count": len(self._last_params),
        }

    async def _request_status_endpoint(self, protocol: dict):
        if not protocol.get("get_url"):
            raise AssertionError("must not call status endpoint when get_url is None")
        return {"results": {"lightSet": 0, "runM": 37}}

    async def _request_status_all(self) -> dict | None:
        return None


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

    def test_full_device_ids_are_hashed_cleanly_in_strings_and_keys(self) -> None:
        module = self.diagnostics
        device_id = "AABBCCDDEEFF_0820_Aircle-05-15"
        expected_ref = module._redact_device_id(device_id)
        text = f"device {device_id} here"
        redacted_text = module._redact_sensitive_keys(text)
        # Regression check: re.sub must pass match.group(0), never the re.Match repr.
        self.assertEqual(redacted_text, f"device {expected_ref} here")
        self.assertNotIn("re.Match", redacted_text)
        self.assertNotIn("'>", redacted_text)
        self.assertNotIn("AABBCCDDEEFF", redacted_text)

        nested = {"devices": {device_id: {"token": "tok", "device_name": "n"}}}
        redacted = module._redact_device_id_keys(module._redact_sensitive_keys(nested))
        self.assertNotIn(device_id, redacted["devices"])
        keys = list(redacted["devices"].keys())
        self.assertEqual(len(keys), 1)
        self.assertEqual(keys[0], expected_ref)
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

    def _fake_session(self, dev_list: list[dict], web_status: int = 200) -> object:
        class _Response:
            def __init__(self, body: dict | None = None, text: str = "<html>ok</html>", status: int = 200) -> None:
                self._body = body or {}
                self._text = text
                self.status = status

            async def json(self) -> dict:
                return self._body

            async def text(self) -> str:
                return self._text

        class _Ctx:
            def __init__(self, response: _Response) -> None:
                self._response = response

            async def __aenter__(self) -> _Response:
                return self._response

            async def __aexit__(self, *exc_info) -> bool:
                return False

        class _Session:
            def __init__(self) -> None:
                self.posts: list[dict] = []
                self.gets: list[dict] = []

            def post(self, url, json=None, headers=None, timeout=None, ssl=None):
                self.posts.append({"url": url, "json": json, "headers": headers, "ssl": ssl})
                return _Ctx(_Response(body={"results": {"devList": dev_list}}))

            def get(self, url, timeout=None, ssl=None):
                self.gets.append({"url": url, "ssl": ssl})
                return _Ctx(_Response(text="<html><title>Panasonic</title></html>", status=web_status))

        return _Session()

    def test_config_entry_diagnostics_bundle_is_read_only_pinned_and_redacted(self) -> None:
        module = self.diagnostics
        device_id = "AABBCCDDEEFF_0820_Aircle-05-15"
        unchecked_id = "112233445566_0200_RiceCooker-1"
        coordinator = _FakeCoordinator(device_id)
        unsupported_coord = _FakeCoordinator(
            "665544332211_0700_Oven-1",
            protocol={"categories": (), "verification": "unknown"},
            subtype="UNSUPPORTED",
            sub_type_id="OVEN-X",
        )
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
            # Real HA entries created by account_title() embed the phone number.
            title="Panasonic 13800000000",
            entry_id="entry-1",
        )
        account = types.SimpleNamespace(
            session=types.SimpleNamespace(
                generation=3,
                username="13800000000",
                password="hunter2",
                ssid="secret-ssid",
                usr_id="secret-usr",
                family_id="secret-family",
                real_family_id="secret-real-family",
            ),
            coordinators={
                device_id: coordinator,
                unsupported_coord.device_id: unsupported_coord,
            },
        )
        hass = types.SimpleNamespace(data={})
        session = self._fake_session(
            [
                {
                    "deviceId": device_id,
                    "params": {
                        "devSubTypeId": "RB20VL1",
                        "statusAll": {"lightSet": 0, "usrId": "secret-usr"},
                    },
                },
                {
                    "deviceId": unchecked_id,
                    "params": {
                        "devSubTypeId": "SR-C15",
                        "statusAll": {"cookMode": 2, "token": "SECRET-TOKEN"},
                    },
                },
            ]
        )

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
            "112233445566",
            "665544332211",
        ):
            self.assertNotIn(leaked, raw, f"leaked sensitive value: {leaked}")

        # Entry title must have the phone number scrubbed.
        self.assertEqual(bundle["integration"]["title"], "Panasonic <redacted>")

        # Both cloud POST and official web GET must pass the pinned TLS fingerprint.
        self.assertEqual(len(session.posts), 1)
        self.assertIsNotNone(session.posts[0]["ssl"])
        self.assertGreater(len(session.gets), 0)
        for get_call in session.gets:
            self.assertIsNotNone(get_call["ssl"])

        # Configured devices: YUBA probed live, UNSUPPORTED skipped safely.
        self.assertEqual(len(bundle["devices"]), 2)
        yuba_report = bundle["devices"][0]
        self.assertEqual(yuba_report["live_status_probe"]["status"], "ok")
        self.assertEqual(yuba_report["live_status_probe"]["field_count"], 2)
        unsupported_report = bundle["devices"][1]
        self.assertEqual(
            unsupported_report["live_status_probe"]["status"], "skipped_no_get_url"
        )

        # Unchecked cloud device includes redacted statusAll keys & web probes.
        cloud_list = bundle["account"]["cloud_device_list"]
        self.assertEqual(len(cloud_list), 2)
        unchecked = cloud_list[1]
        self.assertEqual(unchecked["category"], "0200")
        self.assertFalse(unchecked["configured_in_ha"])
        self.assertEqual(unchecked["status_all_keys"], ["cookMode", "token"])
        self.assertEqual(unchecked["status_all_redacted"]["cookMode"], 2)
        self.assertEqual(unchecked["status_all_redacted"]["token"], "<redacted>")
        self.assertTrue(len(unchecked["web_control_pages"]) >= 1)

        # Read-only guarantee: no command was issued.
        self.assertIsNone(coordinator.last_command_ok)

    def test_device_diagnostics_hook_redacts_and_handles_hub_device(self) -> None:
        module = self.diagnostics
        device_id = "AABBCCDDEEFF_0820_Aircle-05-15"
        coordinator = _FakeCoordinator(device_id)
        entry = types.SimpleNamespace(
            data={"username": "13800000000", "SSID": "secret-ssid", "devices": {}},
            title="Panasonic 13800000000",
            version=2,
            minor_version=0,
            entry_id="entry-1",
        )
        account = types.SimpleNamespace(
            session=types.SimpleNamespace(generation=1, username="13800000000", ssid="secret-ssid"),
            coordinators={device_id: coordinator},
        )
        hass = types.SimpleNamespace(data={})
        device = types.SimpleNamespace(
            identifiers={("panasonic_smart_china", device_id)}
        )
        session = self._fake_session([])

        with mock.patch.object(module, "get_account", return_value=account), mock.patch.object(
            module, "async_get_clientsession", return_value=session
        ):
            # Official HA Core hook name is async_get_device_diagnostics.
            bundle = _run(
                module.async_get_device_diagnostics(hass, entry, device)
            )

        raw = str(bundle)
        for leaked in ("SECRET-TOKEN", "secret-usr", "secret-ssid", "13800000000", "AABBCCDDEEFF"):
            self.assertNotIn(leaked, raw, f"leaked sensitive value: {leaked}")
        self.assertEqual(bundle["protocol"], "YUBA")
        self.assertEqual(bundle["raw_status_fields_redacted"]["lightSet"], 0)
        self.assertEqual(bundle["live_status_probe"]["status"], "ok")

        # Clicking "Download diagnostics" on the account hub device delegates to entry bundle.
        hub_device = types.SimpleNamespace(
            identifiers={("panasonic_smart_china", "panasonic_account_13800000000")}
        )
        with mock.patch.object(module, "get_account", return_value=account), mock.patch.object(
            module, "async_get_clientsession", return_value=session
        ):
            hub_bundle = _run(
                module.async_get_device_diagnostics(hass, entry, hub_device)
            )
        self.assertIn("integration", hub_bundle)
        self.assertIn("account", hub_bundle)
        self.assertNotIn("13800000000", str(hub_bundle))

    def test_web_candidates_cover_official_paths(self) -> None:
        module = self.diagnostics
        candidates = module._web_control_page_candidates("0820", "FV-RB20VL1")
        self.assertIn("0820/FV-RB20VL1", candidates)
        self.assertIn("0820/RB20VL1", candidates)
        self.assertEqual(module._web_control_page_candidates("0820", None), [])
        self.assertEqual(module._web_control_page_candidates(None, "RB20VL1"), [])

    def test_probe_coordinator_uses_status_all_only_without_endpoint_call(self) -> None:
        module = self.diagnostics
        coordinator = _FakeCoordinator(
            "AABBCCDDEEFF_0820_Aircle-05-15",
            protocol={
                "get_url": "https://app.psmartcloud.com/App/UsrGetBindDevInfo",
                "status_all_only": True,
            },
            subtype="YUBA_JDBQVL2",
            sub_type_id="JDBQVL2",
        )
        with mock.patch.object(
            coordinator,
            "_request_status_endpoint",
            side_effect=AssertionError("must not call _request_status_endpoint"),
        ) as endpoint_mock, mock.patch.object(
            coordinator,
            "_request_status_all",
            new=mock.AsyncMock(
                return_value={"runningMode": 0, "lightSet": 1, "warmTempSet": 255}
            ),
        ) as all_mock:
            probe = _run(module._probe_coordinator(coordinator))
            self.assertEqual(probe, {"status": "ok", "field_count": 3})
            all_mock.assert_awaited_once()
            endpoint_mock.assert_not_called()

        with mock.patch.object(
            coordinator,
            "_request_status_all",
            new=mock.AsyncMock(return_value=None),
        ):
            empty_probe = _run(module._probe_coordinator(coordinator))
            self.assertEqual(
                empty_probe, {"status": "empty_or_error", "field_count": 0}
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
