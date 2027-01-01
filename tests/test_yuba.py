"""YUBA (category 0820 bathroom heater, issue #16) regression tests; cloud I/O mocked.

Run with Python 3.13 and homeassistant==2025.3.4 installed:
    python -m unittest discover -s tests -v
"""

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.exceptions import HomeAssistantError

from tests.test_account_data import _load_package_module

const = _load_package_module("const", "const.py")
erv = _load_package_module("erv", "erv.py")
config_flow = _load_package_module("config_flow", "config_flow.py")

package = sys.modules["custom_components.panasonic_smart_china"]
with patch.object(package, "get_account", lambda hass, entry: hass, create=True):
    fan = _load_package_module("fan", "fan.py")
    light = _load_package_module("light", "light.py")
    select = _load_package_module("select", "select.py")
    sensor = _load_package_module("sensor", "sensor.py")
    switch = _load_package_module("switch", "switch.py")


# Representative 0820 YUBA payload derived from official 0820/RB20VL1 JS
# (ADevGetStatusInfoFV54BA1C / statusAll).
YUBA_STATUS_ALL = {
    "runningMode": "37",  # 0x25 取暖
    "warmTempset": "1",
    "windDirectionSet": "1",
    "windKindSet": "1",
    "timeSet": "30",
    "timeHourLeft": "0",
    "timeMinuteLeft": "25",
    "lightSet": "1",
    "alarmStatus": "0",
    "offline": "0",
    "otaStatus": "0",
}

YUBA_GET_RESULTS = {
    "runningMode": 0x25,
    "warmTempset": 1,
    "windDirectionSet": 1,
    "windKindSet": 1,
    "timeSet": 30,
    "timeHourLeft": 0,
    "timeMinuteLeft": 25,
    "lightSet": 1,
    "alarmStatus": 0,
    "offline": 0,
    "otaStatus": 0,
}

# Representative 0830 air purifier statusAll (shares Aircle-* devSubTypeId
# prefix, but has none of the 0820 YUBA-specific fields).
AIR_PURIFIER_0830_STATUS_ALL = {
    "pm25": "18",
    "nanoe": "1",
    "humidify": "0",
    "alarmStatus": "0",
    "offline": "0",
}


class FakeAccount:
    usr_id = "user"
    ssid = "ssid-yuba"
    generation = 0

    def request_headers(self, use_xtoken=False):
        headers = {"Cookie": f"SSID={self.ssid}"}
        if use_xtoken:
            headers["xtoken"] = f"SSID={self.ssid}"
        return headers


def make_coordinator(
    subtype,
    dev_sub_type_id,
    device_id="AABBCCDDEEFF_0820_Aircle-05-15",
    device_name="主卫浴霸",
):
    coordinator = erv.PanasonicERVCoordinator.__new__(erv.PanasonicERVCoordinator)
    coordinator._hass = MagicMock()
    coordinator._entry = MagicMock()
    coordinator._account = FakeAccount()
    coordinator._device_id = device_id
    coordinator._token = "yuba-device-token"
    coordinator._device_name = device_name
    coordinator._dev_sub_type_id = dev_sub_type_id
    coordinator._apply_protocol(subtype)
    coordinator._last_params = coordinator._default_params.copy()
    coordinator._last_status_all_raw = {}
    coordinator._last_status_raw = {}
    coordinator._pre_sleep_run_mode = None
    coordinator._pre_sleep_air_volume = None
    coordinator._persist_detected_subtype = MagicMock()
    coordinator.data = coordinator._last_params
    coordinator.last_update_success = True
    return coordinator


class FakeEntityCoordinator:
    def __init__(self, data=None, subtype="YUBA", device_id="AABBCCDDEEFF_0820_Aircle-05-15"):
        self.data = data if data is not None else {}
        self.device_subtype = subtype
        self.device_id = device_id
        self.device_name = "主卫浴霸"
        self.ha_device_info = {
            "identifiers": {(const.DOMAIN, device_id)},
            "manufacturer": "Panasonic",
        }
        self.last_update_success = True
        self.async_set_field = AsyncMock()
        self.async_set_run_mode = AsyncMock()
        self.listeners = []
        protocol = const.SUPPORTED_ERV_SUBTYPES.get(subtype, {})
        self._protocol = protocol

    @property
    def supports_fan_entity(self):
        return self._protocol.get("supports_fan_entity", True)

    @property
    def supports_holiday_switch(self):
        return self._protocol.get("supports_holiday_switch", True)

    @property
    def supports_run_mode_select(self):
        return bool(self._protocol.get("option_to_run_mode"))

    @property
    def run_mode_options(self):
        return list(self._protocol.get("option_to_run_mode", {}).keys())

    @property
    def current_run_mode(self):
        raw = self.data.get("runM")
        try:
            key = int(raw)
        except (TypeError, ValueError):
            return None
        return self._protocol.get("run_mode_to_option", {}).get(key)

    @property
    def extra_selects(self):
        return tuple(self._protocol.get("extra_selects", ()))

    def field_value(self, key):
        return self.data.get(key)

    def supports_control_field(self, key):
        wire_key = self._protocol.get("set_field_name_map", {}).get(key, key)
        return wire_key in self._protocol.get("safe_control_keys", ())

    def async_add_listener(self, listener):
        self.listeners.append(listener)
        return lambda: self.listeners.remove(listener)

    def update(self, data, subtype=None):
        if subtype is not None:
            self.device_subtype = subtype
            self._protocol = const.SUPPORTED_ERV_SUBTYPES.get(subtype, {})
        self.data = data
        for listener in list(self.listeners):
            listener()


class YubaDetectionTests(unittest.TestCase):
    def test_aircle_prefix_plus_yuba_signature_detects_yuba(self):
        mixin = config_flow.PanasonicDiscoveryMixin()
        for dev_sub_type in ("Aircle-05-15", "aircle-05-15", "AIRCLE-99"):
            with self.subTest(dev_sub_type=dev_sub_type):
                detected = mixin._get_device_subtype(
                    "AABBCCDDEEFF_0820_Aircle-05-15",
                    {
                        "devSubTypeId": dev_sub_type,
                        "statusAll": dict(YUBA_STATUS_ALL),
                    },
                )
                self.assertEqual(detected, const.DEVICE_SUBTYPE_YUBA)

    def test_0830_air_purifier_aircle_is_not_detected_as_yuba(self):
        mixin = config_flow.PanasonicDiscoveryMixin()
        detected = mixin._get_device_subtype(
            "AABBCCDDEEFF_0830_Aircle-03-01",
            {
                "devSubTypeId": "Aircle-03-01",
                "statusAll": dict(AIR_PURIFIER_0830_STATUS_ALL),
            },
        )
        self.assertNotEqual(detected, const.DEVICE_SUBTYPE_YUBA)
        self.assertEqual(detected, const.DEVICE_SUBTYPE_AIR_CLEANER_0830)

        # Even if a 0830 purifier carries generic Info keys like runningMode /
        # airVolume, it must never be misclassified as YUBA.
        detected_with_generic = mixin._get_device_subtype(
            "AABBCCDDEEFF_0830_Aircle-03-01",
            {
                "devSubTypeId": "Aircle-03-01",
                "statusAll": {
                    **AIR_PURIFIER_0830_STATUS_ALL,
                    "runningMode": "1",
                    "airVolume": "2",
                },
            },
        )
        self.assertNotEqual(detected_with_generic, const.DEVICE_SUBTYPE_YUBA)

    def test_aircle_with_single_overlapping_key_is_not_yuba(self):
        mixin = config_flow.PanasonicDiscoveryMixin()
        detected = mixin._get_device_subtype(
            "AABBCCDDEEFF_0830_Aircle-03-01",
            {
                "devSubTypeId": "Aircle-03-01",
                "statusAll": {
                    "runningMode": "0",
                    "lightSet": "0",
                    "alarmStatus": "0",
                    "offline": "0",
                },
            },
        )
        self.assertNotEqual(detected, const.DEVICE_SUBTYPE_YUBA)

    def test_non_aircle_prefix_with_yuba_keys_is_rejected(self):
        mixin = config_flow.PanasonicDiscoveryMixin()
        detected = mixin._get_device_subtype(
            "AABBCCDDEEFF_0820_OTHER",
            {
                "devSubTypeId": "OTHER-01",
                "statusAll": dict(YUBA_STATUS_ALL),
            },
        )
        self.assertNotEqual(detected, const.DEVICE_SUBTYPE_YUBA)

    def test_no_model_substring_matching(self):
        mixin = config_flow.PanasonicDiscoveryMixin()
        for model in ("FV-JDBQVL2", "FV-RB20VL1", "FV-54BA1C"):
            with self.subTest(model=model):
                detected = mixin._get_device_subtype(
                    "AABBCCDDEEFF_0820_1",
                    {"deviceMNO": model, "devSubTypeId": "UNKNOWN-01", "statusAll": {}},
                )
                self.assertEqual(detected, const.DEVICE_SUBTYPE_AUTO)

    def test_yuba_signature_keys_disjoint_from_generic_fields(self):
        for generic in ("runningMode", "runningStatus", "alarmStatus", "offline"):
            self.assertNotIn(generic, const.YUBA_SIGNATURE_KEYS)


class YubaProbeTests(unittest.IsolatedAsyncioTestCase):
    async def test_existing_miderv_pinned_yuba_migrates_and_sends_xtoken(self):
        # Issue #16: FV-JDBQVL2 previously pinned to MIDERV/DCERV must migrate
        # to YUBA on poll, sending Info-family top-level identity + xtoken.
        coordinator = make_coordinator(const.DEVICE_SUBTYPE_MID_ERV, "Aircle-05-15")
        seen_yuba_requests = []

        class Response:
            def __init__(self, payload):
                self._payload = payload

            async def json(self):
                return self._payload

        class Session:
            async def post(self, url, json, headers, ssl):
                if url.endswith("ADevGetStatusInfoFV54BA1C"):
                    seen_yuba_requests.append((json, headers))
                    return Response({"results": dict(YUBA_GET_RESULTS)})
                if url.endswith("ADevGetStatusMidERV"):
                    return Response(
                        {
                            "results": {
                                "runSta": 0,
                                "runM": 0,
                                "preM": 0,
                                "autoSen": 0,
                                "coldF": 0,
                                "saSet": 0,
                                "HeatM": 0,
                            }
                        }
                    )
                if url.endswith("ADevGetStatusDCERV"):
                    # Even a 14-key DCERV placeholder response must not beat
                    # a verified Aircle + 0820-signature YUBA response.
                    return Response(
                        {
                            "results": {
                                "runM": 0,
                                **{key: 255 for key in const.DC_ERV_SIGNATURE_KEYS},
                            }
                        }
                    )
                return Response({"error": {"code": 4099, "message": "missing"}})

        with patch.object(erv, "async_get_clientsession", lambda hass: Session()):
            data = await coordinator._fetch_status()

        self.assertEqual(coordinator.device_subtype, const.DEVICE_SUBTYPE_YUBA)
        coordinator._persist_detected_subtype.assert_called_once_with(
            const.DEVICE_SUBTYPE_YUBA
        )
        self.assertEqual(len(seen_yuba_requests), 1)
        req_body, req_headers = seen_yuba_requests[0]
        self.assertEqual(req_body["usrId"], "user")
        self.assertEqual(req_body["deviceId"], "AABBCCDDEEFF_0820_Aircle-05-15")
        self.assertEqual(req_body["token"], "yuba-device-token")
        self.assertNotIn("params", req_body)
        self.assertEqual(req_headers["xtoken"], "SSID=ssid-yuba")

        self.assertEqual(data["runM"], 0x25)
        self.assertEqual(data["lightSet"], 1)
        self.assertEqual(data["timeSet"], 30)
        self.assertEqual(data["timeMinuteLeft"], 25)
        self.assertEqual(data["warmTempset"], 1)
        self.assertEqual(data["windKindSet"], 1)

    async def test_0830_purifier_rejected_even_if_endpoint_returns_generic_keys(self):
        coordinator = make_coordinator(
            const.DEVICE_SUBTYPE_AUTO,
            "Aircle-03-01",
            device_id="AABBCCDDEEFF_0830_Aircle-03-01",
        )

        async def endpoint(protocol):
            if protocol["get_url"].endswith("ADevGetStatusInfoFV54BA1C"):
                return {"results": {"runningMode": 0, "alarmStatus": 0, "offline": 0}}
            if protocol["get_url"].endswith("ADevGetStatusNeedsAP"):
                return {"results": {"runSta": 1, "raPMC": 18, "nanoe": 1}}
            if protocol["get_url"].endswith("ADevGetStatusSmallERV"):
                return {"results": {"runSta": 0, "filSet": 0, "oaFilExPM": 0}}
            return {"error": {"code": 4099}}

        coordinator._request_status_endpoint = endpoint
        await coordinator._fetch_status()
        self.assertNotEqual(coordinator.device_subtype, const.DEVICE_SUBTYPE_YUBA)

    async def test_erv_devices_never_probe_yuba_endpoint(self):
        for subtype, dev_sub_type_id in (
            (const.DEVICE_SUBTYPE_CABINET, "CABINET-01"),
            (const.DEVICE_SUBTYPE_ERV, "ERV-01"),
            (const.DEVICE_SUBTYPE_SMALL_ERV, "SMALLERV03"),
            (const.DEVICE_SUBTYPE_LD6C, "LD6C"),
        ):
            with self.subTest(subtype=subtype):
                coordinator = make_coordinator(
                    subtype, dev_sub_type_id, device_id="AABBCCDDEEFF_0800_1"
                )
                probed_urls = []

                async def endpoint(protocol, urls=probed_urls):
                    urls.append(protocol["get_url"])
                    if protocol["get_url"].endswith("ADevGetStatusSmallERV"):
                        return {"results": {"runSta": 0, "filSet": 0, "oaFilExPM": 0}}
                    return {"error": {"code": 4099}}

                coordinator._request_status_endpoint = endpoint
                await coordinator._fetch_status()
                self.assertFalse(
                    any("FV54BA1C" in url for url in probed_urls),
                    probed_urls,
                )

    async def test_jdbqvl2_status_all_only_skips_endpoint_and_maps_all_fields(self):
        # Issue #27: YUBA_JDBQVL2 sets get_url to UsrGetBindDevInfo; calling it
        # with a single-device payload returns error 4099 and drops all fields.
        coordinator = make_coordinator(
            const.DEVICE_SUBTYPE_YUBA_JDBQVL2, "JDBQVL2"
        )
        coordinator._request_status_endpoint = AsyncMock(
            side_effect=AssertionError("must not call _request_status_endpoint")
        )
        raw_status_all = {
            **{k: int(v) for k, v in YUBA_STATUS_ALL.items()},
            "warmTempSet": 2,
            "extraVendorFlag": 7,
        }
        raw_status_all.pop("warmTempset", None)
        coordinator._request_status_all = AsyncMock(return_value=raw_status_all)

        data = await coordinator._fetch_status()
        coordinator._request_status_endpoint.assert_not_called()
        coordinator._request_status_all.assert_awaited_once()
        self.assertEqual(data["runM"], 0x25)
        self.assertNotIn("runningMode", data)
        self.assertEqual(data["lightSet"], 1)
        self.assertEqual(data["timeSet"], 30)
        self.assertEqual(data["timeMinuteLeft"], 25)
        self.assertEqual(data["warmTempSet"], 2)
        self.assertEqual(data["extraVendorFlag"], 7)

        entity = light.PanasonicYubaLight(coordinator)
        self.assertTrue(entity.available)
        self.assertTrue(entity.is_on)

        coordinator._request_status_all = AsyncMock(return_value=None)
        self.assertIsNone(await coordinator._fetch_status())


class YubaCommandTests(unittest.IsolatedAsyncioTestCase):
    async def _send(self, coordinator, action):
        posted = []

        class Response:
            async def json(self):
                return {"results": {"todoId": 1}}

        class Session:
            async def post(self, url, json, headers, ssl):
                posted.append((url, json, headers))
                return Response()

        coordinator.async_set_updated_data = MagicMock()
        coordinator.async_request_refresh = AsyncMock()
        with (
            patch.object(erv, "async_get_clientsession", lambda hass: Session()),
            patch.object(erv.asyncio, "sleep", AsyncMock()),
        ):
            await action()
        return posted

    async def test_light_control_preserves_active_heating_mode(self):
        coordinator = make_coordinator(const.DEVICE_SUBTYPE_YUBA, "Aircle-05-15")
        coordinator._last_params = {
            **coordinator._default_params,
            "runM": 0x25,  # 取暖
            "lightSet": 0,
            "timeSet": 30,
        }
        coordinator.data = coordinator._last_params

        entity = light.PanasonicYubaLight(coordinator)
        self.assertFalse(entity.is_on)
        posted = await self._send(coordinator, entity.async_turn_on)

        self.assertEqual(len(posted), 1)
        url, body, headers = posted[0]
        self.assertTrue(url.endswith("/App/ADevSetStatusInfoFV54BA1C"))
        self.assertEqual(headers["xtoken"], "SSID=ssid-yuba")
        self.assertEqual(body["usrId"], "user")
        self.assertEqual(body["deviceId"], "AABBCCDDEEFF_0820_Aircle-05-15")
        self.assertEqual(body["token"], "yuba-device-token")

        expected_params = dict(const.YUBA_SET_DEFAULT_PARAMS, lightSet=1)
        self.assertEqual(body["params"], expected_params)
        self.assertEqual(len(body["params"]), 12)
        self.assertEqual(body["params"]["runningMode"], 255)
        self.assertEqual(body["params"]["timeSet"], 255)
        self.assertEqual(body["params"]["warmTempset"], 255)
        self.assertEqual(body["params"]["windDirectionSet"], 255)
        self.assertEqual(body["params"]["windKindSet"], 255)
        self.assertEqual(body["params"]["DIYnextStepNo"], 2)

        # Optimistic state updates lightSet while preserving 取暖 mode.
        self.assertEqual(coordinator.field_value("lightSet"), 1)
        self.assertEqual(coordinator.field_value("runM"), 0x25)
        self.assertEqual(coordinator.current_run_mode, const.RUN_MODE_HEAT)
        self.assertTrue(entity.is_on)

        posted_off = await self._send(coordinator, entity.async_turn_off)
        self.assertEqual(len(posted_off), 1)
        self.assertEqual(
            posted_off[0][1]["params"],
            dict(const.YUBA_SET_DEFAULT_PARAMS, lightSet=0),
        )
        self.assertEqual(coordinator.field_value("runM"), 0x25)
        self.assertFalse(entity.is_on)

    async def test_run_mode_commands_send_single_field_without_runsta(self):
        cases = (
            (const.RUN_MODE_STANDBY, 0x00),
            (const.RUN_MODE_HEAT, 0x25),
            (const.RUN_MODE_EXAIR, 0x26),
            (const.RUN_MODE_COOL_DRY, 0x28),
            (const.RUN_MODE_HEAT_DRY, 0x2A),
        )
        for option, wire_mode in cases:
            with self.subTest(option=option):
                coordinator = make_coordinator(
                    const.DEVICE_SUBTYPE_YUBA, "Aircle-05-15"
                )
                coordinator._last_params = {
                    **coordinator._default_params,
                    "runM": 0x00,
                    "lightSet": 1,
                }
                posted = await self._send(
                    coordinator,
                    lambda opt=option, coord=coordinator: coord.async_set_run_mode(opt),
                )
                self.assertEqual(len(posted), 1)
                params = posted[0][1]["params"]
                self.assertEqual(
                    params,
                    dict(const.YUBA_SET_DEFAULT_PARAMS, runningMode=wire_mode),
                )
                self.assertEqual(params["lightSet"], 255)
                self.assertNotIn("runSta", params)
                self.assertNotIn("runningStatus", params)
                # Switching run mode keeps lighting untouched.
                self.assertEqual(coordinator.field_value("lightSet"), 1)

    async def test_unverified_fields_are_read_only_and_never_sent(self):
        coordinator = make_coordinator(const.DEVICE_SUBTYPE_YUBA, "Aircle-05-15")
        for field in (
            "warmTempset",
            "windDirectionSet",
            "windKindSet",
            "DIYnextRunningMode",
            "DIYnextWarmTempset",
            "DIYnextwindDirectionSet",
            "DIYnextwindKindSet",
            "DIYnextTimeSet",
            "DIYnextStepNo",
        ):
            with self.subTest(field=field):
                self.assertFalse(coordinator.supports_control_field(field))
                posted_via_helper = await self._send(
                    coordinator,
                    lambda f=field, coord=coordinator: coord.async_set_field(f, 1),
                )
                self.assertEqual(posted_via_helper, [])
                posted_direct = await self._send(
                    coordinator,
                    lambda f=field, coord=coordinator: coord.async_send_command({f: 1}),
                )
                self.assertEqual(posted_direct, [])

    async def test_rb20vd1_migrates_from_54ba1c_and_pins_subtypes_cleanly(self):
        # Issue #28: RB20VD1 stored as YUBA_54BA1C must auto-migrate to YUBA.
        coordinator = make_coordinator(
            const.DEVICE_SUBTYPE_YUBA_54BA1C,
            "RB20VD1",
            device_id="AABBCCDDEEFF_0820_Aircle-05-03",
        )
        self.assertEqual(coordinator._pinned_subtype(), const.DEVICE_SUBTYPE_YUBA)
        coordinator._request_status_endpoint = AsyncMock(
            return_value={"results": {"runningMode": 0, "lightSet": 0, "timeSet": 12}}
        )
        await coordinator._fetch_status()
        self.assertEqual(coordinator.device_subtype, const.DEVICE_SUBTYPE_YUBA)
        coordinator._persist_detected_subtype.assert_called_once_with(
            const.DEVICE_SUBTYPE_YUBA
        )
        # Sibling 0820 protocols remain pinned to their own subtypes.
        self.assertEqual(
            make_coordinator(const.DEVICE_SUBTYPE_YUBA, "54BA1C")._pinned_subtype(),
            const.DEVICE_SUBTYPE_YUBA_54BA1C,
        )
        self.assertEqual(
            make_coordinator(const.DEVICE_SUBTYPE_YUBA, "JDBQVL2")._pinned_subtype(),
            const.DEVICE_SUBTYPE_YUBA_JDBQVL2,
        )

    async def test_run_mode_commands_echo_remembered_time_set(self):
        # Official 0820/RB20VL1 index.js setModeCallBack + Issue #28 RB20VD1 values.
        cases = (
            (const.RUN_MODE_STANDBY, 0x00, 255),
            (const.RUN_MODE_HEAT, 0x25, 12),
            (const.RUN_MODE_EXAIR, 0x26, 3),
            (const.RUN_MODE_COOL_DRY, 0x28, 16),
            (const.RUN_MODE_HEAT_DRY, 0x2A, 255),
        )
        for option, wire_mode, expected_time_set in cases:
            with self.subTest(option=option):
                coordinator = make_coordinator(
                    const.DEVICE_SUBTYPE_YUBA,
                    "RB20VD1",
                    device_id="AABBCCDDEEFF_0820_Aircle-05-03",
                )
                coordinator._last_params = {
                    **coordinator._default_params,
                    "runM": 0x00,
                    "remWarmTimeSet": 12,
                    "remAirHighTimeSet": 3,
                    "remCoolHighTimeSet": 16,
                    "remHotHighTimeSet": 255,
                }
                posted = await self._send(
                    coordinator,
                    lambda opt=option, coord=coordinator: coord.async_set_run_mode(opt),
                )
                self.assertEqual(len(posted), 1)
                params = posted[0][1]["params"]
                self.assertEqual(params["runningMode"], wire_mode)
                self.assertEqual(params["timeSet"], expected_time_set)
                self.assertNotIn("gasCheckSet", params)

    async def test_jdbqvl2_run_mode_commands_echo_remembered_fields(self):
        # Issue #27: 7 live device-level diagnostic dumps confirmed JDBQVL2
        # reports runningMode 0/3/4/5/6 (not RB20VL1's 0x25/0x26/0x28/0x2A).
        # Echo remembered per-mode fields from the 48-field status_all dump.
        rem_status = {
            "remVentilationTimeSet": 12,
            "remVentilationWindVoSet": 0,
            "remCoolDryTimeSet": 6,
            "remCoolDryWindDirec": 6,
            "remCoolDryWindKind": 1,
            "remHotDryTimeSet": 6,
            "remHotDryWindDirec": 6,
            "remHotDryWindKind": 1,
            "remNanoeTimeSet": 3,
        }
        cases = (
            (const.RUN_MODE_STANDBY, 0, {"timeSet": 255, "windDirectionSet": 255, "windKindSet": 255, "windVoSet": 255}),
            (const.RUN_MODE_EXAIR, 3, {"timeSet": 12, "windDirectionSet": 255, "windKindSet": 255, "windVoSet": 0}),
            (const.RUN_MODE_COOL_DRY, 4, {"timeSet": 6, "windDirectionSet": 6, "windKindSet": 1, "windVoSet": 255}),
            (const.RUN_MODE_HEAT_DRY, 5, {"timeSet": 6, "windDirectionSet": 6, "windKindSet": 1, "windVoSet": 255}),
            (const.RUN_MODE_NANOE, 6, {"timeSet": 3, "windDirectionSet": 6, "windKindSet": 2, "windVoSet": 255}),
        )
        for option, wire_mode, expected in cases:
            with self.subTest(option=option):
                coordinator = make_coordinator(
                    const.DEVICE_SUBTYPE_YUBA_JDBQVL2, "JDBQVL2"
                )
                coordinator._last_params = {
                    **coordinator._default_params,
                    **rem_status,
                    "runM": 0,
                }
                posted = await self._send(
                    coordinator,
                    lambda opt=option, coord=coordinator: coord.async_set_run_mode(opt),
                )
                self.assertEqual(len(posted), 1)
                params = posted[0][1]["params"]
                self.assertEqual(len(params), 13)
                self.assertEqual(params["runningMode"], wire_mode)
                for key, val in expected.items():
                    self.assertEqual(params[key], val)
                self.assertEqual(params["DIYnextStepNo"], 2)

        # Skip zero/sentinel remembered timeSet values safely; unverified 取暖 is ignored.
        coordinator = make_coordinator(const.DEVICE_SUBTYPE_YUBA_JDBQVL2, "JDBQVL2")
        coordinator._last_params = {
            **coordinator._default_params,
            "runM": 0,
            "remVentilationTimeSet": 0,
            "remCoolDryTimeSet": 255,
            "remCoolDryWindDirec": 6,
            "remCoolDryWindKind": 255,
        }
        posted = await self._send(
            coordinator, lambda: coordinator.async_set_run_mode(const.RUN_MODE_EXAIR)
        )
        self.assertEqual(posted[0][1]["params"]["runningMode"], 3)
        self.assertEqual(posted[0][1]["params"]["timeSet"], 255)
        for key in ("windDirectionSet", "windKindSet", "windVoSet"):
            self.assertEqual(posted[0][1]["params"][key], 255)
        posted = await self._send(
            coordinator, lambda: coordinator.async_set_run_mode(const.RUN_MODE_COOL_DRY)
        )
        self.assertEqual(posted[0][1]["params"]["runningMode"], 4)
        self.assertEqual(posted[0][1]["params"]["timeSet"], 255)
        self.assertEqual(posted[0][1]["params"]["windDirectionSet"], 6)
        self.assertEqual(posted[0][1]["params"]["windKindSet"], 255)
        self.assertEqual(posted[0][1]["params"]["windVoSet"], 255)
        posted_heat = await self._send(
            coordinator, lambda: coordinator.async_set_run_mode(const.RUN_MODE_HEAT)
        )
        self.assertEqual(posted_heat, [])

        # Power helpers use 换气 (3) and 待机 (0).
        posted_on = await self._send(coordinator, coordinator.async_turn_on)
        self.assertEqual(posted_on[0][1]["params"]["runningMode"], 3)
        posted_off = await self._send(coordinator, coordinator.async_turn_off)
        self.assertEqual(posted_off[0][1]["params"]["runningMode"], 0)

    async def test_jdbqvl2_ventilation_uses_only_valid_remembered_volume(self):
        for raw, expected in ((0, 0), (1, 1), ("1", 1), (255, 255), (99, 255),
                              (-1, 255), (None, 255), ("bad", 255), (0.5, 255)):
            with self.subTest(raw=raw):
                coord = make_coordinator(const.DEVICE_SUBTYPE_YUBA_JDBQVL2, "JDBQVL2")
                coord._last_params = {
                    **coord._default_params, "runM": 0, "windDirectionSet": 6,
                    "windKindSet": 1, "remVentilationTimeSet": 16,
                    "remVentilationWindVoSet": raw,
                }
                posted = await self._send(coord, coord.async_turn_on)
                self.assertEqual(len(posted), 1)
                params = posted[0][1]["params"]
                self.assertEqual(params["runningMode"], 3)
                self.assertEqual(params["timeSet"], 16)
                self.assertEqual(params["windVoSet"], expected)
                self.assertEqual(params["windDirectionSet"], 255)
                self.assertEqual(params["windKindSet"], 255)

    async def test_power_helpers_use_running_mode(self):
        coordinator = make_coordinator(const.DEVICE_SUBTYPE_YUBA, "Aircle-05-15")
        coordinator._last_params = {**coordinator._default_params, "runM": 0x00}
        self.assertFalse(coordinator.is_on)

        posted_on = await self._send(coordinator, coordinator.async_turn_on)
        self.assertEqual(len(posted_on), 1)
        self.assertEqual(posted_on[0][1]["params"]["runningMode"], 0x26)
        self.assertTrue(coordinator.is_on)

        posted_off = await self._send(coordinator, coordinator.async_turn_off)
        self.assertEqual(len(posted_off), 1)
        self.assertEqual(posted_off[0][1]["params"]["runningMode"], 0x00)
        self.assertFalse(coordinator.is_on)


class YubaEntityTests(unittest.IsolatedAsyncioTestCase):
    async def _setup(self, platform, coordinators):
        account = SimpleNamespace(
            coordinators={item.device_id: item for item in coordinators}
        )
        cleanup = []
        entry = SimpleNamespace(async_on_unload=cleanup.append)
        entities = []
        await platform.async_setup_entry(account, entry, entities.extend)
        return entities, cleanup

    async def test_yuba_light_is_onoff_only_and_syncs_state(self):
        coordinator = FakeEntityCoordinator({"lightSet": 0, "runM": 0x25})
        entity = light.PanasonicYubaLight(coordinator)
        self.assertEqual(entity.name, "主卫浴霸 照明")
        self.assertEqual(entity.unique_id, "panasonic_AABBCCDDEEFF_0820_Aircle-05-15_light")
        self.assertEqual(entity.color_mode, light.ColorMode.ONOFF)
        self.assertEqual(entity.supported_color_modes, {light.ColorMode.ONOFF})

        for raw, expected in ((0, False), ("0", False), (1, True), ("1", True)):
            coordinator.data = {"lightSet": raw}
            self.assertIs(entity.is_on, expected)
            self.assertTrue(entity.available)

        for raw in (None, "", 2, 255, "255", "invalid"):
            coordinator.data = {"lightSet": raw}
            self.assertIsNone(entity.is_on)
            self.assertFalse(entity.available)

        coordinator.data = {"lightSet": 1}
        coordinator.last_update_success = False
        self.assertFalse(entity.available)

    async def test_jdbqvl2_light_accepts_nonzero_non_sentinel_states(self):
        # Issue #27: physical panel light-on on FV-JDBQVL2 (and sibling 0820
        # FV-TB30KL1 reporting lightSet=2) left HA light unavailable.
        coordinator = FakeEntityCoordinator(
            {"lightSet": 2}, subtype=const.DEVICE_SUBTYPE_YUBA_JDBQVL2
        )
        entities, cleanup = await self._setup(light, [coordinator])
        self.assertEqual(len(entities), 1)
        entity = entities[0]
        self.assertIsInstance(entity, light.PanasonicYubaLight)
        self.assertTrue(entity.available)
        self.assertTrue(entity.is_on)

        for raw, expected in (
            (0, False),
            ("0", False),
            (1, True),
            ("1", True),
            (2, True),
            ("2", True),
            (3, True),
            ("254", True),
        ):
            coordinator.data = {"lightSet": raw}
            self.assertIs(entity.is_on, expected, msg=f"raw={raw!r}")
            self.assertTrue(entity.available, msg=f"raw={raw!r}")

        for raw in (None, "", True, False, -1, 255, "255", 256, 2.0, "invalid"):
            coordinator.data = {"lightSet": raw}
            self.assertIsNone(entity.is_on, msg=f"raw={raw!r}")
            self.assertFalse(entity.available, msg=f"raw={raw!r}")

        coordinator.data = {"lightSet": 2}
        await entity.async_turn_off()
        coordinator.async_set_field.assert_awaited_once_with("lightSet", 0)
        for unsubscribe in cleanup:
            unsubscribe()

    async def test_54bdt1c_light_reads_panel_states(self):
        # Issue #60: on FV-54BDT1C the physical panel reports lightSet 1/2/3
        # for the three lighting states (0 = off). A strict {0: off, 2: on}
        # map left the HA light unavailable whenever the panel said 1 or 3.
        coordinator = FakeEntityCoordinator(
            {"lightSet": 0}, subtype=const.DEVICE_SUBTYPE_YUBA_54BDT1C
        )
        entities, cleanup = await self._setup(light, [coordinator])
        for unsubscribe in cleanup:
            self.addCleanup(unsubscribe)
        self.assertEqual(len(entities), 1)
        entity = entities[0]
        self.assertIsInstance(entity, light.PanasonicYubaLight)
        self.assertTrue(entity.available)
        self.assertFalse(entity.is_on)

        for raw, expected in (
            (0, False),
            ("0", False),
            (1, True),
            ("1", True),
            (2, True),
            ("2", True),
            (3, True),
            ("3", True),
        ):
            coordinator.data = {"lightSet": raw}
            self.assertIs(entity.is_on, expected, msg=f"raw={raw!r}")
            self.assertTrue(entity.available, msg=f"raw={raw!r}")

        for raw in (None, "", True, False, -1, 4, "4", 254, 255, "255", 2.0, "invalid"):
            coordinator.data = {"lightSet": raw}
            self.assertIsNone(entity.is_on, msg=f"raw={raw!r}")
            self.assertFalse(entity.available, msg=f"raw={raw!r}")

        # Turning on still writes the panel-confirmed 2 wire value.
        coordinator.data = {"lightSet": 0}
        await entity.async_turn_on()
        coordinator.async_set_field.assert_awaited_once_with("lightSet", 2)
        coordinator.async_set_field.reset_mock()
        await entity.async_turn_off()
        coordinator.async_set_field.assert_awaited_once_with("lightSet", 0)

    async def test_light_platform_keeps_ld6c_and_yuba_isolated(self):
        ld6c = FakeEntityCoordinator({"breathLight": 1}, subtype="LD6C", device_id="ld6c-1")
        yuba = FakeEntityCoordinator({"lightSet": 0}, subtype="YUBA", device_id="yuba-1")
        miderv = FakeEntityCoordinator({"lightSet": 1, "breathLight": 1}, subtype="MIDERV", device_id="mid-1")

        entities, cleanup = await self._setup(light, [ld6c, yuba, miderv])
        self.assertEqual(len(entities), 2)
        self.assertIsInstance(entities[0], light.PanasonicERVBreathLight)
        self.assertIsInstance(entities[1], light.PanasonicYubaLight)
        self.assertEqual(entities[0].unique_id, "panasonic_ld6c-1_breath_light")
        self.assertEqual(entities[1].unique_id, "panasonic_yuba-1_light")
        for unsubscribe in cleanup:
            unsubscribe()

    async def test_yuba_light_late_discovery_from_auto(self):
        coordinator = FakeEntityCoordinator({"lightSet": 255}, subtype="AUTO")
        entities, cleanup = await self._setup(light, [coordinator])
        self.assertEqual(entities, [])

        coordinator.update({"lightSet": 0}, subtype="YUBA")
        self.assertEqual(len(entities), 1)
        self.assertIsInstance(entities[0], light.PanasonicYubaLight)
        self.assertFalse(entities[0].is_on)

        coordinator.update({"lightSet": 1})
        self.assertEqual(len(entities), 1)
        self.assertTrue(entities[0].is_on)

        for unsubscribe in cleanup:
            unsubscribe()
        self.assertEqual(coordinator.listeners, [])

    async def test_yuba_select_modes_and_per_mode_timer_constraints(self):
        coordinator = FakeEntityCoordinator({"runM": 0x00, "timeSet": 255})
        entities, cleanup = await self._setup(select, [coordinator])
        self.assertEqual(len(entities), 2)
        mode_select, timer_select = entities

        self.assertEqual(
            mode_select.options,
            ["待机", "取暖", "换气", "凉干燥", "热干燥"],
        )
        self.assertEqual(mode_select.current_option, "待机")
        self.assertFalse(timer_select.available)

        # 取暖 (0x25): wire codes 3/6/12/16 only (no 6小时 or 连续).
        coordinator.update({"runM": 0x25, "timeSet": 6})
        self.assertTrue(timer_select.available)
        self.assertEqual(timer_select.options, ["15分钟", "30分钟", "1小时", "3小时"])
        self.assertEqual(timer_select.current_option, "30分钟")
        with self.assertRaises(HomeAssistantError):
            await timer_select.async_select_option("连续")
        with self.assertRaises(HomeAssistantError):
            await timer_select.async_select_option("6小时")
        await timer_select.async_select_option("1小时")
        coordinator.async_set_field.assert_awaited_once_with("timeSet", 12)

        # 换气 (0x26): allows 6小时 (22) and 连续 (0x23).
        coordinator.async_set_field.reset_mock()
        coordinator.update({"runM": 0x26, "timeSet": const.YUBA_TIME_CONTINUOUS})
        self.assertEqual(
            timer_select.options,
            ["15分钟", "30分钟", "1小时", "3小时", "6小时", "连续"],
        )
        self.assertEqual(timer_select.current_option, "连续")
        await timer_select.async_select_option("连续")
        coordinator.async_set_field.assert_awaited_once_with("timeSet", 0x23)

        # 热干燥 (0x2A): allows 6小时 (22), disallows 连续.
        coordinator.update({"runM": 0x2A, "timeSet": 22})
        self.assertEqual(
            timer_select.options,
            ["15分钟", "30分钟", "1小时", "3小时", "6小时"],
        )
        self.assertEqual(timer_select.current_option, "6小时")
        with self.assertRaises(HomeAssistantError):
            await timer_select.async_select_option("连续")

        for unsubscribe in cleanup:
            unsubscribe()

    async def test_jdbqvl2_wind_controls_reject_inactive_modes(self):
        coord = FakeEntityCoordinator(
            {"runM": 3, "windVoSet": 0, "windKindSet": 1}, subtype="YUBA_JDBQVL2"
        )
        entities, cleanup = await self._setup(select, [coord])
        for unsubscribe in cleanup:
            self.addCleanup(unsubscribe)
        mode, _, _, volume, kind = entities
        await mode.async_select_option("换气")
        coord.async_set_run_mode.assert_awaited_once_with("换气")
        self.assertTrue(volume.available)
        self.assertEqual(volume.current_option, "档位 0")
        self.assertFalse(kind.available)
        with self.assertRaises(HomeAssistantError):
            await kind.async_select_option("扩散")
        coord.async_set_field.assert_not_awaited()
        await volume.async_select_option("档位 1")
        coord.async_set_field.assert_awaited_once_with("windVoSet", 1)
        for code in (4, 5):
            coord.update({"runM": code, "windVoSet": 1, "windKindSet": 1})
            self.assertFalse(volume.available)
            self.assertTrue(kind.available)
            self.assertEqual(kind.current_option, "集中")
            await kind.async_select_option("扩散")
            coord.async_set_field.assert_awaited_with("windKindSet", 2)
        coord.update({"runM": 0})
        for entity in (volume, kind):
            self.assertFalse(entity.available)
            with self.assertRaises(HomeAssistantError):
                await entity.async_select_option(entity.options[0])

    async def test_jdbqvl2_physical_panel_modes_and_wire_timer_select(self):
        coordinator = FakeEntityCoordinator(
            {"runM": 0, "timeSet": 0, "lightSet": 0}, subtype="YUBA_JDBQVL2"
        )
        entities, cleanup = await self._setup(select, [coordinator])
        self.assertEqual(len(entities), 3)
        mode_select, timer_select, light_mode_select = entities

        self.assertEqual(
            mode_select.options,
            ["待机", "换气", "凉干燥", "热干燥", "纳诺怡"],
        )
        self.assertEqual(mode_select.current_option, "待机")
        self.assertFalse(timer_select.available)
        self.assertEqual(light_mode_select.options, ["关闭", "黄灯", "白灯", "夜灯"])
        self.assertEqual(light_mode_select.current_option, "关闭")

        # Real FV-JDBQVL2-W diagnostic dump combinations (issue #27).
        for wire_mode, expected_mode, wire_time, expected_time in (
            (3, "换气", 12, "1小时"),
            (4, "凉干燥", 6, "30分钟"),
            (5, "热干燥", 6, "30分钟"),
            (6, "纳诺怡", 3, "15分钟"),
            (0, "待机", 0, None),
        ):
            with self.subTest(wire_mode=wire_mode):
                coordinator.update({"runM": wire_mode, "timeSet": wire_time})
                self.assertEqual(mode_select.current_option, expected_mode)
                self.assertIn(mode_select.current_option, mode_select.options)
                if wire_mode == 0:
                    self.assertFalse(timer_select.available)
                else:
                    self.assertTrue(timer_select.available)
                    self.assertEqual(timer_select.current_option, expected_time)

        coordinator.update({"runM": 3, "timeSet": 3})
        await timer_select.async_select_option("1小时")
        coordinator.async_set_field.assert_awaited_once_with("timeSet", 12)

        coordinator.async_set_field.reset_mock()
        for raw_light, expected_light in (
            (0, "关闭"),
            (1, "黄灯"),
            (2, "白灯"),
            (3, "夜灯"),
            (255, None),
        ):
            coordinator.update({"lightSet": raw_light})
            self.assertEqual(light_mode_select.current_option, expected_light)
        await light_mode_select.async_select_option("夜灯")
        coordinator.async_set_field.assert_awaited_once_with("lightSet", 3)

        for unsubscribe in cleanup:
            unsubscribe()

    async def test_yuba_sensors_alarm_fcodes_and_remaining_time(self):
        coordinator = FakeEntityCoordinator(
            {
                "runM": 0x25,
                "alarmStatus": 0,
                "timeSet": 30,
                "timeHourLeft": 0,
                "timeMinuteLeft": 25,
                "offline": 0,
                "otaStatus": 0,
            }
        )
        entities, cleanup = await self._setup(sensor, [coordinator])
        self.assertEqual(len(entities), 2)
        alarm_sensor = next(e for e in entities if isinstance(e, sensor.PanasonicYubaAlarmSensor))
        time_sensor = next(e for e in entities if isinstance(e, sensor.PanasonicYubaRemainingTimeSensor))

        self.assertIsNone(alarm_sensor.state_class)
        self.assertIsNone(time_sensor.state_class)

        # Verify full official ALARM_CODE_DEF mapping.
        for code, expected in const.YUBA_ALARM_STATUS_MAP.items():
            with self.subTest(code=code):
                coordinator.data["alarmStatus"] = code
                self.assertEqual(alarm_sensor.native_value, expected)
                self.assertEqual(alarm_sensor.extra_state_attributes["alarm_code"], code)

        coordinator.data["alarmStatus"] = 0x0B
        self.assertEqual(alarm_sensor.native_value, "未知故障 (11)")
        coordinator.data["alarmStatus"] = 255
        self.assertIsNone(alarm_sensor.native_value)

        # Countdown formatting & attributes.
        coordinator.data.update({"runM": 0x25, "timeSet": 60, "timeHourLeft": 1, "timeMinuteLeft": 5})
        self.assertEqual(time_sensor.native_value, "01:05")
        self.assertEqual(time_sensor.extra_state_attributes["remaining_minutes"], 65)
        self.assertFalse(time_sensor.extra_state_attributes["continuous"])

        # Continuous via timeSet=0x23.
        coordinator.data.update({"runM": 0x26, "timeSet": 0x23, "timeHourLeft": 0, "timeMinuteLeft": 0})
        self.assertEqual(time_sensor.native_value, "连续")
        self.assertTrue(time_sensor.extra_state_attributes["continuous"])
        self.assertIsNone(time_sensor.extra_state_attributes["remaining_minutes"])

        # Continuous via timeHourLeft=0x0d.
        coordinator.data.update({"runM": 0x28, "timeSet": 255, "timeHourLeft": 0x0D, "timeMinuteLeft": 0})
        self.assertEqual(time_sensor.native_value, "连续")

        # Standby must not show 连续 even if timeSet retains 0x23.
        coordinator.data.update({"runM": 0x00, "timeSet": 0x23, "timeHourLeft": 0, "timeMinuteLeft": 0})
        self.assertEqual(time_sensor.native_value, "00:00")
        self.assertFalse(time_sensor.extra_state_attributes["continuous"])
        self.assertEqual(time_sensor.extra_state_attributes["remaining_minutes"], 0)

        # Sentinels map to None.
        coordinator.data.update({"runM": 0x25, "timeSet": 255, "timeHourLeft": 255, "timeMinuteLeft": 255})
        self.assertIsNone(time_sensor.native_value)

        for unsubscribe in cleanup:
            unsubscribe()

    async def test_yuba_skips_fan_and_holiday_switch_while_erv_keeps_them(self):
        yuba = FakeEntityCoordinator({"runM": 0x00, "lightSet": 0}, subtype="YUBA", device_id="yuba-1")
        miderv = FakeEntityCoordinator({"runSta": 1, "holM": 0}, subtype="MIDERV", device_id="erv-1")

        fan_entities = []
        await fan.async_setup_entry(
            SimpleNamespace(coordinators={yuba.device_id: yuba, miderv.device_id: miderv}),
            SimpleNamespace(),
            fan_entities.extend,
        )
        self.assertEqual([e.unique_id for e in fan_entities], ["panasonic_erv-1"])

        switch_entities = []
        await switch.async_setup_entry(
            SimpleNamespace(coordinators={yuba.device_id: yuba, miderv.device_id: miderv}),
            SimpleNamespace(),
            switch_entities.extend,
        )
        self.assertEqual([e.unique_id for e in switch_entities], ["panasonic_erv-1_holiday"])


if __name__ == "__main__":
    unittest.main()
