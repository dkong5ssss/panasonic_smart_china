"""Exercise the actual dispatcher with mock transport and no installed HA."""
import ast
import asyncio
import logging
import re
from types import SimpleNamespace
from typing import Any
import unittest
from unittest.mock import AsyncMock

from tests.test_account_data import PKG_DIR, _load_package_module

const = _load_package_module("const", "const.py")
from custom_components.panasonic_smart_china.protocols import ac, fridge, laundry
from custom_components.panasonic_smart_china.write_guard import serialized


def dispatcher():
    source = PKG_DIR / "coordinator.py"
    tree = ast.parse(source.read_text())
    cls = next(c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == "PanasonicDeviceCoordinator")
    cls.bases = []
    cls.body = [f for f in cls.body if getattr(f, "name", "") in {
        "async_send_command", "async_apply_preset", "_response_error_code", "_async_update_data",
        "command_cache", "_has_laundry_settings", "_get_headers", "_remember_route_cookie", "is_restricted_split",
        "_run_mode_changes", "_in_sleep_mode", "async_set_field", "supports_control_field",
    }]
    ns: dict[str, Any] = {**vars(const), **globals(), "COMMAND_REFRESH_DELAY": 0,
          "_LOGGER": logging.getLogger(__name__), "psmartcloud_fingerprint": lambda: None,
          "async_timeout": SimpleNamespace(timeout=asyncio.timeout)}
    exec(compile(ast.Module(body=[cls], type_ignores=[]), str(source), "exec"), ns)
    return ns[cls.name]()


class DispatchTests(unittest.IsolatedAsyncioTestCase):
    def device(self, subtype, status):
        d = dispatcher()
        cfg = const.SUPPORTED_PROTOCOLS[subtype]
        for key in ("safe_control_keys", "control_params", "default_params", "set_identity_top_level",
                    "set_request_id", "merge_current_status_for_control"):
            setattr(d, "_" + key, cfg[key])
        d._device_subtype, d._device_id = subtype, "AC_0900_01"
        d._control_bean_keys = cfg.get("control_bean_keys", d._safe_control_keys)
        d._status_to_set_snapshot_map = cfg.get("status_to_set_snapshot_map", {})
        d._set_field_name_map = cfg.get("set_field_name_map", {})
        d._token, d._url_set, d._sparse_control_payload = "mock", cfg["set_url"], False
        d._account = SimpleNamespace(generation=0, usr_id="mock")
        d._last_params = dict(status)
        d._fetch_status = AsyncMock(return_value=status)
        d._command_cache = {}
        d._get_headers = lambda **kw: {}
        d._record_command_result = lambda **kw: None
        d.async_set_updated_data = lambda data: None
        d.async_request_refresh = AsyncMock()
        d.post = AsyncMock(return_value=SimpleNamespace(json=AsyncMock(return_value={"results": {"todoId": 1}})))
        d._get_clientsession = lambda: SimpleNamespace(post=d.post)
        return d

    async def test_54bdt1c_light_mode_packet(self):
        cfg = const.SUPPORTED_PROTOCOLS["YUBA_54BDT1C"]
        modes = [s for s in cfg["extra_selects"] if s["suffix"] == "light_mode"]
        self.assertEqual(len(modes), 1)
        for value in modes[0]["options"]:
            d = self.device("YUBA_54BDT1C", {"runningMode": 13, "timeSet": 16})
            d._device_id = "AC_0820_01"
            await d.async_set_field(modes[0]["field"], value)
            d.post.assert_awaited_once()
            body = d.post.await_args.kwargs["json"]
            self.assertEqual(body["id"], 52)
            self.assertEqual(len(body["params"]), 12)
            self.assertEqual({k: v for k, v in body["params"].items() if v != 255},
                             {"lightSet": value, "DIYnextStepNo": 2})

    async def test_54bdt1c_nanoex_packet(self):
        for name in ("54BDT1C", "FV-54BDT1C"):
            subtype = const.detect_device_subtype("AC_0820_01", {"devSubTypeId": name})
            self.assertEqual(subtype, "YUBA_54BDT1C")
        cfg = const.SUPPORTED_PROTOCOLS[subtype]
        self.assertNotIn(13, const.SUPPORTED_PROTOCOLS["YUBA_TB30KL1"]["run_mode_to_option"])
        d = self.device(subtype, {"remDegermTimeSet": 16})
        d._device_id = "AC_0820_01"
        d._sleep_run_mode = None
        d._run_mode_linked_changes = cfg["run_mode_linked_changes"]
        d._run_mode_time_fields = cfg["run_mode_time_fields"]
        await d.async_send_command(d._run_mode_changes(cfg["option_to_run_mode"]["nanoeX（除菌）"]))
        body = d.post.await_args.kwargs["json"]
        self.assertEqual(body["id"], 52)
        self.assertEqual(len(body["params"]), 12)
        self.assertEqual({k: v for k, v in body["params"].items() if v != 255}, {
            "runningMode": 13, "timeSet": 16, "windDirectionSet": 6,
            "windKindSet": 2, "DIYnextStepNo": 2,
        })

    async def test_cabinet_uses_guarded_integer_snapshot(self):
        status = dict(runStatus=49, runMode=67, windSet=49, setTemperature=21,
                      tempType=0, highCool=1, scene=65)
        d = self.device("AC_SPLIT_0900", status)
        d._dev_sub_type_id = "AirconCabinet-2022-01"
        await d.async_apply_preset({"hvac_mode": "cool", "temperature": 23})
        params = d.post.await_args.kwargs["json"]["params"]
        self.assertEqual(params, dict(runStatus=48, runMode=66, windSet=49,
                                      setTemperature=23, buzzer=65))

    async def test_moist_cooling_linked_command(self):
        status = dict(runStatus=49, runMode=67, tempType=0, setTemperature=25,
                      coolEx=1, cool=0, highCool=1, spaceClean=1)
        d = self.device("AC_SPLIT_0900", status)
        d._dev_sub_type_id = "AirconCommon-2024-01"
        await d.async_set_field("cool", 1)
        self.assertEqual(d.post.await_args.kwargs["json"]["params"], {
            "runStatus": 48, "runMode": 66, "cool": 1, "highCool": 0, "sleep": 0,
            "setTemperature": 25, "nanoeX": 0, "elecHeat": 0, "aidSleep": 0, "buzzer": 65,
        })
        status.update(runStatus=48, cool=1)
        await d.async_set_field("cool", 0)
        self.assertEqual(d.post.await_args.kwargs["json"]["params"],
                         {"runStatus": 48, "cool": 0, "buzzer": 65})
        status.update(coolEx=0)
        with self.assertRaises(ValueError):
            await d.async_set_field("cool", 1)
        self.assertEqual(d.post.await_count, 2)

    async def test_vertical_swing_card_delegates_to_guarded_preset(self):
        tree = ast.parse((PKG_DIR / "climate.py").read_text())
        method = next((n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef)
                       and n.name == "async_set_swing_mode"), None)
        if method is None:
            self.fail("Missing swing mode action")
        ns = {}
        exec(compile(ast.Module(body=[method], type_ignores=[]), "climate.py", "exec"), ns)
        entity = SimpleNamespace(async_apply_preset=AsyncMock())
        await ns["async_set_swing_mode"](entity, "方向2")
        entity.async_apply_preset.assert_awaited_once_with(vertical="方向2")

    async def test_preset_does_not_replay_old_fields(self):
        data = dict(runStatus=48, runMode=66, windSet=65, setTemperature=44, tempType=1)
        d = self.device("AC_SPLIT_0900", data)
        d._command_cache.update(windSet=55, elecHeat=1)
        await d.async_apply_preset({"temperature": 24, "hvac_mode": "cool"})
        d.post.assert_awaited_once()
        d._fetch_status.assert_awaited_once()
        params = d.post.await_args.kwargs["json"]["params"]
        self.assertEqual(params["windSet"], 65)
        self.assertEqual(params["setTemperature"], 48)
        self.assertNotIn("elecHeat", params)
        with self.assertRaises(ValueError):
            await d.async_apply_preset({"elec_heat": True})
        d.post.assert_awaited_once()

    async def test_wash_snapshot_does_not_start_program(self):
        data = dict(remoteStatus=1, runingStage=1, runingStatus=0, program=1,
                    waterLevel=2, rinseTime=2, rinseCycleOrg=1)
        d = self.device("WASHER_0600", data)
        d._dev_sub_type_id = "32"
        d._command_cache.update(startType=1, runingStatus=1, program=7)
        await d.async_send_command({"waterLevel": 4})
        params = d.post.await_args.kwargs["json"]["params"]
        self.assertEqual(params["waterLevelSwitch"], 1)
        self.assertEqual(params["program"], 1)
        self.assertEqual(params["runingStatus"], 0)
        self.assertNotIn("startType", params)
        data["remoteStatus"] = 0
        with self.assertRaises(ValueError):
            await d.async_send_command({"washTime": 20})
        d.post.assert_awaited_once()

    async def test_late_poll_ignored(self):
        d = self.device("AC_SPLIT_0900", {"windSet": 49})
        d._poll_after = asyncio.get_running_loop().time() + 1
        self.assertEqual(await d._async_update_data(), {"windSet": 49})
        d._fetch_status.assert_not_called()

    async def test_ha_preset_delegation_and_metadata(self):
        import json
        tree = ast.parse((PKG_DIR / "climate.py").read_text())
        method = next((n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef)
                       and n.name == "async_apply_preset"), None)
        if method is None:
            self.fail("Missing climate preset action")
        ns = {}
        exec(compile(ast.Module(body=[method], type_ignores=[]), "climate.py", "exec"), ns)
        c = SimpleNamespace(async_apply_preset=AsyncMock())
        await ns["async_apply_preset"](SimpleNamespace(coordinator=c), hvac_mode="dry")
        c.async_apply_preset.assert_awaited_once_with({"hvac_mode": "dry"})
        for file in ("strings.json", "translations/en.json", "translations/zh-Hans.json"):
            meta = json.loads((PKG_DIR / file).read_text())
            self.assertEqual(set(meta["services"]["apply_preset"]["fields"]), ac.PRESET_KEYS)

    async def test_fridge_route_cookie_is_local_to_session(self):
        d = self.device("FRIDGE_11", {})
        del d._get_headers
        d._account.request_headers = lambda **kw: {"Cookie": "SSID=mock"}
        d._use_xtoken_header = False
        d._remember_route_cookie(SimpleNamespace(cookies={"acw_tc": SimpleNamespace(value="route"),
                                                         "SSID": SimpleNamespace(value="wrong")}), 0)
        self.assertEqual(d._get_headers()["Cookie"], "SSID=mock; acw_tc=route")
        d._account.generation += 1
        self.assertEqual(d._get_headers()["Cookie"], "SSID=mock")

    async def test_fridge11_wire_limits_and_mutual_exclusion(self):
        status = dict(quickicing=0, icingStop=1, icingDeice=0, iceDetection=0, vacation=0,
                      PCTempSet=3, FCTempSet=-20, SCB1TempSet=0, quickFreeze=0, PCTempCur=6)
        keys = const.SUPPORTED_PROTOCOLS["FRIDGE_11"]["control_bean_keys"]
        status = {**dict.fromkeys(keys, 0), **status, "preservation": 1}
        d = self.device("FRIDGE_11", status)
        await d.async_send_command({"quickicing": 1})
        params = d.post.await_args.kwargs["json"]["params"]
        self.assertEqual((params["quickicing"], params["icingStop"], params["FCTempSet"]), (1, 0, -20))
        self.assertNotIn("PCTempCur", params)
        self.assertEqual(len(params), 19)
        self.assertEqual(params["preservation"], 1)

    async def test_retry_and_unavailable_snapshot(self):
        status = dict(runStatus=48, runMode=66, windSet=65, setTemperature=44, tempType=1)
        d = self.device("AC_SPLIT_0900", status)
        d._account.async_refresh_session = AsyncMock(return_value=True)
        d.post.return_value.json.side_effect = [{"error": {"code": 4102}}, {"results": {}}]
        async with asyncio.timeout(2):
            await d.async_apply_preset({"temperature": 23})
        self.assertEqual(d.post.await_count, 2)
        self.assertEqual(d.post.await_args.kwargs["json"]["params"]["setTemperature"], 46)
        d._fetch_status.return_value = None
        with self.assertRaises(ValueError):
            await d.async_apply_preset({"temperature": 22})
        self.assertEqual(d.post.await_count, 2)
    async def test_unverified_ac_heat_and_unsupported_wh_fields(self):
        status = dict(runStatus=48, runMode=66, windSet=65, setTemperature=24,
                      tempType=0, elecHeat=1, highCool=1, scene=65, uvc=1)
        d = self.device("AC_SPLIT_0900", status)
        for name in ("AirconCommon-2024-01", "AirconWH-2022-02"):
            d._dev_sub_type_id = name
            await d.async_apply_preset({"hvac_mode": "heat"})
            params = d.post.await_args.kwargs["json"]["params"]
            self.assertNotIn("elecHeat", params)
            if d.is_restricted_split:
                self.assertFalse({"scene", "highCool", "uvc"}.intersection(params))

    async def test_get_cannot_arm_a_laundry_start(self):
        status = dict(remoteStatus=1, runingStage=1, runingStatus=0, program=1,
                      waterLevel=2, startType=1, smartCloudProgram=9)
        d = self.device("WASHER_0600", status)
        d._dev_sub_type_id = "32"
        await d.async_send_command({"waterLevel": 4})
        params = d.post.await_args.kwargs["json"]["params"]
        self.assertFalse({"startType", "smartCloudProgram"}.intersection(params))
        self.assertNotIn("runingStatus", const.SUPPORTED_PROTOCOLS["WASHER_0600"]["default_params"])
        self.assertNotIn("runingStatus", const.SUPPORTED_PROTOCOLS["DRYER_0610"]["default_params"])

    async def test_partial_fridge_snapshot_cannot_zero_unrelated_fields(self):
        status = dict(quickicing=0, icingStop=1, icingDeice=0, iceDetection=0, vacation=0,
                      PCTempSet=3, FCTempSet=-20, SCB1TempSet=0, quickFreeze=0)
        d = self.device("FRIDGE_11", status)
        with self.assertRaises(ValueError):
            await d.async_send_command({"quickFreeze": 1})
        d.post.assert_not_awaited()
