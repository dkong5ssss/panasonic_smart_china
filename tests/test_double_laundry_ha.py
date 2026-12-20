"""Exercise the real platform setup and coordinator against synthetic responses."""
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

from tests.test_multi_appliance_entities import (
    FakeEntry, binary_sensor, button, const, make_coordinator, select, sensor, switch,
)
from tests.test_account_data import _load_package_module


def sample():
    return [
        {"results": {"upperCode": "", "lowerCode": ""}},
        {"results": {"statusList": [
            {"runingStage": 1},
            {"runingStage": 2, "runingStatus": 1, "program": 1, "runingTimeResidual": 44},
        ]}},
    ]


class DoublePlatformTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.coord = make_coordinator(const.DEVICE_SUBTYPE_WASHER_0600, "TEST_0600_X", "40")
        self.account = SimpleNamespace(coordinators={self.coord.device_id: self.coord})
        self.coord._account.async_refresh_session = AsyncMock(return_value=True)

    async def entities(self, platform):
        found = []
        await platform.async_setup_entry(self.account, FakeEntry(), found.extend)
        return {e.unique_id.removeprefix("panasonic_TEST_0600_X_"): e for e in found}

    async def test_request_contract_and_read_only(self):
        coord = self.coord
        session = SimpleNamespace(post=AsyncMock())
        session.post.side_effect = [SimpleNamespace(json=AsyncMock(return_value=body))
                                    for body in sample()]
        coord._get_clientsession = lambda: session
        await coord._async_update_data()
        self.assertEqual(coord.data["lower_minutes"], 44)
        self.assertEqual([c.args[0].split("/")[-1] for c in session.post.await_args_list],
                         ["WDevGetStatusDouble", "WDevGetStatusInfoDouble"])
        for call in session.post.await_args_list:
            self.assertEqual(set(call.kwargs["json"]), {"id", "usrId", "deviceId", "token"})
            self.assertIn("xtoken", call.kwargs["headers"])
            self.assertIsNotNone(call.kwargs["ssl"])
        for platform in (switch, button, select):
            self.assertEqual(await self.entities(platform), {})
        self.assertFalse(coord.supports_control_field("powerStatus"))
        self.assertFalse(coord.protocol["set_url"])
        self.assertFalse(coord.protocol["safe_control_keys"])
        coord._persist_detected_subtype.assert_not_called()

    async def test_entity_lifecycle_and_no_stale_state(self):
        coord = self.coord
        coord._request_status_endpoint = AsyncMock(side_effect=[
            {}, *sample(), {"results": {}}, {"results": {"statusList": [{}]}},
            TimeoutError("must not surface"), *sample(),
        ])
        await coord._async_update_data()
        sensors = await self.entities(sensor)
        running = await self.entities(binary_sensor)
        self.assertEqual(len(sensors), 8)  # six values and two diagnostics
        self.assertEqual(len(running), 2)
        self.assertIsNone(sensors["lower_stage"].native_value)
        self.assertIsNone(running["lower_running"].is_on)
        self.assertIsNone(coord.last_status_ok)
        self.assertIn("轮询异常", sensors["comm_diagnostics"].native_value)
        await coord._async_update_data()
        self.assertEqual(sensors["upper_stage"].native_value, "待机中")
        self.assertEqual(sensors["lower_stage"].native_value, "运转中")
        self.assertEqual(sensors["lower_program"].native_value, "棉织物")
        self.assertEqual(sensors["lower_minutes"].native_value, 44)
        self.assertIsNone(sensors["upper_minutes"].native_value)
        self.assertIs(running["lower_running"].is_on, True)
        self.assertIs(running["upper_running"].is_on, False)
        last_ok = coord.last_status_ok
        self.assertIsNotNone(last_ok)
        for _ in range(2):
            await coord._async_update_data()
            self.assertEqual(coord.last_status_ok, last_ok)
            self.assertNotIn("must not surface", coord.last_status_error)
            self.assertIsNone(sensors["lower_minutes"].native_value)
            self.assertIsNone(running["lower_running"].is_on)
        await coord._async_update_data()
        self.assertIsNone(coord.last_status_error)
        self.assertEqual(sensors["comm_diagnostics"].native_value, "正常")

    async def test_diagnostic_no_relogin_and_bounded_normal_refresh(self):
        diagnostics = _load_package_module("diagnostics", "diagnostics.py")
        coord = self.coord
        rejected = {"error": {"code": "4102", "message": "must not surface"}}
        coord._request_status_endpoint = AsyncMock(side_effect=[
            rejected, *sample(), sample()[0], rejected, *sample(), rejected, rejected,
        ])
        bad = await diagnostics._probe_coordinator(coord)
        self.assertEqual(bad["status"], "error")
        self.assertNotIn("must not surface", str(bad))
        self.assertIn("4102", bad["error"])
        good = await diagnostics._probe_coordinator(coord)
        self.assertEqual(good["drum_count"], 2)
        coord._account.async_refresh_session.assert_not_awaited()
        self.assertIsNone(coord.last_status_ok)
        await coord._async_update_data()
        coord._account.async_refresh_session.assert_awaited_once()
        self.assertEqual(coord.data["lower_minutes"], 44)
        await coord._async_update_data()
        self.assertEqual(coord._account.async_refresh_session.await_count, 2)
        self.assertEqual(coord.data, {})
        self.assertIn("4102", coord.last_status_error)

    async def test_single_drum_still_uses_original_protocol(self):
        coord = make_coordinator(const.DEVICE_SUBTYPE_WASHER_0600, "TEST_0600_Y", "42")
        self.assertTrue(coord.protocol["get_url"].endswith("/WDevGetStatusInfoBD158"))
        self.assertTrue(coord.protocol["set_url"])
        coord._request_status_endpoint = AsyncMock(return_value={"results": {"runingStage": 1}})
        await coord._async_update_data()
        self.assertEqual([c.args[0]["get_url"] for c in coord._request_status_endpoint.await_args_list],
                         [coord.protocol["get_url"]])
