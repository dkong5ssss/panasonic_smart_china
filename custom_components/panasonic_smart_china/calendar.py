"""Experimental AirconCommon weekly timers as recurring calendar events.

Each event is a weekly trigger, not an interval. Its one-minute duration is
only a calendar representation. Summary must be ON or OFF; description is a
JSON object containing the device's timer settings. The cloud has no CAS, so
writes from the official app can still race between the last read and SET.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta
import hashlib
import json

from homeassistant.components.calendar import CalendarEntity, CalendarEntityFeature, CalendarEvent
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from . import get_account
from .protocols import ac


async def async_setup_entry(hass, entry, async_add_entities):
    account = get_account(hass, entry)
    entities = [PanasonicWeeklyCalendar(c) for c in account.coordinators.values()
                if c.device_subtype == ac.DEVICE_SUBTYPE_AC_SPLIT_0900
                and not getattr(c, "is_restricted_split", False)]
    if entities:
        async_add_entities(entities)


def _uid(week, timer):
    data = json.dumps(timer, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    digest = hashlib.sha256(data.encode()).hexdigest()[:24]
    return f"{week}:{timer['startTime']}:{digest}"


def _find(weeks, uid):
    for day in weeks:
        for timer in day["timerList"]:
            if _uid(day["week"], timer) == uid:
                return day, timer
    raise ValueError("Timer no longer exists or has changed; refresh the calendar")


def _event_args(event):
    allowed = {"summary", "dtstart", "dtend", "description", "rrule", "location"}
    unknown = set(event) - allowed
    if unknown:
        raise ValueError(f"Unsupported calendar fields: {', '.join(sorted(unknown))}")
    if event.get("location"):
        raise ValueError("Location is not supported for weekly timers")
    start = event.get("dtstart")
    end = event.get("dtend")
    if not isinstance(start, datetime) or start.tzinfo is None:
        raise ValueError("Start must be a timezone-aware date and time")
    if not isinstance(end, datetime) or end.tzinfo is None or end <= start:
        raise ValueError("End must be a timezone-aware time after start")
    if end - start != timedelta(minutes=1):
        raise ValueError("A timer is an instant: use a one-minute calendar duration")
    start = dt_util.as_local(start)
    if start.second or start.microsecond:
        raise ValueError("Timer precision is one minute")
    rule = event.get("rrule")
    if rule and str(rule).upper().removeprefix("RRULE:") != "FREQ=WEEKLY":
        raise ValueError("Only an unlimited weekly recurrence is supported")
    summary = str(event.get("summary", "")).strip().upper()
    if summary not in ("ON", "OFF"):
        raise ValueError("Event title must be ON or OFF")
    description = event.get("description") or "{}"
    try:
        settings = json.loads(description)
    except (TypeError, ValueError) as err:
        raise ValueError("Description must be a JSON object") from err
    if not isinstance(settings, dict):
        raise ValueError("Description must be a JSON object")
    return start.isoweekday(), start.hour * 60 + start.minute, summary, settings


def _apply_settings(timer, settings, *, creating=False):
    # Existing opaque fields may round-trip unchanged but cannot be edited.
    for key, value in settings.items():
        if key in ("startTime", "runStatus"):
            if key not in timer or timer[key] != value:
                raise ValueError(f"Change {key} using the event time/title")
        elif key in ac.TIMER_COPY_FIELDS:
            if type(value) is not int or value < 0 or value > 255:
                raise ValueError(f"Invalid {key}")
            timer[key] = value
        elif not creating and key in timer and timer[key] == value:
            continue
        else:
            raise ValueError(f"Unsupported or modified opaque timer field: {key}")
    if timer.get("runMode") not in (65, 66, 67, 68, 69):
        raise ValueError("A valid runMode is required (65-69)")
    for key in ("setTemperature", "windSet"):
        if type(timer.get(key)) is not int or not 0 <= timer[key] <= 255:
            raise ValueError(f"A valid {key} is required")


def _destination(weeks, week, minute, exclude=None):
    day = next((item for item in weeks if item["week"] == week), None)
    if day is None:
        day = {"week": week, "timerList": []}
        weeks.append(day)
    if any(t is not exclude and t["startTime"] == minute for t in day["timerList"]):
        raise ValueError("A timer already exists at this time on this weekday")
    return day


def _expand(weeks, start, end):
    events = []
    first = start.date() - timedelta(days=1)
    last = end.date()
    date = first
    while date <= last:
        for day in weeks:
            if day["week"] != date.isoweekday():
                continue
            for timer in day["timerList"]:
                minute = timer["startTime"]
                when = datetime(date.year, date.month, date.day, minute // 60, minute % 60,
                                tzinfo=start.tzinfo)
                until = when + timedelta(minutes=1)
                if when < end and until > start:
                    events.append(CalendarEvent(start=when, end=until,
                        summary="ON" if timer["runStatus"] == 48 else "OFF",
                        description=json.dumps(timer, ensure_ascii=False, sort_keys=True),
                        uid=_uid(day["week"], timer), rrule="FREQ=WEEKLY"))
        date += timedelta(days=1)
    return sorted(events, key=lambda event: event.start)


class PanasonicWeeklyCalendar(CalendarEntity):
    """One entry per weekday/time; all mutations affect the whole weekly series."""

    _attr_supported_features = (CalendarEntityFeature.CREATE_EVENT |
                                CalendarEntityFeature.UPDATE_EVENT |
                                CalendarEntityFeature.DELETE_EVENT)
    _attr_should_poll = True

    def __init__(self, coordinator):
        self.coordinator = coordinator
        self._attr_name = f"{coordinator.device_name} 周定时 (ON/OFF)"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_weekly_timer"
        self._attr_device_info = coordinator.ha_device_info
        self._attr_available = False
        self._next_event = None

    @property
    def extra_state_attributes(self):
        return {
            "usage": "Title ON/OFF; choose weekday and time; duration exactly 1 minute. Repeats every week.",
            "settings": "Optional JSON description uses device wire values; empty copies current AC settings.",
            "limitations": "Only whole-series edits/deletes; concurrent changes in other apps can be overwritten.",
            "verification": "Experimental: device execution has not been verified.",
        }

    @property
    def event(self):
        return self._next_event

    async def async_update(self):
        try:
            weeks = await self.coordinator.async_get_weekly_timers()
            now = dt_util.now()
            events = _expand(weeks, now, now + timedelta(days=8))
            self._next_event = events[0] if events else None
            self._attr_available = True
        except Exception:
            self._next_event = None
            self._attr_available = False

    async def async_get_events(self, hass, start_date, end_date):
        try:
            weeks = await self.coordinator.async_get_weekly_timers()
            return _expand(weeks, dt_util.as_local(start_date), dt_util.as_local(end_date))
        except Exception as err:
            raise HomeAssistantError(f"Unable to read weekly timers: {err}") from err

    async def _change(self, mutate, *, require_enabled=False):
        try:
            await self.coordinator.async_change_weekly_timers(mutate, require_enabled=require_enabled)
            await self.async_update()
            self.async_write_ha_state()
        except Exception as err:
            raise HomeAssistantError(f"Weekly timer change failed: {err}") from err

    async def async_create_event(self, **kwargs):
        try:
            week, minute, summary, settings = _event_args(kwargs)
            status = await self.coordinator._fetch_status()
            if not isinstance(status, dict):
                raise ValueError("Fresh AC status is required to create a timer")
            timer = {key: status[key] for key in ac.TIMER_COPY_FIELDS if key in status and status[key] is not None}
            timer.update(timerSwitch=0, startTime=minute, runStatus=48 if summary == "ON" else 49)
            _apply_settings(timer, settings, creating=True)
        except Exception as err:
            raise HomeAssistantError(f"Invalid weekly timer: {err}") from err
        def mutate(weeks):
            _destination(weeks, week, minute)["timerList"].append(deepcopy(timer))
        await self._change(mutate, require_enabled=True)

    async def async_update_event(self, uid, event, recurrence_id=None, recurrence_range=None):
        if recurrence_id or recurrence_range:
            raise HomeAssistantError("A single occurrence cannot be changed; edit the whole weekly series")
        try:
            week, minute, summary, settings = _event_args(event)
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err
        def mutate(weeks):
            old_day, old = _find(weeks, uid)
            new = deepcopy(old)
            # Validate description against the old wire record before changing time/status.
            _apply_settings(new, settings)
            target = _destination(weeks, week, minute, exclude=old)
            old_day["timerList"].remove(old)
            new.update(startTime=minute, runStatus=48 if summary == "ON" else 49)
            target["timerList"].append(new)
        await self._change(mutate)

    async def async_delete_event(self, uid, recurrence_id=None, recurrence_range=None):
        if recurrence_id or recurrence_range:
            raise HomeAssistantError("A single occurrence cannot be deleted; delete the whole weekly series")
        def mutate(weeks):
            day, timer = _find(weeks, uid)
            day["timerList"].remove(timer)
        await self._change(mutate)
