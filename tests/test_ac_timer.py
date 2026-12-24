"""AirconCommon timer wire and calendar tests, with no cloud or HA runtime."""
from __future__ import annotations

import ast
import asyncio
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import IntFlag
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from tests.test_account_data import _load_package_module

ac = _load_package_module("protocols.ac", "protocols/ac.py")
ROOT = Path(__file__).resolve().parents[1] / "custom_components/panasonic_smart_china"


@dataclass
class Event:
    start: datetime
    end: datetime
    summary: str
    description: str = None
    uid: str = None
    rrule: str = None


class Features(IntFlag):
    CREATE_EVENT = 1
    DELETE_EVENT = 2
    UPDATE_EVENT = 4


class Base:
    def async_write_ha_state(self):
        pass


class HAError(Exception):
    pass


def load_calendar():
    modules = {}
    for name in ("homeassistant", "homeassistant.components", "homeassistant.components.calendar",
                 "homeassistant.exceptions", "homeassistant.util"):
        modules[name] = ModuleType(name)
    modules["homeassistant.components.calendar"].CalendarEntity = Base
    modules["homeassistant.components.calendar"].CalendarEntityFeature = Features
    modules["homeassistant.components.calendar"].CalendarEvent = Event
    modules["homeassistant.exceptions"].HomeAssistantError = HAError
    modules["homeassistant.util"].dt = SimpleNamespace(as_local=lambda d: d.astimezone(timezone.utc),
                                                        now=lambda: datetime(2026, 1, 5, tzinfo=timezone.utc))
    package = sys.modules["custom_components.panasonic_smart_china"]
    with patch.dict(sys.modules, modules), patch.object(package, "get_account", lambda h, e: h, create=True):
        return _load_package_module("calendar", "calendar.py")


calendar = load_calendar()


def coordinator_type():
    tree = ast.parse((ROOT / "coordinator.py").read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PanasonicDeviceCoordinator")
    names = {"_timer_request", "async_get_weekly_timers", "async_change_weekly_timers", "async_get_timer_status", "async_set_timer_status", "_response_error_code"}
    methods = [n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names]
    module = ast.Module(body=[ast.ClassDef(name="Subject", bases=[], keywords=[], body=methods, decorator_list=[])], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"ac": ac, "deepcopy": deepcopy, "async_timeout": SimpleNamespace(timeout=asyncio.timeout),
                 "psmartcloud_fingerprint": lambda: None, "AUTH_ERROR_CODES": {"401"}}
    exec(compile(module, str(ROOT / "coordinator.py"), "exec"), namespace)
    return namespace["Subject"]


Coordinator = coordinator_type()


def weeks():
    return [{"week": 1, "unknownDay": "keep", "timerList": [{"startTime": 420, "runStatus": 48,
             "runMode": 66, "setTemperature": 50, "windSet": 65, "timerSwitch": 7, "unknown": {"a": 3}}]},
            {"week": 2, "timerList": [{"startTime": 500, "runStatus": 49, "runMode": 67,
                                         "setTemperature": 48, "windSet": 65, "timerSwitch": 0}]}]


class FakeCoordinator:
    device_subtype = ac.DEVICE_SUBTYPE_AC_SPLIT_0900
    device_id = "device"
    device_name = "AC"
    ha_device_info = {}

    def __init__(self):
        self.weeks = weeks()
        self._fetch_status = AsyncMock(return_value={"runMode": 66, "setTemperature": 50, "windSet": 65})
        self.async_get_timer_status = AsyncMock(return_value=1)

    async def async_get_weekly_timers(self):
        return deepcopy(self.weeks)

    async def async_change_weekly_timers(self, mutate, *, require_enabled=False):
        if require_enabled and await self.async_get_timer_status() != 1:
            raise ValueError("Timer master switch is off; turn it on before creating an event")
        new = deepcopy(self.weeks)
        mutate(new)
        ac.validate_week_list(new)
        self.weeks = new
        return deepcopy(new)


def args(hour=8, day=5, summary="ON", description="{}"):
    start = datetime(2026, 1, day, hour, tzinfo=timezone.utc)
    return {"summary": summary, "dtstart": start, "dtend": start + timedelta(minutes=1), "description": description}


class CalendarTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.c = FakeCoordinator()
        self.entity = calendar.PanasonicWeeklyCalendar(self.c)

    async def test_expand_and_create_edit_delete_preserve_unknown(self):
        events = await self.entity.async_get_events(None, datetime(2026, 1, 5, tzinfo=timezone.utc), datetime(2026, 1, 20, tzinfo=timezone.utc))
        self.assertEqual(len(events), 5)
        self.assertEqual(events[0].rrule, "FREQ=WEEKLY")
        old = deepcopy(self.c.weeks[0]["timerList"][0])
        await self.entity.async_create_event(**args())
        self.assertEqual(self.c.weeks[0]["timerList"][0], old)
        self.assertEqual(self.c.weeks[0]["timerList"][1]["timerSwitch"], 0)
        uid = calendar._uid(1, old)
        description = next(e.description for e in events if e.uid == uid)
        await self.entity.async_update_event(uid, args(hour=9, summary="OFF", description=description))
        updated = self.c.weeks[0]["timerList"][-1]
        self.assertEqual(updated["unknown"], {"a": 3})
        self.assertEqual(updated["timerSwitch"], 7)
        self.assertEqual(updated["runStatus"], 49)
        self.assertEqual(self.c.weeks[0]["unknownDay"], "keep")
        with self.assertRaises(HAError):
            await self.entity.async_delete_event(uid)
        await self.entity.async_delete_event(calendar._uid(1, updated))
        self.assertEqual(len(self.c.weeks[0]["timerList"]), 1)
        self.assertEqual(len(self.c.weeks[1]["timerList"]), 1)

    async def test_reject_conflicts_and_unsupported_recurrence(self):
        before = deepcopy(self.c.weeks)
        with self.assertRaises(HAError):
            await self.entity.async_create_event(**args(hour=7))
        with self.assertRaises(HAError):
            await self.entity.async_create_event(**{**args(), "rrule": "FREQ=DAILY"})
        with self.assertRaises(HAError):
            await self.entity.async_create_event(**{**args(), "dtend": args()["dtstart"] + timedelta(hours=1)})
        with self.assertRaises(HAError):
            await self.entity.async_delete_event(calendar._uid(1, before[0]["timerList"][0]), recurrence_id="20260105")
        self.assertEqual(self.c.weeks, before)

    async def test_location_empty_accepted_and_nonempty_rejected(self):
        for location in (None, ""):
            await self.entity.async_create_event(**{**args(hour=8 if location is None else 9), "location": location, "rrule": ""})
        uid = calendar._uid(1, self.c.weeks[0]["timerList"][0])
        await self.entity.async_update_event(uid, {**args(hour=10), "location": ""})
        before = deepcopy(self.c.weeks)
        with self.assertRaisesRegex(HAError, "[Ll]ocation.*not supported"):
            await self.entity.async_create_event(**{**args(hour=11), "location": "home"})
        uid = calendar._uid(1, self.c.weeks[0]["timerList"][-1])
        with self.assertRaisesRegex(HAError, "[Ll]ocation.*not supported"):
            await self.entity.async_update_event(uid, {**args(hour=11), "location": "home"})
        self.assertEqual(self.c.weeks, before)

    async def test_create_rejects_disabled_or_unreadable_master(self):
        for value in (0, RuntimeError("offline")):
            self.c.async_get_timer_status = AsyncMock(side_effect=value if isinstance(value, Exception) else None,
                                                       return_value=value)
            before = deepcopy(self.c.weeks)
            with self.assertRaises(HAError) as ctx:
                await self.entity.async_create_event(**args())
            self.assertRegex(str(ctx.exception), "master|offline")
            self.assertEqual(self.c.weeks, before)

    async def test_empty_recurrence_range_allows_whole_series_edit_and_delete(self):
        uid = calendar._uid(1, self.c.weeks[0]["timerList"][0])
        await self.entity.async_update_event(uid, args(hour=10), recurrence_range="")
        uid = calendar._uid(1, self.c.weeks[0]["timerList"][-1])
        await self.entity.async_delete_event(uid, recurrence_range="")
        self.assertEqual(self.c.weeks[0]["timerList"], [])

    async def test_unknown_changes_refused(self):
        uid = calendar._uid(1, self.c.weeks[0]["timerList"][0])
        before = deepcopy(self.c.weeks)
        with self.assertRaises(HAError):
            await self.entity.async_update_event(uid, args(description='{"unknown": 5}'))
        self.assertEqual(self.c.weeks, before)


class SwitchTests(unittest.IsolatedAsyncioTestCase):
    async def test_master_entity_poll_toggle_and_failure(self):
        tree = ast.parse((ROOT / "switch.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PanasonicTimerMasterSwitch")
        cls.bases = [ast.Name(id="Base", ctx=ast.Load())]
        module = ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[]))
        ns = {"Base": Base, "HomeAssistantError": HAError}
        exec(compile(module, str(ROOT / "switch.py"), "exec"), ns)
        coordinator = SimpleNamespace(device_name="AC", device_id="id", ha_device_info={},
                                      async_get_timer_status=AsyncMock(return_value=0),
                                      async_set_timer_status=AsyncMock())
        entity = ns["PanasonicTimerMasterSwitch"](coordinator)
        await entity.async_update()
        self.assertTrue(entity._attr_available)
        self.assertFalse(entity._attr_is_on)
        await entity.async_turn_on()
        coordinator.async_set_timer_status.assert_awaited_once_with(True)
        self.assertTrue(entity._attr_is_on)
        coordinator.async_set_timer_status.side_effect = RuntimeError("mismatch")
        with self.assertRaises(HAError):
            await entity.async_turn_off()
        self.assertFalse(entity._attr_available)
        self.assertIsNone(entity._attr_is_on)


class ProtocolTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.c = Coordinator()
        self.c._device_subtype = ac.DEVICE_SUBTYPE_AC_SPLIT_0900
        self.c._device_id = "device"
        self.c._token = "token"
        self.c._account = SimpleNamespace(generation=0, usr_id="user", async_refresh_session=AsyncMock(return_value=False))
        self.c._timer_lock = asyncio.Lock()
        self.c._get_headers = lambda: {"Cookie": "SSID=test"}

    async def test_wire_identity_and_errors(self):
        response = SimpleNamespace(raise_for_status=lambda: None, json=AsyncMock(return_value={"results": {"weekList": weeks()}}))
        post = AsyncMock(return_value=response)
        self.c._get_clientsession = lambda: SimpleNamespace(post=post)
        self.assertEqual(await self.c.async_get_weekly_timers(), weeks())
        call = post.await_args
        self.assertTrue(call.args[0].endswith("/ACGetAirconTimerNewProtocol"))
        self.assertEqual(call.kwargs["json"], {"id": 100, "usrId": "user", "deviceId": "device", "token": "token"})
        response.json = AsyncMock(return_value={"error": {"code": 999}})
        with self.assertRaises(RuntimeError):
            await self.c.async_get_weekly_timers()

    async def test_auth_refresh_and_nested_set_params(self):
        response = SimpleNamespace(raise_for_status=lambda: None,
            json=AsyncMock(side_effect=[{"error": {"code": 401}}, {"results": {}}]))
        post = AsyncMock(return_value=response)
        self.c._account.async_refresh_session = AsyncMock(return_value=True)
        self.c._get_clientsession = lambda: SimpleNamespace(post=post)
        await self.c._timer_request("ACSetAirconTimerNewProtocol", {"weekList": weeks()})
        self.assertEqual(post.await_count, 2)
        self.c._account.async_refresh_session.assert_awaited_once_with(seen_generation=0)
        payload = post.await_args.kwargs["json"]
        self.assertEqual(payload["params"], {"weekList": weeks()})
        self.assertEqual(payload["token"], "token")

    async def test_read_modify_write_preserves_and_verifies(self):
        initial = weeks()
        updated = deepcopy(initial)
        updated[0]["timerList"].pop()
        self.c.async_get_weekly_timers = AsyncMock(side_effect=[deepcopy(initial), deepcopy(initial), deepcopy(updated)])
        self.c._timer_request = AsyncMock(return_value={"results": {}})
        result = await self.c.async_change_weekly_timers(lambda data: data[0]["timerList"].pop())
        self.assertEqual(result, updated)
        self.c._timer_request.assert_awaited_once_with("ACSetAirconTimerNewProtocol", {"weekList": updated})
        self.assertEqual(updated[0]["unknownDay"], "keep")

    async def test_conflict_and_readback_failure(self):
        changed = weeks()
        changed[0]["unknownDay"] = "external"
        self.c.async_get_weekly_timers = AsyncMock(side_effect=[weeks(), changed])
        self.c._timer_request = AsyncMock()
        with self.assertRaisesRegex(RuntimeError, "concurrently"):
            await self.c.async_change_weekly_timers(lambda data: data[0]["timerList"].pop())
        self.c._timer_request.assert_not_awaited()
        self.c.async_get_weekly_timers = AsyncMock(side_effect=[weeks(), weeks(), weeks()])
        with self.assertRaisesRegex(RuntimeError, "verified"):
            await self.c.async_change_weekly_timers(lambda data: data[0]["timerList"].pop())

    async def test_two_local_writes_are_serialized(self):
        cloud = weeks()
        order = []
        async def get():
            order.append("get")
            await asyncio.sleep(0)
            return deepcopy(cloud)
        async def request(endpoint, params):
            order.append("set")
            await asyncio.sleep(0)
            cloud[:] = deepcopy(params["weekList"])
            return {}
        self.c.async_get_weekly_timers = get
        self.c._timer_request = request
        def first(data):
            data[0]["timerList"][0]["windSet"] = 50
        def second(data):
            data[1]["timerList"][0]["windSet"] = 51
        await asyncio.gather(self.c.async_change_weekly_timers(first),
                             self.c.async_change_weekly_timers(second))
        self.assertEqual(order, ["get", "get", "set", "get", "get", "get", "set", "get"])
        self.assertEqual(cloud[0]["timerList"][0]["windSet"], 50)
        self.assertEqual(cloud[1]["timerList"][0]["windSet"], 51)

    async def test_create_guard_reads_master_inside_write_lock(self):
        self.c._timer_request = AsyncMock(return_value={"results": {"fixTimeStatus": 0}})
        self.c.async_get_weekly_timers = AsyncMock(return_value=weeks())
        with self.assertRaisesRegex(ValueError, "master switch.*off"):
            await self.c.async_change_weekly_timers(lambda data: None, require_enabled=True)
        self.c._timer_request.assert_awaited_once_with("ACGetAirconFixTimeStatusInfo")
        self.c.async_get_weekly_timers.assert_not_awaited()
        self.c._timer_request = AsyncMock(side_effect=RuntimeError("offline"))
        with self.assertRaisesRegex(RuntimeError, "offline"):
            await self.c.async_change_weekly_timers(lambda data: None, require_enabled=True)
        self.c.async_get_weekly_timers.assert_not_awaited()

    async def test_master_switch_read_write_and_mismatch(self):
        self.c._timer_request = AsyncMock(side_effect=[{"results": {"fixTimeStatus": 0}}, {}, {"results": {"fixTimeStatus": 1}}])
        await self.c.async_set_timer_status(True)
        self.assertEqual(self.c._timer_request.await_args_list[1].args, ("ACSetAirconFixTimeStatusInfo", {"fixTimeStatus": 1}))
        self.c._timer_request = AsyncMock(side_effect=[{"results": {"fixTimeStatus": 0}}, {}, {"results": {"fixTimeStatus": 0}}])
        with self.assertRaisesRegex(RuntimeError, "mismatch"):
            await self.c.async_set_timer_status(True)
        self.assertIsNone(self.c._timer_status)

    async def test_malformed_schedules_rejected(self):
        for bad in [None, {}, [{"week": 1, "timerList": "bad"}], [{"week": 8, "timerList": []}],
                    [{"week": 1, "timerList": [{"startTime": 12, "runStatus": 3}]}]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ac.validate_week_list(bad)


if __name__ == "__main__":
    unittest.main()
