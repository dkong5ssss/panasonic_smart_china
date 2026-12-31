"""Multi-appliance coordinator & Home Assistant entity regression tests.

Covers all new non-ERV categories (0900 AC, 0840 humidifier, 0810 purifier,
0100 refrigerator, 0600/0610/0630 laundry & knob, 0820 FV-54BA1C, and
unsupported categories) plus legacy ERV unique_id invariance.

Run with Home Assistant installed:
    python -m unittest tests/test_multi_appliance_entities.py -v
"""
from __future__ import annotations

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.components.climate import HVACMode

from tests.test_account_data import _load_package_module

const = _load_package_module("const", "const.py")
coordinator_mod = _load_package_module("coordinator", "coordinator.py")
erv = _load_package_module("erv", "erv.py")
config_flow = _load_package_module("config_flow", "config_flow.py")

package = sys.modules["custom_components.panasonic_smart_china"]
with patch.object(package, "get_account", lambda hass, entry: hass, create=True):
    fan = _load_package_module("fan", "fan.py")
    climate = _load_package_module("climate", "climate.py")
    humidifier = _load_package_module("humidifier", "humidifier.py")
    light = _load_package_module("light", "light.py")
    select = _load_package_module("select", "select.py")
    switch = _load_package_module("switch", "switch.py")
    number = _load_package_module("number", "number.py")
    sensor = _load_package_module("sensor", "sensor.py")
    binary_sensor = _load_package_module("binary_sensor", "binary_sensor.py")
    button = _load_package_module("button", "button.py")


class FakeAccount:
    usr_id = "user-1"
    ssid = "ssid-token"
    family_id = "fam-1"
    real_family_id = "rfam-1"
    generation = 0

    def request_headers(self, use_xtoken=False):
        headers = {"Cookie": f"SSID={self.ssid}"}
        if use_xtoken:
            headers["xtoken"] = f"SSID={self.ssid}"
        return headers


def make_coordinator(subtype, device_id, dev_sub_type_id="", name="Test Device", data=None):
    coord = coordinator_mod.PanasonicDeviceCoordinator.__new__(
        coordinator_mod.PanasonicDeviceCoordinator
    )
    coord._hass = MagicMock()
    coord._entry = MagicMock()
    coord._entry.data = {"username": "13800000000"}
    coord._account = FakeAccount()
    coord._device_id = device_id
    coord._token = "dev-token"
    coord._device_name = name
    coord._dev_sub_type_id = dev_sub_type_id
    coord._command_cache = {}
    coord._boost_lock = coordinator_mod.asyncio.Lock()
    coord._apply_protocol(subtype)
    coord._last_params = dict(coord._default_params)
    if data:
        coord._last_params.update(data)
    coord._last_status_all_raw = {}
    coord._last_status_raw = {}
    coord._pre_sleep_run_mode = None
    coord._pre_sleep_air_volume = None
    coord._persist_detected_subtype = MagicMock()
    coord.async_set_updated_data = MagicMock()
    coord.async_request_refresh = AsyncMock()
    coord.async_add_listener = MagicMock(return_value=lambda: None)
    coord.data = coord._last_params
    coord.last_update_success = True
    return coord


class FakeEntry:
    def async_on_unload(self, unsub):
        return unsub


class SplitSleepSwitchTests(unittest.IsolatedAsyncioTestCase):
    async def test_powerful_heat_sparse_status_guard_and_isolation(self):
        status = {"runStatus": 48, "runMode": 67, "highWarmEx": 1, "highCoolEx": 1, "highCool": 0}
        coord = make_coordinator(const.DEVICE_SUBTYPE_AC_SPLIT_0900,
                                 "AABBCCDDEEFF_0900_2", data=status)
        added = []
        await switch.async_setup_entry(SimpleNamespace(coordinators={coord.device_id: coord}),
                                       FakeEntry(), added.extend)
        entity = next(s for s in added if s.unique_id.endswith("_powerful_heat"))
        cool = next(s for s in added if s.unique_id.endswith("_powerful_cool"))
        self.assertTrue(entity.available)
        self.assertFalse(entity.is_on)
        coord.async_set_updated_data.side_effect = lambda data: setattr(coord, "data", data)
        coord._fetch_status = AsyncMock(side_effect=lambda: dict(status))
        posted = []

        class Response:
            async def json(self):
                return {"results": {}}

        class Session:
            async def post(self, url, json=None, headers=None, ssl=None):
                posted.append((url, json))
                return Response()

        coord._command_cache.update({"highCool": 0, "setTemperature": 30})
        with patch.object(coordinator_mod, "async_get_clientsession", lambda hass: Session()), \
                patch.object(coordinator_mod.asyncio, "sleep", AsyncMock()):
            await entity.async_turn_on()
            self.assertTrue(posted[-1][0].endswith("/ACDevSetStatusNewProtocol"))
            self.assertEqual(posted[-1][1]["params"],
                             {"buzzer": 65, "runStatus": 48, "runMode": 67, "highCool": 1})
            self.assertTrue(entity.is_on)
            self.assertFalse(cool.is_on)
            self.assertNotIn("highCool", coord._command_cache)
            status["highCool"] = 1
            await entity.async_turn_off()
            self.assertEqual(posted[-1][1]["params"],
                             {"buzzer": 65, "runStatus": 48, "highCool": 0})
            status["runMode"] = 66
            await entity.async_turn_off()  # Never cancel cooling via the heat switch.
            self.assertEqual(len(posted), 2)
            await entity.async_turn_on()
            self.assertEqual(posted[-1][1]["params"]["runMode"], 67)
            status["highWarmEx"] = 0
            with self.assertRaises(ValueError):
                await entity.async_turn_on()
            self.assertEqual(len(posted), 3)

    async def test_boost_from_standby_waits_for_power_confirmation(self):
        off = {"runStatus": 49, "runMode": 67, "highCoolEx": 1, "highCool": 0}
        coord = make_coordinator(const.DEVICE_SUBTYPE_AC_SPLIT_0900, "AC_0900_2", data=off)
        added = []
        await switch.async_setup_entry(SimpleNamespace(coordinators={coord.device_id: coord}),
                                        FakeEntry(), added.extend)
        cool = next(s for s in added if s.unique_id.endswith("_powerful_cool"))
        self.assertTrue(cool.available)
        self.assertFalse(cool.is_on)
        on = {**off, "runStatus": 48}
        coord._command_cache.update({"runMode": 66, "runStatus": 48, "elecHeat": 1})
        for key in ("runMode", "runStatus"):
            partial = {**on, "runMode": 66, "highCool": 1}
            del partial[key]
            coord.data = coord._last_params = partial
            self.assertIsNone(cool.is_on)
            self.assertFalse(cool.available)
        coord.data = coord._last_params = off
        session = MagicMock()
        session.post = AsyncMock()
        session.post.return_value.json = AsyncMock(return_value={"results": {}})
        coord._fetch_status = AsyncMock(side_effect=[off, off, on])
        with (
            patch.object(coordinator_mod, "async_get_clientsession", lambda hass: session),
            patch.object(coordinator_mod.asyncio, "sleep", AsyncMock()),
        ):
            await cool.async_turn_on()
            self.assertEqual([c.kwargs["json"]["params"] for c in session.post.await_args_list], [
                {"buzzer": 65, "runStatus": 48},
                {"buzzer": 65, "runStatus": 48, "runMode": 66, "highCool": 1},
            ])
            session.post.reset_mock()
            coord._fetch_status = AsyncMock(return_value=off)
            with self.assertRaises(TimeoutError):
                await cool.async_turn_on()
            self.assertEqual(session.post.await_count, 1)
            coord.async_set_updated_data.reset_mock()
            coord._fetch_status = AsyncMock(side_effect=[off, on])
            session.post.return_value.json.side_effect = [{"results": {}}, {"errorCode": 9999}]
            with self.assertRaises(RuntimeError):
                await cool.async_turn_on()
            coord.async_set_updated_data.assert_called_once_with(on)

    async def test_sleep_exact_payload_guard_and_normal_control(self):
        status = {"runStatus": 48, "sleepEx": 1, "sleep": 0,
                  "runMode": 67, "setTemperature": 30, "windSet": 65,
                  "lamp": 0, "rd": 1, "aidSleep": 1}
        coord = make_coordinator(const.DEVICE_SUBTYPE_AC_SPLIT_0900,
                                 "AABBCCDDEEFF_0900_2", data=status)
        added = []
        await switch.async_setup_entry(SimpleNamespace(coordinators={coord.device_id: coord}),
                                       FakeEntry(), added.extend)
        entity = next(s for s in added if s.unique_id.endswith("_sleep"))
        self.assertFalse(entity.is_on)
        posted = []

        class Response:
            async def json(self):
                return {"results": {}}

        class Session:
            async def post(self, url, json=None, headers=None, ssl=None):
                posted.append((url, json))
                return Response()

        coord._fetch_status = AsyncMock(side_effect=lambda: dict(status))
        # Previous regular writes must not overwrite the sleep action later.
        coord._command_cache.update({"windSet": 55, "lamp": 0})
        with patch.object(coordinator_mod, "async_get_clientsession", lambda hass: Session()), \
                patch.object(coordinator_mod.asyncio, "sleep", AsyncMock()):
            await entity.async_turn_on()
            self.assertTrue(posted[-1][0].endswith("/ACDevSetStatusNewProtocol"))
            self.assertEqual(set(posted[-1][1]), {"id", "usrId", "deviceId", "token", "params"})
            self.assertEqual(posted[-1][1]["id"], 200)
            self.assertEqual(posted[-1][1]["usrId"], "user-1")
            self.assertEqual(posted[-1][1]["deviceId"], coord.device_id)
            self.assertEqual(posted[-1][1]["params"], {
                "buzzer": 65, "runStatus": 48, "highCool": 0, "sleep": 1,
                "cool": 0, "lamp": 1, "windSet": 49, "rd": 0, "aidSleep": 0,
            })
            self.assertNotIn("windSet", coord._command_cache)
            self.assertNotIn("lamp", coord._command_cache)
            status["sleep"] = 1
            await entity.async_turn_off()
            self.assertEqual(posted[-1][1]["params"],
                             {"buzzer": 65, "runStatus": 48, "sleep": 0})
            before = len(posted)
            with self.assertRaises(ValueError):
                await coord.async_send_command({"sleep": 1})
            self.assertEqual(len(posted), before)
            status["runStatus"] = 49
            with self.assertRaises(ValueError):
                await entity.async_turn_on()
            self.assertEqual(len(posted), before)
            status["runStatus"] = 48
            status["sleepEx"] = 0
            with self.assertRaises(ValueError):
                await entity.async_turn_on()
            self.assertEqual(len(posted), before)
            await coord.async_set_field("windSet", 50)
            params = posted[-1][1]["params"]
            self.assertEqual(params["windSet"], 50)
            self.assertNotIn("sleep", params)
            self.assertNotIn("rd", params)
            self.assertNotIn("aidSleep", params)

    async def test_sleep_capability_gate(self):
        for capability in (None, 0, 1):
            with self.subTest(capability=capability):
                coord = make_coordinator(const.DEVICE_SUBTYPE_AC_SPLIT_0900,
                    "AABBCCDDEEFF_0900_2", data={"sleepEx": capability, "sleep": 0})
                added = []
                await switch.async_setup_entry(SimpleNamespace(coordinators={coord.device_id: coord}),
                                               FakeEntry(), added.extend)
                self.assertEqual(any(s.unique_id.endswith("_sleep") for s in added),
                                 capability == 1)


class ClimatePlatformTests(unittest.IsolatedAsyncioTestCase):
    async def test_split_vertical_swing_and_cabinet_pin(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_AC_SPLIT_0900, "AABBCCDDEEFF_0900_1",
            "AirconCabinet-2022-01", data={"portraitWindSet": 68},
        )
        self.assertEqual(coord._pinned_subtype(), const.DEVICE_SUBTYPE_AC_SPLIT_0900)
        entity = climate.PanasonicClimateEntity(coord)
        self.assertEqual(entity.swing_mode, "方向2")
        self.assertIn("自动", entity.swing_modes)
        coord.async_apply_preset = AsyncMock()
        await entity.async_set_swing_mode("自动")
        coord.async_apply_preset.assert_awaited_once_with({"vertical": "自动"})

    async def test_vrf_whole_degree_intake_half_degree_target(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_AC_DUCTED_0900, "AABBCCDDEEFF_0900_1",
            "AirconVRF-2022-01", data={"inhaleTemperature": "18", "setTemperature": 56},
        )
        account = SimpleNamespace(coordinators={coord.device_id: coord})
        sensors, climates = [], []
        await sensor.async_setup_entry(account, FakeEntry(), sensors.extend)
        await climate.async_setup_entry(account, FakeEntry(), climates.extend)
        intake = next(s for s in sensors if s.unique_id.endswith("_intake_temperature"))
        self.assertEqual(intake.native_value, 18)
        self.assertEqual(climates[0].current_temperature, 18)
        self.assertEqual(climates[0].target_temperature, 28)

    async def test_arc_return_air_filters_125_without_changing_target(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_AC_DUCTED_0900, "AABBCCDDEEFF_0900_1",
            "AirconARC-01-01", data={"inhaleTemperature": "125", "setTemperature": 52},
        )
        account = SimpleNamespace(coordinators={coord.device_id: coord})
        sensors, climates = [], []
        await sensor.async_setup_entry(account, FakeEntry(), sensors.extend)
        await climate.async_setup_entry(account, FakeEntry(), climates.extend)
        intake = next(s for s in sensors if s.unique_id.endswith("_intake_temperature"))
        self.assertIsNone(intake.native_value)
        self.assertIsNone(climates[0].current_temperature)
        self.assertEqual(climates[0].target_temperature, 26)
        self.assertEqual(coord.data["inhaleTemperature"], "125")
        coord.data["inhaleTemperature"] = 41
        self.assertEqual(intake.native_value, 20.5)
        self.assertEqual(climates[0].current_temperature, 20.5)

    async def test_ducted_ac_0900_read_and_write(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_AC_DUCTED_0900,
            "AABBCCDDEEFF_0900_1",
            "CZ-RD501DW2",
            name="客厅风管机",
            data={
                "runStatus": 1,
                "runMode": 3,
                "setTemperature": 50,
                "windSet": 4,
                "muteMode": 0,
                "inhaleTemperature": 53,
                "outsideTemperature": 62,
                "nanoeModule": 1,
                "nanoe": 1,
            },
        )
        added = []
        await climate.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            added.extend,
        )
        self.assertEqual(len(added), 1)
        entity = added[0]
        self.assertEqual(entity.unique_id, "panasonic_AABBCCDDEEFF_0900_1_climate")
        self.assertEqual(entity.hvac_mode, HVACMode.COOL)
        self.assertEqual(entity.target_temperature, 25.0)
        self.assertEqual(entity.current_temperature, 26.5)
        self.assertEqual(entity.fan_mode, "low")

        posted = []

        class Response:
            async def json(self):
                return {"results": dict(coord._last_params)}

        class Session:
            async def post(self, url, json=None, headers=None, ssl=None):
                posted.append((url, json, headers))
                return Response()

        with patch.object(coordinator_mod, "async_get_clientsession", lambda hass: Session()), \
                patch.object(coordinator_mod.asyncio, "sleep", AsyncMock()):
            await entity.async_set_temperature(temperature=24.0)

        set_calls = [item for item in posted if item[0].endswith("/ACDevSetStatusInfoAW")]
        self.assertEqual(len(set_calls), 1)
        url, body, _ = set_calls[0]
        self.assertEqual(body["usrId"], "user-1")
        self.assertEqual(body["deviceId"], "AABBCCDDEEFF_0900_1")
        self.assertEqual(body["params"]["setTemperature"], 48)
        self.assertEqual(entity.target_temperature, 24.0)

    async def test_ducted_ac_0900_nanoe_mode_maps_to_fan_only(self):
        # Official 0900/AirconET: app "nanoe" mode reports runMode=6
        # (RUN_MODE.FAN, RUN_MODE_STR[6] == "nanoe").  The climate entity
        # must expose it as FAN_ONLY instead of falling back to COOL.
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_AC_DUCTED_0900,
            "AABBCCDDEEFF_0900_6789",
            "AirconET",
            name="主卧风管机",
            data={
                "runStatus": 1,
                "runMode": 6,  # nanoe mode
                "setTemperature": 52,
                "windSet": 10,
                "nanoe": 1,
                "nanoeG": 1,
            },
        )
        added = []
        await climate.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            added.extend,
        )
        self.assertEqual(len(added), 1)
        entity = added[0]
        self.assertEqual(entity.hvac_mode, HVACMode.FAN_ONLY)
        self.assertIn(HVACMode.FAN_ONLY, entity.hvac_modes)

        # Selecting FAN_ONLY writes runStatus=1 + runMode=6 (safe RMW keys),
        # matching the official app's nanoe-mode command.
        coord.async_set_fields = AsyncMock()
        await entity.async_set_hvac_mode(HVACMode.FAN_ONLY)
        coord.async_set_fields.assert_awaited_once_with({"runStatus": 1, "runMode": 6})

        # Unknown wire values must still fall back to the default mode.
        coord.data["runMode"] = 99
        self.assertEqual(entity.hvac_mode, HVACMode.COOL)

    async def test_ducted_ac_0900_filters_out_of_range_target_temperature(self):
        # Official 0900/AirconET js/index.js hides dry-mode preset sentinels
        # outside 32..60 (16..30°C), e.g. setTemperature=192 (0xC0 -> 96.0°C)
        # reported in dry and fan_only modes (Refs #23).
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_AC_DUCTED_0900,
            "AABBCCDDEEFF_0900_6845",
            "AirconET",
            name="次卧风管机",
            data={
                "runStatus": 1,
                "runMode": 2,  # dry
                "setTemperature": 192,
                "inhaleTemperature": 19,  # 9.5°C
                "windSet": 10,
            },
        )
        added = []
        await climate.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            added.extend,
        )
        entity = added[0]
        self.assertEqual(entity.hvac_mode, HVACMode.DRY)
        self.assertIsNone(entity.target_temperature)
        self.assertEqual(entity.current_temperature, 9.5)

        coord.data["runMode"] = 6  # fan_only with leftover sentinel 192
        self.assertIsNone(entity.target_temperature)

        # Out-of-range low and sentinel values must also return None.
        for bad_raw in (0, 30, 62, 192, 255, 65535):
            coord.data["setTemperature"] = bad_raw
            self.assertIsNone(entity.target_temperature, f"Expected None for raw={bad_raw}")

        # Valid boundaries (16.0°C and 30.0°C) remain exposed.
        coord.data["runMode"] = 3
        coord.data["setTemperature"] = 32
        self.assertEqual(entity.target_temperature, 16.0)
        coord.data["setTemperature"] = 60
        self.assertEqual(entity.target_temperature, 30.0)

    async def test_split_ac_0900_inverted_power_and_ascii_codes(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_AC_SPLIT_0900,
            "AABBCCDDEEFF_0900_2",
            "AirconCommon-2024-03",
            name="主卧空调",
            data={
                "runStatus": 48,  # '0' = ON
                "runMode": 66,  # cool
                "setTemperature": 52,  # 26.0C
                "windSet": 50,  # 40%
                "inhaleTemperature": 54,
                "lampEx": 1,
                "lamp": 0,  # inverted 0=ON
                "leftType": 1,
                "orientationWindSet": 64,
                "alarmCode": 0,
            },
        )
        added = []
        await climate.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            added.extend,
        )
        entity = added[0]
        self.assertEqual(entity.hvac_mode, HVACMode.COOL)
        self.assertEqual(entity.fan_mode, "40%")
        self.assertEqual(entity.target_temperature, 26.0)

        coord.async_set_fields = AsyncMock()
        await entity.async_turn_off()
        coord.async_set_fields.assert_awaited_once_with({"buzzer": 1, "runStatus": 49})

        # Verify inverted lamp switch
        sw_added = []
        await switch.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            sw_added.extend,
        )
        lamp_sw = next(s for s in sw_added if s.unique_id.endswith("_lamp"))
        self.assertTrue(lamp_sw.is_on)

    async def test_split_ac_0900_temptype_zero_and_inhale_128_sentinel(self):
        # CS-CA50K410N (AirconCommon-2024-01, Refs #36) reports tempType=0
        # (1°C integer setTemperature), setTemperature=30, inhaleTemperature=128.
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_AC_SPLIT_0900,
            "AABBCCDDEEFF_0900_CS-CA50K410N",
            "AirconCommon-2024-01",
            name="餐厅空调",
            data={
                "runStatus": 48,
                "runMode": 67,
                "setTemperature": 30,
                "windSet": 65,
                "inhaleTemperature": 128,
                "tempType": 0,
            },
        )
        added = []
        await climate.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            added.extend,
        )
        entity = added[0]
        self.assertEqual(entity.target_temperature_step, 1.0)
        self.assertEqual(entity.target_temperature, 30.0)
        self.assertIsNone(entity.current_temperature)

        coord.async_set_fields = AsyncMock()
        await entity.async_set_temperature(temperature=25.0)
        coord.async_set_fields.assert_awaited_once_with(
            {"buzzer": 1, "setTemperature": 25}
        )

        # Dry-mode preset codes (64..68) remain hidden outside [16, 30].
        coord.data["setTemperature"] = 64
        self.assertIsNone(entity.target_temperature)

        # Sensor platform must also filter 128 (0x80) instead of reporting 64.0°C.
        sensors = []
        await sensor.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            sensors.extend,
        )
        self.assertFalse(
            any(s.unique_id.endswith("_intake_temperature") for s in sensors)
        )

        # tempType=1 (and missing tempType) keep 0.5°C scaling and step.
        coord.data["tempType"] = 1
        coord.data["setTemperature"] = 51
        coord.data["inhaleTemperature"] = 52
        self.assertEqual(entity.target_temperature_step, 0.5)
        self.assertEqual(entity.target_temperature, 25.5)
        self.assertEqual(entity.current_temperature, 26.0)
        coord.async_set_fields.reset_mock()
        await entity.async_set_temperature(temperature=21.5)
        coord.async_set_fields.assert_awaited_once_with(
            {"buzzer": 1, "setTemperature": 43}
        )

        del coord.data["tempType"]
        self.assertEqual(entity.target_temperature_step, 0.5)
        self.assertEqual(entity.target_temperature, 25.5)

    async def test_erv_creates_no_climate_entity(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_MID_ERV,
            "AABBCCDDEEFF_0800_1",
            "MIDERV02",
        )
        added = []
        await climate.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            added.extend,
        )
        self.assertEqual(added, [])


class Humidifier0840Tests(unittest.IsolatedAsyncioTestCase):
    async def test_humidifier_sparse_payload_excludes_th1(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_HUMIDIFIER_0840,
            "9C1221D225B3_0840_Aircle-17-05",
            "Aircle-17-05",
            name="书房加湿器",
            data={
                "runSta": 1,
                "runningMode": 2,
                "humidSet": 6,  # 6*5+30 = 60%
                "raHumC": 48,
                "windVoSet": 2,
                "waterCheck": 2,
                "filPer": 85,
                "childLock": 0,
                "tH1": 99,
            },
        )
        added = []
        await humidifier.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            added.extend,
        )
        self.assertEqual(len(added), 1)
        ent = added[0]
        self.assertTrue(ent.is_on)
        self.assertEqual(ent.mode, "智能恒湿")
        self.assertEqual(ent.target_humidity, 60)
        self.assertEqual(ent.current_humidity, 48)

        posted = []

        class Response:
            async def json(self):
                return {"results": {}}

        class Session:
            async def post(self, url, json=None, headers=None, ssl=None):
                posted.append((url, json, headers))
                return Response()

        with patch.object(coordinator_mod, "async_get_clientsession", lambda hass: Session()), \
                patch.object(coordinator_mod.asyncio, "sleep", AsyncMock()):
            await ent.async_set_humidity(55)

        self.assertEqual(len(posted), 1)
        url, body, _ = posted[0]
        self.assertTrue(url.endswith("/ADevSetStatusHumi"))
        self.assertEqual(body["params"]["humidSet"], 5)
        self.assertEqual(body["params"]["deviceId"], "9C1221D225B3_0840_Aircle-17-05")
        self.assertNotIn("tH1", body["params"])
        self.assertEqual(ent.target_humidity, 55)


class Fridge0100Tests(unittest.IsolatedAsyncioTestCase):
    async def test_fridge16_entities_and_snapshot(self):
        data = dict(PCTempSet=4, FCTempSet=-22, SCB1TempSet=-20, SCB2TempSet=-21,
                    SCB1ModeCur=0, SCB2ModeCur=0, WCModeCur=0, waterLack=1,
                    SCB2TempCur=-19, SCS1TempSet=0, SCS1TempCur=0)
        d = make_coordinator(const.DEVICE_SUBTYPE_FRIDGE_0100,
                             "AABBCCDDEEFF_0100_Fridge-16", "Fridge-16", data=data)
        account = SimpleNamespace(coordinators={d.device_id: d})
        entities = []
        for platform in (number, sensor, select, binary_sensor):
            await platform.async_setup_entry(account, FakeEntry(), entities.extend)
        by_id = {e.unique_id.removeprefix(f"panasonic_{d.device_id}_"): e for e in entities}
        self.assertNotIn("scs1_temp_set", by_id)
        self.assertNotIn("scs1_temp_cur", by_id)
        self.assertEqual(by_id["scb2_temp_cur"].native_value, -19)
        self.assertEqual(by_id["scb2_temp_set_val"].native_value, -21)
        self.assertEqual(by_id["scb2_temp_set"].native_min_value, -22)
        self.assertEqual(by_id["wc_mode"].current_option, "蔬果保鲜")
        self.assertTrue(by_id["water_lack"].is_on)
        self.assertEqual(by_id["water_lack"].translation_key, "water_lack")
        d._fetch_status = AsyncMock(return_value=data)
        client = MagicMock()
        client.post = AsyncMock()
        client.post.return_value.json = AsyncMock(return_value={"results": {"todoId": 1}})
        with patch.object(d, "_get_clientsession", return_value=client):
            await d.async_send_command({"SCB2TempSet": -18}, refresh=False)
            params = client.post.call_args.kwargs["json"]["params"]
            self.assertEqual(params["SCB2TempSet"], -18)
            self.assertEqual(params["SCB1TempSet"], -20)
            self.assertEqual(params["SCS1TempSet"], 0)
            self.assertNotIn("SCB2TempCur", params)
            d._fetch_status.return_value = {**data, "SCB2ModeCur": 2}
            with self.assertRaises(ValueError):
                await d.async_send_command({"SCB2TempSet": -17}, refresh=False)
            client.post.assert_awaited_once()

    async def test_fridge_numbers_switches_binary_sensors_and_rmw_set(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_FRIDGE_0100,
            "AABBCCDDEEFF_0100_Fridge-42",
            "Fridge-42",
            name="厨房冰箱",
            data={
                "PCTempCur": 4,
                "PCTempSet": 4,
                "FCTempCur": -18,
                "FCTempSet": -18,
                "SCB1TempCur": -3,
                "SCB1TempSet": -3,
                "SCB1ExtraMode": 0,
                "nanoe": 1,
                "quickFreeze": 0,
                "PCGate1": 0,
                "gateAlarm": 1,
            },
        )
        nums = []
        await number.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            nums.extend,
        )
        by_uid = {n.unique_id: n for n in nums}
        scb1 = by_uid["panasonic_AABBCCDDEEFF_0100_Fridge-42_scb1_temp_set"]
        self.assertTrue(scb1.available)
        self.assertEqual(scb1.native_min_value, -18.0)

        # When SCB1ExtraMode != 0 (preset active), direct temp number disables.
        coord._last_params["SCB1ExtraMode"] = 1
        self.assertFalse(scb1.available)

        # Verify binary sensors
        bs_added = []
        await binary_sensor.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            bs_added.extend,
        )
        bs_by_uid = {b.unique_id: b for b in bs_added}
        self.assertFalse(bs_by_uid["panasonic_AABBCCDDEEFF_0100_Fridge-42_pc_gate_1"].is_on)
        self.assertTrue(bs_by_uid["panasonic_AABBCCDDEEFF_0100_Fridge-42_gate_alarm"].is_on)

        # Verify SET hits FDevSetStatusInfo (never Mqtt)
        posted = []

        class Response:
            async def json(self):
                return {"results": dict(coord._last_params)}

        class Session:
            async def post(self, url, json=None, headers=None, ssl=None):
                posted.append((url, json))
                return Response()

        pc_num = by_uid["panasonic_AABBCCDDEEFF_0100_Fridge-42_pc_temp_set"]
        with patch.object(coordinator_mod, "async_get_clientsession", lambda hass: Session()), \
                patch.object(coordinator_mod.asyncio, "sleep", AsyncMock()):
            await pc_num.async_set_native_value(3)

        set_calls = [item for item in posted if item[0].endswith("/FDevSetStatusInfo")]
        self.assertEqual(len(set_calls), 1)
        self.assertEqual(set_calls[0][1]["params"]["PCTempSet"], 3)


class LaundryAndKnobTests(unittest.IsolatedAsyncioTestCase):
    async def test_washer_0600_snapshot_and_remote_gating(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_WASHER_0600,
            "AABBCCDDEEFF_0600_03-03",
            "32",
            name="阳台洗衣机",
            data={
                "runingStage": 2,
                "runingStatus": 1,
                "program": 1,
                "timeRemaining": 35,
                "washCycleOrg": 1,
                "rinseCycleOrg": 2,
                "spinCycleOrg": 1,
                "remoteStatus": 0,
                "doorStatus": 0,
            },
        )
        btns = []
        await button.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            btns.extend,
        )
        start_btn = next(b for b in btns if b.unique_id.endswith("_start"))
        # Remote control disabled -> unavailable
        self.assertFalse(start_btn.available)

        coord._last_params["remoteStatus"] = 1
        self.assertTrue(start_btn.available)

        posted = []

        class Response:
            async def json(self):
                return {"results": dict(coord._last_params)}

        class Session:
            async def post(self, url, json=None, headers=None, ssl=None):
                posted.append((url, json, headers))
                return Response()

        with patch.object(coordinator_mod, "async_get_clientsession", lambda hass: Session()), \
                patch.object(coordinator_mod.asyncio, "sleep", AsyncMock()):
            await start_btn.async_press()

        set_calls = [item for item in posted if item[0].endswith("/WDevSetStatusInfoCommon")]
        self.assertEqual(len(set_calls), 1)
        _, body, headers = set_calls[0]
        self.assertEqual(headers["xtoken"], "SSID=ssid-token")
        self.assertEqual(body["params"]["runingStatus"], 1)
        self.assertEqual(body["params"]["startType"], 1)
        self.assertEqual(body["params"]["rinseCycle"], 2)

    async def test_washer_0600_remaining_time_and_temp_mapping(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_WASHER_0600,
            "AABBCCDDEEFF_0600_03-03",
            "32",
            name="阳台洗衣机",
            data={
                "runingStage": 2,
                "runingStatus": 1,
                "program": 1,
                "runingTimeResidual": 42,
                "temperature": 2,
            },
        )
        sensors = []
        await sensor.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            sensors.extend,
        )
        remaining = next(s for s in sensors if s.unique_id.endswith("_time_remaining"))
        temp = next(s for s in sensors if s.unique_id.endswith("_temperature"))
        self.assertEqual(remaining.native_value, 42)
        self.assertEqual(temp.native_value, "40℃")
        self.assertFalse(hasattr(temp, "_attr_device_class"))
        self.assertFalse(hasattr(temp, "_attr_native_unit_of_measurement"))

        coord.data["temperature"] = 0
        self.assertEqual(temp.native_value, "冷水")
        coord.data["temperature"] = 4
        self.assertEqual(temp.native_value, "60℃")
        coord.data["temperature"] = 9
        self.assertEqual(temp.native_value, "95℃")

    async def test_knob_0630_sparse_find(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_KNOB_0630,
            "AABBCCDDEEFF_0630_03-03",
            "45",
            name="投放旋钮",
            data={"electricity": 88, "chargeStatus": 0, "adsorbedStatus": 1, "knobOfflineStatus": 0},
        )
        btns = []
        await button.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            btns.extend,
        )
        self.assertEqual(len(btns), 1)
        posted = []

        class Response:
            async def json(self):
                return {"results": {}}

        class Session:
            async def post(self, url, json=None, headers=None, ssl=None):
                posted.append((url, json))
                return Response()

        with patch.object(coordinator_mod, "async_get_clientsession", lambda hass: Session()), \
                patch.object(coordinator_mod.asyncio, "sleep", AsyncMock()):
            await btns[0].async_press()

        self.assertEqual(len(posted), 1)
        self.assertTrue(posted[0][0].endswith("/WDevSetKnobStatus"))
        self.assertEqual(posted[0][1]["params"], {"findStatus": 1})


class PurifierAndCompatibilityTests(unittest.IsolatedAsyncioTestCase):
    async def test_vxr110c_purifier_fan_and_inverted_nanoe(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_PURIFIER_VXR110C,
            "AABBCCDDEEFF_0810_VXR110C",
            "F-VXR110C",
            name="卧室净化器",
            data={
                "runSta": 1,
                "runM": 12,
                "airVo": 2,
                "nanoe": 0,  # inverted 0=ON
                "humidification": 1,
                "pm25Quti": 19,
                "humiCur": 52,
                "filterTimeLeft": 90,
            },
        )
        sws = []
        await switch.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            sws.extend,
        )
        nanoe_sw = next(s for s in sws if s.unique_id.endswith("_nanoe"))
        self.assertTrue(nanoe_sw.is_on)
        coord.async_set_field = AsyncMock()
        await nanoe_sw.async_turn_off()
        coord.async_set_field.assert_awaited_once_with("nanoe", 1)

    async def test_unsupported_category_creates_zero_control_entities(self):
        mixin = config_flow.PanasonicDiscoveryMixin()
        devices = {
            "AABBCCDDEEFF_0800_1": {"deviceName": "新风", "devSubTypeId": "ERV-01"},
            "AABBCCDDEEFF_0200_RC1": {"deviceName": "电饭煲", "devSubTypeId": "RC-01"},
        }
        defaults = mixin._default_selected_device_ids(devices)
        self.assertEqual(defaults, ["AABBCCDDEEFF_0800_1"])
        self.assertIn("暂未适配", mixin._device_choice_label("AABBCCDDEEFF_0200_RC1", devices["AABBCCDDEEFF_0200_RC1"]))

        coord = make_coordinator(
            const.DEVICE_SUBTYPE_UNSUPPORTED,
            "AABBCCDDEEFF_0200_RC1",
            "RC-01",
            name="电饭煲",
        )
        fans = []
        await fan.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            fans.extend,
        )
        self.assertEqual(fans, [])

    async def test_legacy_erv_unique_ids_unchanged(self):
        coord = make_coordinator(
            const.DEVICE_SUBTYPE_LD6C,
            "AABBCCDDEEFF_0800_LD6C",
            "LD6C",
            name="客厅新风",
            data={"runSta": 1, "runM": 1, "airVo": 1, "holM": 0, "breathLight": 1, "oaPMC": 12},
        )
        acct = SimpleNamespace(coordinators={coord.device_id: coord})
        entry = FakeEntry()

        fans, selects, switches, lights, sensors = [], [], [], [], []
        await fan.async_setup_entry(acct, entry, fans.extend)
        await select.async_setup_entry(acct, entry, selects.extend)
        await switch.async_setup_entry(acct, entry, switches.extend)
        await light.async_setup_entry(acct, entry, lights.extend)
        await sensor.async_setup_entry(acct, entry, sensors.extend)

        self.assertEqual(fans[0].unique_id, "panasonic_AABBCCDDEEFF_0800_LD6C")
        self.assertIn("panasonic_AABBCCDDEEFF_0800_LD6C_run_mode", {e.unique_id for e in selects})
        self.assertIn("panasonic_AABBCCDDEEFF_0800_LD6C_holiday", {e.unique_id for e in switches})
        self.assertIn("panasonic_AABBCCDDEEFF_0800_LD6C_breath_light", {e.unique_id for e in lights})
        self.assertIn("panasonic_AABBCCDDEEFF_0800_LD6C_oa_pm25", {e.unique_id for e in sensors})

    async def test_in_app_diagnostic_sensors_and_ha_hook_exports(self):
        from datetime import datetime, timezone
        from homeassistant.helpers.entity import EntityCategory

        diagnostics_mod = _load_package_module("diagnostics", "diagnostics.py")
        self.assertTrue(hasattr(diagnostics_mod, "async_get_config_entry_diagnostics"))
        self.assertTrue(hasattr(diagnostics_mod, "async_get_device_diagnostics"))

        yuba_coord = make_coordinator(
            const.DEVICE_SUBTYPE_YUBA,
            "AABBCCDDEEFF_0820_Aircle-05-15",
            "RB20VL1",
            name="主卫浴霸",
            data={"runM": 0x25, "lightSet": 0},
        )
        unsupported_coord = make_coordinator(
            const.DEVICE_SUBTYPE_UNSUPPORTED,
            "112233445566_0200_RC1",
            "RC-01",
            name="电饭煲",
        )
        acct = SimpleNamespace(
            coordinators={
                yuba_coord.device_id: yuba_coord,
                unsupported_coord.device_id: unsupported_coord,
            }
        )
        sensors = []
        await sensor.async_setup_entry(acct, FakeEntry(), sensors.extend)

        by_uid = {e.unique_id: e for e in sensors}
        proto_yuba = by_uid["panasonic_AABBCCDDEEFF_0820_Aircle-05-15_protocol_diagnostics"]
        comm_yuba = by_uid["panasonic_AABBCCDDEEFF_0820_Aircle-05-15_comm_diagnostics"]
        proto_unsup = by_uid["panasonic_112233445566_0200_RC1_protocol_diagnostics"]

        self.assertEqual(proto_yuba.entity_category, EntityCategory.DIAGNOSTIC)
        self.assertEqual(comm_yuba.entity_category, EntityCategory.DIAGNOSTIC)
        self.assertEqual(proto_yuba.native_value, "YUBA（协议已验证·待实机确认）")
        self.assertEqual(proto_unsup.native_value, "暂未适配（品类 0200）")

        self.assertEqual(comm_yuba.native_value, "等待首次轮询")
        yuba_coord._last_status_ok = datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(comm_yuba.native_value, "正常")
        yuba_coord._last_command_error = "cloud error\ncode 4102"
        self.assertEqual(comm_yuba.native_value, "控制异常：cloud error code 4102")
        yuba_coord._last_status_error = "timeout"
        self.assertEqual(comm_yuba.native_value, "轮询异常：timeout")

    async def test_yuba_jdbqvl2_auto_migrates_from_cabinet_and_exposes_light(self):
        coord = make_coordinator(
            "CABINET",
            "AABBCCDDEEFF_0820_Aircle-05-15",
            "JDBQVL2",
            name="主卫浴霸",
            data={"runM": 0, "lightSet": 0, "timeSet": 0, "alarmStatus": 0},
        )
        pinned = coord._pinned_subtype()
        self.assertEqual(pinned, const.DEVICE_SUBTYPE_YUBA_JDBQVL2)
        coord._apply_protocol(pinned)
        self.assertEqual(coord.device_subtype, const.DEVICE_SUBTYPE_YUBA_JDBQVL2)
        self.assertTrue(coord._uses_status_all)
        lights = []
        await light.async_setup_entry(
            SimpleNamespace(coordinators={coord.device_id: coord}),
            FakeEntry(),
            lights.extend,
        )
        self.assertEqual(len(lights), 1)
        self.assertTrue(lights[0].unique_id.endswith("_light"))
        self.assertFalse(lights[0].is_on)

    async def test_ducted_ac_nanoe_capability_exempt_for_airconet_devtype_1_and_3(self):
        # Official 0900/AirconET common_contents.js: DEV_TYPE_02 (e.g. 6789/6792)
        # and DEV_TYPE_04 (6795) always expose nanoe even when nanoeModule is 0 or absent.
        for device_id, data in (
            ("AABBCCDDEEFF_0900_6792", {"runStatus": 0, "nanoe": 0, "nanoeModule": 0}),
            ("AABBCCDDEEFF_0900_6789", {"runStatus": 0, "nanoe": 0}),
            ("AABBCCDDEEFF_0900_6795", {"runStatus": 0, "nanoe": 1, "nanoeModule": 0}),
        ):
            coord = make_coordinator(
                const.DEVICE_SUBTYPE_AC_DUCTED_0900,
                device_id,
                "AirconET",
                name="风管机",
                data=data,
            )
            sws = []
            await switch.async_setup_entry(
                SimpleNamespace(coordinators={coord.device_id: coord}),
                FakeEntry(),
                sws.extend,
            )
            uids = {s.unique_id for s in sws}
            self.assertIn(f"panasonic_{device_id}_nanoe", uids)

        # DEV_TYPE_03 (e.g. 6845) still requires nanoeModule != 0.
        coord_off = make_coordinator(
            const.DEVICE_SUBTYPE_AC_DUCTED_0900,
            "AABBCCDDEEFF_0900_6845",
            "AirconET",
            name="次卧风管机",
            data={"runStatus": 0, "nanoe": 0, "nanoeModule": 0},
        )
        sws_off = []
        await switch.async_setup_entry(
            SimpleNamespace(coordinators={coord_off.device_id: coord_off}),
            FakeEntry(),
            sws_off.extend,
        )
        self.assertNotIn(
            "panasonic_AABBCCDDEEFF_0900_6845_nanoe",
            {s.unique_id for s in sws_off},
        )

        coord_on = make_coordinator(
            const.DEVICE_SUBTYPE_AC_DUCTED_0900,
            "AABBCCDDEEFF_0900_6845",
            "AirconET",
            name="次卧风管机",
            data={"runStatus": 1, "nanoe": 1, "nanoeModule": 1},
        )
        sws_on = []
        await switch.async_setup_entry(
            SimpleNamespace(coordinators={coord_on.device_id: coord_on}),
            FakeEntry(),
            sws_on.extend,
        )
        self.assertIn(
            "panasonic_AABBCCDDEEFF_0900_6845_nanoe",
            {s.unique_id for s in sws_on},
        )


class CommunityAdapterTests(unittest.IsolatedAsyncioTestCase):
    def initialized_device(self, device_id, subtype, sub_id):
        cfg = {const.CONF_TOKEN: "mock", const.CONF_DEVICE_SUBTYPE: subtype,
               const.CONF_DEV_SUB_TYPE_ID: sub_id}
        entry = SimpleNamespace(data={const.CONF_DEVICES: {device_id: cfg}})
        return coordinator_mod.PanasonicDeviceCoordinator(
            MagicMock(), entry, FakeAccount(), device_id, cfg
        )

    async def test_missing_operating_status_fails_closed(self):
        d = self.initialized_device("AABBCCDDEEFF_0600_03-03", "WASHER_0600", "32")
        d._request_status = AsyncMock(return_value={"results": {
            "remoteStatus": 1, "runingStage": 1, "program": 1, "washTime": 30,
        }})
        with patch.object(d, "_get_clientsession") as session, self.assertRaises(ValueError):
            await d.async_send_command({"washTime": 20})
        session.assert_not_called()
        self.assertNotIn("runingStatus", d.data)

    async def test_poll_crossing_wh_write(self):
        import asyncio
        d = self.initialized_device("AABBCCDDEEFF_0900_02", "AC_DUCTED_0900", "AirconWH-2022-02")
        self.assertNotIn("highCool", d._safe_control_keys)
        started, resume = asyncio.Event(), asyncio.Event()

        async def read(protocol):
            if not started.is_set():
                started.set()
                await resume.wait()
            return {"results": {"runStatus": 48, "runMode": 66, "windSet": 65,
                                "setTemperature": 24, "scene": 65, "elecHeat": 1}}

        d._request_status = read
        d.async_set_updated_data = MagicMock()
        client = MagicMock()
        client.post = AsyncMock()
        client.post.return_value.json = AsyncMock(return_value={"results": {"todoId": 1}})
        async with asyncio.timeout(3):
            poll = asyncio.create_task(d._async_update_data())
            await started.wait()
            with patch.object(d, "_get_clientsession", return_value=client):
                await d.async_send_command({"windSet": 50}, refresh=False)
            resume.set()
            self.assertEqual((await poll)["windSet"], 50)
        client.post.assert_awaited_once()
        params = client.post.await_args_list[0].kwargs["json"]["params"]
        self.assertNotIn("elecHeat", params)
        self.assertNotIn("scene", params)

    async def test_register_native_entity_action(self):
        from datetime import timedelta
        import logging
        from homeassistant.core import HomeAssistant
        from homeassistant.helpers import entity_platform, service
        import voluptuous as vol

        hass = HomeAssistant(".")
        action = climate.preset
        if hasattr(service, "async_register_platform_entity_service"):
            action.register(hass)
        else:
            platform = entity_platform.EntityPlatform(
                hass=hass, logger=logging.getLogger(__name__), domain="climate",
                platform_name=const.DOMAIN, platform=None, scan_interval=timedelta(seconds=30),
                entity_namespace=None,
            )
            token = entity_platform.current_platform.set(platform)
            try:
                action.register_legacy()
            finally:
                entity_platform.current_platform.reset(token)
        self.assertTrue(hass.services.has_service(const.DOMAIN, "apply_preset"))
        with self.assertRaises(vol.Invalid):
            await hass.services.async_call(const.DOMAIN, "apply_preset", {
                "entity_id": "climate.example", "temperature": 100,
            }, blocking=True)

    async def test_tb30_light_and_ventilation(self):
        d = make_coordinator("YUBA_TB30KL1", "AABBCCDDEEFF_0820_Aircle-05-07", "TB30KL1",
                             data={"lightSet": 2, "remAirHighTimeSet": 12})
        self.assertEqual(d._pinned_subtype(), "YUBA_TB30KL1")
        lamp = light.PanasonicYubaLight(d)
        self.assertTrue(lamp.is_on)
        session = MagicMock()
        session.post = AsyncMock()
        session.post.return_value.json = AsyncMock(return_value={"results": {"todoId": 1}})
        with patch.object(d, "_get_clientsession", return_value=session), \
                patch.object(coordinator_mod.asyncio, "sleep", AsyncMock()):
            await lamp.async_turn_on()
            await d.async_set_run_mode(d._run_mode_to_option[6])
        first, second = session.post.await_args_list
        self.assertEqual(first.kwargs["json"]["params"]["lightSet"], 2)
        self.assertEqual(first.kwargs["json"]["params"]["runningMode"], 255)
        self.assertEqual(second.kwargs["json"]["params"], {
            **d._control_params, "runningMode": 6, "timeSet": 12,
        })

    async def test_subtype_scoped_wash_controls(self):
        for subtype, expected in (("32", 1), ("320", 0)):
            d = make_coordinator("WASHER_0600", "AABBCCDDEEFF_0600_03-03", subtype,
                                 data={"remoteStatus": 1, "runingStage": 1, "runingStatus": 0,
                                       "rinseTime": 2, "program": 1})
            numbers = []
            await number.async_setup_entry(SimpleNamespace(coordinators={d.device_id: d}),
                                           FakeEntry(), numbers.extend)
            self.assertEqual(len(numbers), expected)
            if expected:
                self.assertTrue(numbers[0].available)
                d.data["remoteStatus"] = 0
                self.assertFalse(numbers[0].available)

    async def test_wh_migrates_ducted_and_has_no_weekly_timer(self):
        d = make_coordinator("AC_DUCTED_0900", "AABBCCDDEEFF_0900_02", "AirconWH-2022-02")
        self.assertEqual(d._pinned_subtype(), "AC_SPLIT_0900")
        d._request_status = AsyncMock(return_value={"results": {
            "runStatus": 48, "runMode": 66, "setTemperature": 25, "windSet": 65,
        }})
        await d._fetch_status()
        self.assertEqual(d.device_subtype, "AC_SPLIT_0900")
        self.assertEqual(climate.PanasonicClimateEntity(d).target_temperature, 25)
        switches = []
        await switch.async_setup_entry(SimpleNamespace(coordinators={d.device_id: d}),
                                       FakeEntry(), switches.extend)
        self.assertFalse(any(s.unique_id.endswith("weekly_timer_enabled") for s in switches))


if __name__ == "__main__":
    unittest.main()
