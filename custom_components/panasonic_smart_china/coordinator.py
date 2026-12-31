"""Generic multi-appliance coordinator for Panasonic Smart China cloud devices.

One ``PanasonicDeviceCoordinator`` manages one physical appliance (ERV,
bathroom heater, air purifier, humidifier, air conditioner, refrigerator,
washer/dryer, or smart dosing knob) while sharing the parent account's single
cloud session (``PanasonicAccountSession``).
"""
from __future__ import annotations

import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import logging
import re
import sys
from typing import Any
from urllib.parse import quote

import async_timeout
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .account import PanasonicAccountSession
from .const import (
    AUTH_ERROR_CODES,
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    CONF_DEVICE_SUBTYPE,
    CONF_DEV_SUB_TYPE_ID,
    CONF_DEVICES,
    CONF_TOKEN,
    CONF_USR_ID,
    DEFAULT_LD6C_PARAMS,
    DEVICE_SUBTYPE_AUTO,
    DEVICE_SUBTYPE_SMALL_ERV,
    DEVICE_SUBTYPE_UNSUPPORTED,
    DOMAIN,
    ERV_CATEGORIES,
    LD6C_SAFE_CONTROL_KEYS,
    SUPPORTED_PROTOCOLS,
    extract_device_category,
    protocols_for_category,
)
from .protocols.base import VERIFICATION_LIVE, VERIFICATION_PROTOCOL, VERIFICATION_EXPERIMENTAL
from .protocols import ac, double_laundry, fridge, laundry
from .tls import psmartcloud_fingerprint
from .write_guard import serialized

_LOGGER = logging.getLogger(__name__)
_ORIG_GET_CLIENTSESSION = async_get_clientsession

POLLING_INTERVAL = timedelta(seconds=30)
COMMAND_REFRESH_DELAY = 5

URL_GET_DEV = "https://app.psmartcloud.com/App/UsrGetBindDevInfo"

_UNSUPPORTED_PROTOCOL: dict[str, Any] = {
    "label": "Unsupported",
    "categories": frozenset(),
    "get_url": "",
    "set_url": "",
    "default_params": {},
    "control_params": {},
    "merge_current_status_for_control": False,
    "single_field_commands": True,
    "safe_control_keys": [],
    "preset_to_air_volume": {},
    "air_volume_to_preset": {},
    "air_volume_steps": [],
    "run_mode_to_option": {},
    "option_to_run_mode": {},
    "extra_selects": (),
    "supports_fan_entity": False,
    "supports_holiday_switch": False,
}


class PanasonicDeviceCoordinator(DataUpdateCoordinator[dict]):
    """Per-device Panasonic Smart China client sharing the account session."""

    def __init__(
        self,
        hass,
        entry: ConfigEntry,
        account: PanasonicAccountSession,
        device_id: str,
        device_config: dict,
    ) -> None:
        self._hass = hass
        self._entry = entry
        self._account = account
        self._device_id = device_id
        self._token = device_config[CONF_TOKEN]
        self._device_name = device_config.get(CONF_DEVICE_NAME) or device_id
        self._device_subtype = device_config.get(
            CONF_DEVICE_SUBTYPE, DEVICE_SUBTYPE_SMALL_ERV
        )
        self._dev_sub_type_id = device_config.get(CONF_DEV_SUB_TYPE_ID)
        self._timer_lock = asyncio.Lock()
        self._boost_lock = asyncio.Lock()
        self._timer_status: int | None = None
        self._command_cache: dict[str, Any] = {}
        self._last_status_ok: datetime | None = None
        self._last_status_error: str | None = None
        self._last_command_ok: datetime | None = None
        self._last_command_error: str | None = None
        self._apply_protocol(self._pinned_subtype() or self._device_subtype)
        self._last_params = self._default_params.copy()
        self._last_status_all_raw: dict = {}
        self._last_status_raw: dict = {}
        self._pre_sleep_run_mode: int | None = None
        self._pre_sleep_air_volume: int | None = None
        super().__init__(
            hass,
            _LOGGER,
            name=f"panasonic_device_{self._device_id}",
            update_interval=POLLING_INTERVAL,
        )

    def _get_clientsession(self):
        """Return aiohttp client session (overridden in compat ``erv`` subclass)."""
        return async_get_clientsession(self._hass)

    def _apply_protocol(
        self, device_subtype: str, protocol: dict | None = None
    ) -> None:
        """Load endpoint, payload, and capability rules for ``device_subtype``."""
        # Upgrade existing WASHER_0600 entries in memory without rewriting them.
        if double_laundry.matches(self.device_category, self._dev_sub_type_id):
            device_subtype = double_laundry.DOUBLE_WASHER
            protocol = double_laundry.PROTOCOL
        elif device_subtype == double_laundry.DOUBLE_WASHER:
            # Do not route stale metadata to a different appliance.
            device_subtype = DEVICE_SUBTYPE_UNSUPPORTED
            protocol = _UNSUPPORTED_PROTOCOL
        if protocol is None:
            if device_subtype == DEVICE_SUBTYPE_UNSUPPORTED:
                protocol = _UNSUPPORTED_PROTOCOL
            elif device_subtype in SUPPORTED_PROTOCOLS:
                protocol = SUPPORTED_PROTOCOLS[device_subtype]
            else:
                category = extract_device_category(self._device_id)
                if category is None or category in ERV_CATEGORIES:
                    device_subtype = DEVICE_SUBTYPE_SMALL_ERV
                    protocol = SUPPORTED_PROTOCOLS[device_subtype]
                else:
                    bucket = protocols_for_category(category)
                    if bucket:
                        device_subtype = bucket[0]
                        protocol = SUPPORTED_PROTOCOLS[device_subtype]
                    else:
                        device_subtype = DEVICE_SUBTYPE_UNSUPPORTED
                        protocol = _UNSUPPORTED_PROTOCOL

        if (device_subtype == fridge.DEVICE_SUBTYPE_FRIDGE_0100
                and self.device_category == fridge.CATEGORY_FRIDGE
                and str(self._dev_sub_type_id or self._device_id.split("_")[-1]).strip().upper()
                == "FRIDGE-16"):
            protocol = fridge.FRIDGE_16
        if self.is_restricted_split and device_subtype == ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
            # Never expose unverified weekly, sleep, scene or boost writes here.
            protocol = {**protocol, "verification": VERIFICATION_PROTOCOL,
                        "extra_selects": ac.AC_SPLIT_EXTRA_SELECTS[:2],
                        "control_bean_keys": ac.WH_CONTROL_FIELDS,
                        "safe_control_keys": ac.WH_CONTROL_FIELDS,
                        "declarative_switches": tuple(s for s in ac.AC_SPLIT_SWITCHES
                                                      if s.key == "elecHeat")}
        self._protocol = protocol
        self._device_subtype = device_subtype
        self._default_params = protocol["default_params"]
        self._control_params = protocol["control_params"]
        self._merge_current_status_for_control = protocol[
            "merge_current_status_for_control"
        ]
        self._single_field_commands = protocol["single_field_commands"]
        self._sparse_control_payload = protocol.get("sparse_control_payload", False)
        self._safe_control_keys = protocol["safe_control_keys"]
        self._control_bean_keys = protocol.get(
            "control_bean_keys", self._safe_control_keys
        )
        self._status_to_set_snapshot_map = protocol.get(
            "status_to_set_snapshot_map", {}
        )
        self._preset_to_air_volume = protocol["preset_to_air_volume"]
        self._air_volume_to_preset = protocol["air_volume_to_preset"]
        self._air_volume_steps = protocol.get("air_volume_steps", [])
        self._speed_linked_changes = protocol.get("speed_linked_changes", {})
        self._run_mode_to_option = protocol.get("run_mode_to_option", {})
        self._option_to_run_mode = protocol.get("option_to_run_mode", {})
        self._run_mode_linked_changes = protocol.get("run_mode_linked_changes", {})
        self._run_mode_time_fields = protocol.get("run_mode_time_fields", {})
        self._run_mode_remembered_fields = protocol.get(
            "run_mode_remembered_fields", {}
        )
        self._sleep_run_mode = protocol.get("sleep_run_mode")
        self._sleep_exit_default_run_mode = protocol.get("sleep_exit_default_run_mode")
        self._power_via_run_mode = protocol.get("power_via_run_mode", False)
        self._standby_run_mode = protocol.get("standby_run_mode", 0)
        self._default_on_run_mode = protocol.get("default_on_run_mode")
        self._extra_selects = tuple(protocol.get("extra_selects", ()))
        if device_subtype in laundry.SETTINGS_SUBTYPES and not self._has_laundry_settings:
            self._extra_selects = tuple(s for s in self._extra_selects
                                        if s["field"] not in laundry.SETTING_KEYS)
        self._status_request_id = protocol.get("status_request_id", 2)
        self._status_ui_version = protocol.get("status_ui_version")
        self._set_request_id = protocol.get("set_request_id", 0)
        self._uses_status_all = protocol.get("uses_status_all", False)
        self._status_all_only = protocol.get("status_all_only", False)
        self._status_all_field_map = protocol.get("status_all_field_map", {})
        self._status_identity_top_level = protocol.get(
            "status_identity_top_level", False
        )
        self._aux_get_url = protocol.get("aux_get_url")
        self._aux_sensor_keys = set(protocol.get("aux_sensor_keys", ()))
        self._set_field_name_map = protocol.get("set_field_name_map", {})
        self._set_identity_top_level = protocol.get("set_identity_top_level", False)
        self._use_xtoken_header = protocol.get("use_xtoken_header", False)
        self._allow_non_json_set_response = protocol.get(
            "allow_non_json_set_response", False
        )
        self._referer_template = protocol.get("referer_template", "")
        self._supports_fan_entity = protocol.get("supports_fan_entity", False)
        self._supports_holiday_switch = protocol.get("supports_holiday_switch", False)
        self._url_get = protocol["get_url"]
        self._url_set = protocol["set_url"]

    def _dynamic_protocol(self) -> dict | None:
        """Build a dynamic probe protocol for unrecognized ERV models only."""
        category = extract_device_category(self._device_id)
        if category is not None and category not in ERV_CATEGORIES:
            return None
        if self._device_subtype in SUPPORTED_PROTOCOLS:
            return None
        sub_type = str(self._dev_sub_type_id or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_]+", sub_type):
            return None
        dynamic_subtype = f"DYNAMIC-{sub_type}"
        return {
            "label": dynamic_subtype,
            "categories": ERV_CATEGORIES,
            "get_url": f"https://app.psmartcloud.com/App/ADevGetStatus{sub_type}",
            "set_url": f"https://app.psmartcloud.com/App/ADevSetStatus{sub_type}",
            "default_params": DEFAULT_LD6C_PARAMS,
            "control_params": DEFAULT_LD6C_PARAMS,
            "merge_current_status_for_control": True,
            "single_field_commands": False,
            "safe_control_keys": LD6C_SAFE_CONTROL_KEYS,
            "preset_to_air_volume": {},
            "air_volume_to_preset": {},
            "air_volume_steps": [],
            "run_mode_to_option": {},
            "option_to_run_mode": {},
            "signature_keys": frozenset(),
            "extra_selects": (),
            "status_request_id": 1,
            "status_ui_version": 4.0,
            "set_request_id": 1,
            "supports_fan_entity": True,
            "supports_holiday_switch": True,
        }

    # --- Identity & capability properties -----------------------------------

    @property
    def device_id(self) -> str:
        return self._device_id

    @property
    def device_name(self) -> str:
        return self._device_name

    @property
    def device_category(self) -> str | None:
        return extract_device_category(self._device_id)

    @property
    def dev_sub_type_id(self) -> str | None:
        """Cloud subtype, distinct from the integration protocol name."""
        return self._dev_sub_type_id

    @property
    def device_subtype(self) -> str:
        return self._device_subtype

    @property
    def protocol(self) -> dict[str, Any]:
        return self._protocol

    @property
    def ha_device_info(self) -> dict:
        from homeassistant.const import CONF_USERNAME

        from .account_data import account_unique_id

        return {
            "identifiers": {(DOMAIN, self._device_id)},
            "manufacturer": "Panasonic",
            "model": self._device_subtype,
            "name": self._device_name,
            "via_device": (
                DOMAIN,
                account_unique_id(
                    self._entry.data.get(CONF_USERNAME),
                    self._account.usr_id,
                ),
            ),
        }

    @property
    def climate_spec(self):
        return self._protocol.get("climate_spec")

    @property
    def humidifier_spec(self):
        return self._protocol.get("humidifier_spec")

    # --- Diagnostics telemetry ----------------------------------------------

    @property
    def last_status_ok(self) -> datetime | None:
        return getattr(self, "_last_status_ok", None)

    @property
    def last_status_error(self) -> str | None:
        return getattr(self, "_last_status_error", None)

    @property
    def last_command_ok(self) -> datetime | None:
        return getattr(self, "_last_command_ok", None)

    @property
    def last_command_error(self) -> str | None:
        return getattr(self, "_last_command_error", None)

    def protocol_verification_label(self) -> str:
        """Human-readable verification status for the active protocol."""
        level = self._protocol.get("verification", "unknown")
        if level == VERIFICATION_LIVE:
            return "已实机验证"
        if level == VERIFICATION_PROTOCOL:
            return "协议已验证·待实机确认"
        if level == VERIFICATION_EXPERIMENTAL:
            return "实验支持（APK 逆向）"
        return "未知"

    def diagnostics_snapshot(self) -> dict:
        """Redacted per-device state snapshot for diagnostics downloads."""
        protocol = self._protocol or {}
        last_status_ok = self.last_status_ok
        last_command_ok = self.last_command_ok
        return {
            "device_id": self._device_id,
            "device_name": self._device_name,
            "device_category": self.device_category,
            "dev_sub_type_id": self._dev_sub_type_id,
            "protocol": self._device_subtype,
            "verification": protocol.get("verification"),
            "verification_label": self.protocol_verification_label(),
            "categories": list(protocol.get("categories", ())),
            "status_get_url": getattr(self, "_url_get", None),
            "status_all_url": protocol.get("aux_get_url") or URL_GET_DEV,
            "status_set_url": getattr(self, "_url_set", None),
            "identity_placement": "top-level" if self._status_identity_top_level else "params",
            "last_status_poll": (
                last_status_ok.isoformat() if last_status_ok else None
            ),
            "last_status_poll_error": self.last_status_error,
            "last_command": (
                last_command_ok.isoformat() if last_command_ok else None
            ),
            "last_command_error": self.last_command_error,
            "raw_status_field_count": len(self._last_params),
            "raw_status_all_field_count": len(self._last_status_all_raw),
            "cached_command_keys": sorted(
                key for key, value in self.command_cache.items() if value is not None
            ),
            "safe_control_keys": sorted(self._safe_control_keys),
        }

    @property
    def declarative_sensors(self) -> tuple:
        return tuple(self._protocol.get("declarative_sensors", ()))

    @property
    def declarative_binary_sensors(self) -> tuple:
        return tuple(self._protocol.get("declarative_binary_sensors", ()))

    @property
    def declarative_switches(self) -> tuple:
        return tuple(self._protocol.get("declarative_switches", ()))

    @property
    def _has_laundry_settings(self) -> bool:
        return (self._device_subtype in laundry.SETTINGS_SUBTYPES
                and str(self._dev_sub_type_id) == laundry.SETTINGS_SUBTYPES[self._device_subtype])

    @property
    def declarative_numbers(self) -> tuple:
        if self._device_subtype in laundry.SETTINGS_SUBTYPES and not self._has_laundry_settings:
            return ()
        return tuple(self._protocol.get("declarative_numbers", ()))

    @property
    def declarative_buttons(self) -> tuple:
        return tuple(self._protocol.get("declarative_buttons", ()))

    @property
    def declarative_lights(self) -> tuple:
        return tuple(self._protocol.get("lights", ()))

    @property
    def has_yuba_sensors(self) -> bool:
        return bool(self._protocol.get("has_yuba_sensors", False))

    @property
    def command_cache(self) -> dict[str, Any]:
        return getattr(self, "_command_cache", {})

    # --- Fan / ERV / YUBA state properties ----------------------------------

    @property
    def is_on(self) -> bool:
        if self._power_via_run_mode:
            run_mode = self._int_param("runM")
            return run_mode is not None and run_mode not in (
                self._standby_run_mode,
                255,
            )
        return self._int_param("runSta") == 1

    @property
    def preset_modes(self) -> list[str]:
        return list(self._option_to_run_mode.keys())

    @property
    def preset_mode(self) -> str | None:
        return self.current_run_mode

    @property
    def percentage_step(self) -> int | None:
        if not self._air_volume_steps:
            return None
        return max(1, 100 // len(self._air_volume_steps))

    @property
    def percentage(self) -> int | None:
        if not self._air_volume_steps:
            return None
        if not self.is_on:
            return 0

        current_air_volume = self._int_param("airVo")
        try:
            current_index = self._air_volume_steps.index(current_air_volume)
        except ValueError:
            current_index = 0

        return ((current_index + 1) * 100) // len(self._air_volume_steps)

    @property
    def run_mode_options(self) -> list[str]:
        return list(self._option_to_run_mode.keys())

    @property
    def current_run_mode(self) -> str | None:
        if not self._run_mode_to_option:
            return None
        return self._run_mode_to_option.get(self._int_param("runM"))

    @property
    def supports_run_mode_select(self) -> bool:
        return bool(self._option_to_run_mode)

    @property
    def extra_selects(self) -> tuple[dict, ...]:
        return self._extra_selects

    def field_value(self, field: str):
        """Return the latest value for a protocol field."""
        if field in self._last_params:
            return self._last_params.get(field)
        return self.command_cache.get(field)

    def supports_control_field(self, field: str) -> bool:
        """Return True when the current protocol allows writing ``field``."""
        wire_field = self._set_field_name_map.get(field, field)
        return wire_field in self._safe_control_keys

    @property
    def supports_fan_entity(self) -> bool:
        return self._supports_fan_entity

    @property
    def supports_holiday_switch(self) -> bool:
        return self._supports_holiday_switch

    @property
    def extra_state_attributes(self) -> dict:
        if self.device_category is not None and self.device_category not in ERV_CATEGORIES:
            attrs = {
                "device_id": self._device_id,
                "device_category": self.device_category,
                "device_subtype": self._device_subtype,
                "offline": self._last_params.get("offline"),
            }
            for key in (
                "lightSet", "timeSet", "timeHourLeft", "timeMinuteLeft",
                "alarmStatus", "otaStatus", "warmTempset", "windDirectionSet",
                "windKindSet",
            ):
                if key in self._last_params:
                    attrs[key] = self._last_params[key]
            return attrs
        attrs = {
            "device_id": self._device_id,
            "device_category": self.device_category,
            "device_subtype": self._device_subtype,
            "air_volume": self._last_params.get("airVo"),
            "run_mode": self._last_params.get("runM"),
            "holiday_mode": self._last_params.get("holM"),
            "filter_setting": self._last_params.get("filSet"),
            "sa_filter_ex": self._last_params.get("saFilEx"),
            "ra_filter_ex": self._last_params.get("raFilEx"),
            "sa_filter_cl": self._last_params.get("saFilCl"),
            "ra_filter_cl": self._last_params.get("raFilCl"),
            "oa_pm25": self._last_params.get("oaPMC"),
            "sa_pm25": self._last_params.get("saPMC"),
            "ra_pm25": self._last_params.get("raPMC"),
            "oa_humidity": self._last_params.get("oaHumC"),
            "ra_humidity": self._last_params.get("raHumC"),
            "oa_temperature": self._last_params.get("oaTeC"),
            "sa_temperature": self._last_params.get("saTeC"),
            "ra_temperature": self._last_params.get("raTeC"),
            "ra_co2": self._last_params.get("raCO2C", self._last_params.get("raCo2C")),
            "ra_tvoc": self._last_params.get("raTVC", self._last_params.get("raTvC")),
            "offline": self._last_params.get("offline"),
        }
        for key in (
            "preSet",
            "preM",
            "userSupWind",
            "userExhWind",
            "oaFilEx",
            "pmSen",
            "coSen",
            "tvSen",
            "oaFilExTL",
            "saFilExTL",
            "raFilExTL",
            "lightSet",
            "timeSet",
            "timeHourLeft",
            "timeMinuteLeft",
            "alarmStatus",
            "otaStatus",
            "warmTempset",
            "windDirectionSet",
            "windKindSet",
        ):
            if key in self._last_params:
                attrs[key] = self._last_params.get(key)
        return attrs

    def _int_param(self, key: str) -> int | None:
        raw = self._last_params.get(key)
        if raw in (None, ""):
            return None
        try:
            return int(raw)
        except (TypeError, ValueError):
            return None

    # --- Control methods ----------------------------------------------------

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
    ) -> None:
        """Turn the fan/ERV/purifier/YUBA on."""
        if self._power_via_run_mode:
            target_mode = self._option_to_run_mode.get(
                preset_mode, self._default_on_run_mode
            )
            if target_mode is not None:
                await self.async_send_command(self._run_mode_changes(target_mode))
            return

        if self._single_field_commands:
            commands = [{"runSta": 1}]
            if percentage is not None:
                air_volume = self._percentage_to_air_volume(percentage)
                if air_volume is not None:
                    commands.append({"airVo": air_volume, **self._speed_linked_changes})
            if preset_mode in self._option_to_run_mode:
                commands.append(
                    self._run_mode_changes(self._option_to_run_mode[preset_mode])
                )
            await self._async_send_command_sequence(commands)
            return

        changes: dict[str, Any] = {"runSta": 1}
        if percentage is not None:
            air_volume = self._percentage_to_air_volume(percentage)
            if air_volume is not None:
                changes["airVo"] = air_volume
                changes.update(self._speed_linked_changes)
        if preset_mode in self._option_to_run_mode:
            changes.update(
                self._run_mode_changes(self._option_to_run_mode[preset_mode])
            )
        await self.async_send_command(changes)

    async def async_turn_off(self) -> None:
        """Turn the fan/ERV/purifier/YUBA off."""
        if self._power_via_run_mode:
            await self.async_send_command({"runM": self._standby_run_mode})
            return
        await self.async_send_command({"runSta": 0})

    async def async_set_percentage(self, percentage: int) -> None:
        """Set air volume using HA percentage semantics."""
        if percentage == 0:
            await self.async_turn_off()
            return

        air_volume = self._percentage_to_air_volume(percentage)
        if air_volume is None:
            _LOGGER.warning("Unsupported percentage requested: %s", percentage)
            return

        speed_change = {"airVo": air_volume, **self._speed_linked_changes}

        if self._in_sleep_mode():
            exit_mode = self._sleep_exit_run_mode()
            if exit_mode is not None:
                if self._single_field_commands:
                    commands = []
                    if not self.is_on:
                        commands.append({"runSta": 1})
                    commands.append({"runM": exit_mode, **speed_change})
                    await self._async_send_command_sequence(commands)
                else:
                    await self.async_send_command(
                        {"runSta": 1, "runM": exit_mode, **speed_change}
                    )
                return

        if self._single_field_commands:
            commands = []
            if not self.is_on:
                commands.append({"runSta": 1})
            commands.append(speed_change)
            await self._async_send_command_sequence(commands)
            return

        await self.async_send_command({"runSta": 1, **speed_change})

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set run mode using HA preset modes."""
        if preset_mode not in self._option_to_run_mode:
            _LOGGER.warning("Unsupported run mode requested: %s", preset_mode)
            return

        if self._power_via_run_mode:
            await self.async_send_command(
                self._run_mode_changes(self._option_to_run_mode[preset_mode])
            )
            return

        if self._single_field_commands:
            commands = []
            if not self.is_on:
                commands.append({"runSta": 1})
            commands.append(
                self._run_mode_changes(self._option_to_run_mode[preset_mode])
            )
            await self._async_send_command_sequence(commands)
            return

        await self.async_send_command(
            {"runSta": 1, **self._run_mode_changes(self._option_to_run_mode[preset_mode])}
        )

    async def async_set_run_mode(self, option: str) -> None:
        """Set the run mode via select entity."""
        run_mode = self._option_to_run_mode.get(option)
        if run_mode is None:
            _LOGGER.warning("Unsupported run mode requested: %s", option)
            return

        if self._power_via_run_mode:
            await self.async_send_command(self._run_mode_changes(run_mode))
            return

        if self._single_field_commands:
            commands = []
            if not self.is_on:
                commands.append({"runSta": 1})
            commands.append(self._run_mode_changes(run_mode))
            await self._async_send_command_sequence(commands)
            return

        await self.async_send_command({"runSta": 1, **self._run_mode_changes(run_mode)})

    @serialized
    async def async_set_field(self, field: str, value: Any) -> None:
        """Set a single protocol field exposed through an auxiliary entity."""
        if not self.supports_control_field(field):
            _LOGGER.warning("Unsupported control field requested: %s", field)
            return
        if field == "cool" and self._device_subtype == ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
            status = await self._fetch_status()
            if (not status or self._device_subtype != ac.DEVICE_SUBTYPE_AC_SPLIT_0900
                    or self.is_restricted_split or value not in (0, 1)):
                raise ValueError("Moist cooling unavailable")
            changes = ac.moist_cool_command(status, bool(value))
            await self.async_send_command(changes, _split_sparse=True)
            return
        await self.async_send_command({field: value})

    async def async_set_fields(self, fields: dict[str, Any]) -> None:
        """Set multiple protocol fields atomically in one SET command."""
        await self.async_send_command(dict(fields))

    async def _timer_request(self, endpoint: str, params: dict | None = None, *, retry: bool = True) -> dict:
        """Use the AirconCommon page's top-level device identity contract."""
        if self._device_subtype != ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
            raise ValueError("Weekly timers require AirconCommon")
        generation = self._account.generation
        body = {"id": 100, "usrId": self._account.usr_id,
                "deviceId": self._device_id, "token": self._token}
        if params is not None:
            body["params"] = params
        async with async_timeout.timeout(10):
            response = await self._get_clientsession().post(
                f"https://app.psmartcloud.com/App/{endpoint}", json=body,
                headers=self._get_headers(), ssl=psmartcloud_fingerprint())
            response.raise_for_status()
            result = await response.json()
        if not isinstance(result, dict):
            raise RuntimeError("Invalid timer response")
        code = self._response_error_code(result)
        if code in AUTH_ERROR_CODES and retry:
            if await self._account.async_refresh_session(seen_generation=generation):
                return await self._timer_request(endpoint, params, retry=False)
        if (code and code != "0") or result.get("error"):
            raise RuntimeError(f"Panasonic timer request failed (code {code or 'unknown'})")
        return result

    async def async_get_weekly_timers(self) -> list:
        result = await self._timer_request("ACGetAirconTimerNewProtocol")
        results = result.get("results")
        if not isinstance(results, dict):
            raise ValueError("Invalid weekly timer response")
        return ac.validate_week_list(results.get("weekList"))

    async def async_change_weekly_timers(self, mutate, *, require_enabled: bool = False) -> list:
        """Serialize local writes and reject changed or unverifiable snapshots.

        Other app clients are not covered by this lock. A cloud write between
        the second read and SET can still be overwritten: no CAS is exposed.
        """
        async with self._timer_lock:
            if require_enabled and await self.async_get_timer_status() != 1:
                raise ValueError("Timer master switch is off; turn it on before creating an event")
            original = await self.async_get_weekly_timers()
            updated = deepcopy(original)
            mutate(updated)
            ac.validate_week_list(updated)
            if original != await self.async_get_weekly_timers():
                raise RuntimeError("Timer schedule changed concurrently; retry")
            try:
                await self._timer_request("ACSetAirconTimerNewProtocol", {"weekList": updated})
                actual = await self.async_get_weekly_timers()
            except Exception as err:
                raise RuntimeError("Timer write may have applied; refresh before retrying") from err
            if ac.canonical_week_list(actual) != ac.canonical_week_list(updated):
                raise RuntimeError("Timer write could not be verified; refresh before retrying")
            return actual

    async def async_get_timer_status(self) -> int:
        response = await self._timer_request("ACGetAirconFixTimeStatusInfo")
        results = response.get("results")
        value = results.get("fixTimeStatus") if isinstance(results, dict) else None
        if type(value) is not int or value not in (0, 1):
            self._timer_status = None
            raise ValueError("Invalid timer master switch response")
        self._timer_status = value
        return value

    async def async_set_timer_status(self, enabled: bool) -> None:
        async with self._timer_lock:
            await self.async_get_timer_status()
            try:
                await self._timer_request("ACSetAirconFixTimeStatusInfo", {"fixTimeStatus": int(enabled)})
                if await self.async_get_timer_status() != int(enabled):
                    raise RuntimeError("Timer master switch readback mismatch")
            except Exception:
                self._timer_status = None
                raise

    @serialized
    async def async_set_split_sleep(self, enabled: bool) -> None:
        """Send sleep only after a fresh AirconCommon status read."""
        if self._device_subtype != ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
            raise ValueError("Sleep action is only supported for AirconCommon")
        status = await self._fetch_status()
        if self._device_subtype != ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
            raise ValueError("AirconCommon protocol no longer active")
        changes = ac.split_ac_sleep_command(status or {}, enabled)
        if changes is None:
            raise ValueError("Sleep requires a powered-on device with sleep capability and valid status")
        await self.async_send_command(changes, _split_sparse=True)

    @serialized
    async def async_set_split_boost(self, target: str, enabled: bool) -> None:
        """Serialize the two boost switches, which share one wire bit."""
        async with self._boost_lock:
            if self._device_subtype != ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
                raise ValueError("Boost requires AirconCommon")
            status = await self._fetch_status()
            if self._device_subtype != ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
                raise ValueError("AirconCommon protocol no longer active")
            changes = ac.split_ac_boost_command(status or {}, target, enabled)
            if changes is None:
                raise ValueError("Invalid boost capability or status")
            if not changes:
                self.async_set_updated_data(status)
                return
            if "highCool" not in changes:
                # Official MorePage powers on first. Never trust the optimistic
                # update or a queued command ID as proof the device started.
                await self.async_send_command(changes, refresh=False, _split_sparse=True)
                for _ in range(5):
                    await asyncio.sleep(1)
                    status = await self._fetch_status()
                    if self._device_subtype != ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
                        raise ValueError("AirconCommon protocol no longer active")
                    if status and str(status.get("runStatus")) == "48":
                        break
                else:
                    await self.async_request_refresh()
                    raise TimeoutError("Power-on not confirmed; boost was not sent")
                # Report confirmed power even if the second step fails.
                self.async_set_updated_data(status)
                changes = ac.split_ac_boost_command(status, target, enabled)
                if changes is None:
                    raise ValueError("Invalid boost capability or status after power-on")
                if not changes:
                    return
            await self.async_send_command(changes, _split_sparse=True)

    def _run_mode_changes(self, run_mode: int) -> dict:
        """Return the run-mode change plus any protocol-linked field changes."""
        changes = {"runM": run_mode}
        changes.update(self._run_mode_linked_changes.get(run_mode, {}))
        time_field = self._run_mode_time_fields.get(run_mode)
        if time_field:
            try:
                time_value = int(self._last_params.get(time_field))
            except (TypeError, ValueError):
                time_value = None
            if time_value is not None and time_value != 255:
                changes.setdefault("timeSet", time_value)
        remembered = getattr(self, "_run_mode_remembered_fields", {}).get(
            run_mode, {}
        )
        for target_field, source_field in remembered.items():
            raw_value = self._last_params.get(source_field)
            # JDBQVL2 ventilation: zero is valid; never coerce arbitrary values.
            if source_field == "remVentilationWindVoSet" and str(raw_value) not in ("0", "1"):
                continue
            try:
                rem_value = int(raw_value)
            except (TypeError, ValueError):
                rem_value = None
            if rem_value is None or rem_value == 255:
                continue
            if target_field == "timeSet" and rem_value == 0:
                continue
            changes.setdefault(target_field, rem_value)
        if (
            self._in_sleep_mode()
            and run_mode != self._sleep_run_mode
            and self._pre_sleep_air_volume is not None
        ):
            changes.setdefault("airVo", self._pre_sleep_air_volume)
        return changes

    def _in_sleep_mode(self) -> bool:
        return (
            self._sleep_run_mode is not None
            and self._int_param("runM") == self._sleep_run_mode
        )

    def _sleep_exit_run_mode(self) -> int | None:
        if self._pre_sleep_run_mode is not None:
            return self._pre_sleep_run_mode
        return self._sleep_exit_default_run_mode

    def _remember_pre_sleep_state(self, params: dict) -> None:
        if self._sleep_run_mode is None:
            return
        raw_mode = params.get("runM")
        raw_air = params.get("airVo")
        if raw_mode is None or raw_air is None:
            return
        try:
            run_mode = int(raw_mode)
            air_volume = int(raw_air)
        except (TypeError, ValueError):
            return
        if run_mode == self._sleep_run_mode or run_mode not in self._run_mode_to_option:
            return
        self._pre_sleep_run_mode = run_mode
        if air_volume in self._air_volume_steps:
            self._pre_sleep_air_volume = air_volume

    def _protocol_category_matches(self, protocol: dict) -> bool:
        """Return True when ``protocol`` belongs to this device's category."""
        category = extract_device_category(self._device_id)
        if not category:
            return True
        categories = protocol.get("categories")
        if not categories:
            return True
        return category in categories

    def _protocol_allowed_for_device(self, protocol: dict) -> bool:
        """Gate protocols by category bucket and devSubTypeId prefix."""
        if protocol is double_laundry.PROTOCOL:
            return double_laundry.matches(self.device_category, self._dev_sub_type_id)
        if not self._protocol_category_matches(protocol):
            return False
        prefixes = protocol.get("dev_sub_type_prefixes")
        if not prefixes:
            return True
        sub_type = str(self._dev_sub_type_id or "").upper()
        if protocol.get("exact_sub_type"):
            return sub_type.strip() in prefixes
        return any(sub_type.startswith(prefix) for prefix in prefixes)

    @property
    def is_restricted_split(self) -> bool:
        return (str(getattr(self, "_dev_sub_type_id", "")).strip().upper() in ac.RESTRICTED_SPLIT_IDS
                and extract_device_category(self._device_id) == "0900")

    def _pinned_subtype(self) -> str | None:
        """Return the protocol pinned to this device's category + devSubTypeId."""
        if self.is_restricted_split:
            return ac.DEVICE_SUBTYPE_AC_SPLIT_0900
        for subtype, protocol in SUPPORTED_PROTOCOLS.items():
            if (
                protocol.get("pin_by_dev_sub_type")
                and protocol.get("dev_sub_type_prefixes")
                and self._protocol_allowed_for_device(protocol)
            ):
                return subtype
        return None

    @serialized
    async def _async_send_command_sequence(self, commands: list[dict]) -> None:
        for index, changes in enumerate(commands):
            await self.async_send_command(
                changes,
                refresh=index == len(commands) - 1,
            )

    def _percentage_to_air_volume(self, percentage: int) -> int | None:
        if not self._air_volume_steps or percentage <= 0:
            return None
        level_count = len(self._air_volume_steps)
        level = min(level_count, max(1, (percentage * level_count + 99) // 100))
        return self._air_volume_steps[level - 1]

    # --- Status polling & protocol convergence ------------------------------

    async def _read_double_status(self, *, refresh_session: bool = False) -> dict:
        """Read the two panel queries. A diagnostics download never reauthenticates."""
        generation = self._account.generation
        parts = []
        for label, query in (("故障", double_laundry.FAULT_QUERY), ("状态", self._protocol)):
            body = await self._request_status_endpoint(query)
            if not isinstance(body, dict):
                raise double_laundry.DoubleStatusError(f"双筒{label}响应格式异常")
            code = self._response_error_code(body)
            if code in AUTH_ERROR_CODES and refresh_session:
                if await self._account.async_refresh_session(seen_generation=generation):
                    return await self._read_double_status()
            if code not in ("", "0") or body.get("error"):
                # Do not surface raw cloud messages or session material.
                detail = code if code.isdecimal() and len(code) <= 6 else "未知"
                raise double_laundry.DoubleStatusError(f"双筒{label}查询错误码 {detail}")
            result = body.get("results")
            if not isinstance(result, dict):
                raise double_laundry.DoubleStatusError(f"双筒{label}结果缺失")
            parts.append(result)
        return double_laundry.parse_status(*parts)

    async def _fetch_status(self, *, _retried: bool = False):
        """Fetch the current device status using category-aware probing."""
        if self._device_subtype == double_laundry.DOUBLE_WASHER:
            data = await self._read_double_status(refresh_session=not _retried)
            self._last_params = self.data = data
            return data
        if self._device_subtype == DEVICE_SUBTYPE_UNSUPPORTED:
            status_all = await self._request_status_all()
            merged = status_all or {}
            self._last_params = merged
            self.data = merged
            return merged

        seen_generation = self._account.generation
        revision = getattr(self, "_write_revision", 0)
        pinned_subtype = self._pinned_subtype()
        if pinned_subtype:
            probe_order = [pinned_subtype]
        else:
            probe_order = []
            # If the stored subtype belongs to this device's category, try it
            # first. If a legacy entry was mis-pinned across categories (e.g.
            # a 0820 YUBA stored as MIDERV in v1.11.0), probe the device's
            # true category bucket first so it migrates cleanly, keeping the
            # stored subtype as fallback.
            if (
                self._device_subtype in SUPPORTED_PROTOCOLS
                and self._protocol_category_matches(
                    SUPPORTED_PROTOCOLS[self._device_subtype]
                )
            ):
                probe_order.append(self._device_subtype)
            for subtype, protocol in SUPPORTED_PROTOCOLS.items():
                if subtype in probe_order:
                    continue
                if self._protocol_allowed_for_device(protocol):
                    probe_order.append(subtype)
            if (
                self._device_subtype in SUPPORTED_PROTOCOLS
                and self._device_subtype not in probe_order
            ):
                probe_order.append(self._device_subtype)

        dynamic_protocol = None if pinned_subtype else self._dynamic_protocol()
        dynamic_subtype = dynamic_protocol["label"] if dynamic_protocol else None
        if dynamic_subtype:
            probe_order.append(dynamic_subtype)

        candidates: list[tuple[int, int, int, int, int, str, dict]] = []
        probe_errors = []

        for subtype in probe_order:
            if subtype == dynamic_subtype and dynamic_protocol is not None:
                protocol = dynamic_protocol
            else:
                protocol = SUPPORTED_PROTOCOLS[subtype]
            try:
                json_data = await self._request_status(protocol)
            except Exception as err:
                _LOGGER.debug("Fetch status failed via %s: %s", subtype, err)
                continue

            if not isinstance(json_data, dict):
                continue

            error = json_data.get("error")
            if isinstance(error, dict) and "token" in str(error.get("message", "")):
                raise RuntimeError(
                    f"Panasonic device token rejected for {self._device_id}: {error}"
                )

            error_code = self._response_error_code(json_data)
            if error_code in AUTH_ERROR_CODES:
                probe_errors.append((subtype, json_data))
                _LOGGER.debug(
                    "Status probe returned auth error for %s via %s: %s",
                    self._device_id,
                    subtype,
                    json_data,
                )
                break
            if error_code and error_code != "0":
                probe_errors.append((subtype, json_data))
                _LOGGER.debug(
                    "Status probe returned error for %s via %s: %s",
                    self._device_id,
                    subtype,
                    json_data,
                )
                continue

            results = json_data.get("results")
            if not isinstance(results, dict) or not results:
                _LOGGER.debug(
                    "Status probe returned empty/invalid results for %s via %s: %s",
                    self._device_id,
                    subtype,
                    json_data,
                )
                continue

            merged = protocol["default_params"].copy()
            merged.update(results)
            if subtype in (laundry.DEVICE_SUBTYPE_WASHER_0600, laundry.DEVICE_SUBTYPE_DRYER_0610):
                laundry.normalize_status(merged)
            if subtype == ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
                if self.is_restricted_split:
                    merged["tempType"] = ac.wh_temp_type(results)
                    if merged["tempType"] is None:
                        merged.pop("setTemperature", None)
                # Do not infer standby or cooling from defaults for boost actions.
                for key in ("runStatus", "runMode", "setTemperature"):
                    if key not in results:
                        merged.pop(key, None)
            if protocol.get("raw_signature_keys"):
                raw_source = (
                    (self._last_status_all_raw or {})
                    if protocol.get("uses_status_all")
                    else (self._last_status_raw or results)
                )
                signature_score = sum(
                    1 for key in protocol["raw_signature_keys"] if key in raw_source
                )
            elif protocol.get("uses_status_all"):
                raw_status_all = self._last_status_all_raw or {}
                raw_keys = set(protocol.get("status_all_field_map", {}).keys())
                signature_score = sum(
                    1 for key in raw_keys if key in raw_status_all
                )
            elif protocol.get("status_all_field_map"):
                raw_status = self._last_status_raw or {}
                raw_keys = set(protocol.get("status_all_field_map", {}).keys())
                signature_score = sum(
                    1 for key in raw_keys if key in raw_status
                )
            else:
                signature_score = sum(
                    1 for key in protocol.get("signature_keys", set()) if key in results
                )

            min_signature_score = protocol.get("min_signature_score", 0)
            if (
                subtype != dynamic_subtype
                and subtype != self._device_subtype
                and signature_score < min_signature_score
            ):
                _LOGGER.debug(
                    "Status probe rejected %s for %s: signature score %d < %d",
                    subtype,
                    self._device_id,
                    signature_score,
                    min_signature_score,
                )
                continue

            if subtype == dynamic_subtype:
                signature_score = len(results)
                known_run_mode = 1
                probe_priority = 0
            else:
                known_run_mode = self._known_run_mode_score(protocol, results)
                probe_priority = (
                    protocol.get("probe_priority", 0)
                    if signature_score >= min_signature_score
                    else 0
                )

            candidates.append(
                (
                    probe_priority,
                    known_run_mode,
                    signature_score,
                    len(results),
                    -probe_order.index(subtype),
                    subtype,
                    merged,
                )
            )

        if not candidates:
            if probe_errors:
                last_error = probe_errors[-1][1]
                last_code = self._response_error_code(last_error)
                if last_code in AUTH_ERROR_CODES and not _retried:
                    refreshed = await self._account.async_refresh_session(
                        seen_generation=seen_generation
                    )
                    if refreshed:
                        return await self._fetch_status(_retried=True)
                raise RuntimeError(
                    f"Could not fetch status for {self._device_id}: {last_error}"
                )
            return None

        if revision != getattr(self, "_write_revision", 0):
            return self._last_params  # poll started before a successful write
        _, _, _, _, _, detected_subtype, merged = max(candidates)

        if detected_subtype != self._device_subtype:
            if detected_subtype == dynamic_subtype:
                _LOGGER.info(
                    "Using dynamic vendor endpoints for device %s (devSubTypeId=%s)",
                    self._device_id,
                    self._dev_sub_type_id,
                )
                self._apply_protocol(detected_subtype, dynamic_protocol)
            else:
                _LOGGER.info(
                    "Detected subtype %s for device %s",
                    detected_subtype,
                    self._device_id,
                )
                self._apply_protocol(detected_subtype)
                self._persist_detected_subtype(detected_subtype)
        elif pinned_subtype:
            self._persist_detected_subtype(pinned_subtype)

        self._last_params = merged
        self._remember_pre_sleep_state(merged)
        self.data = merged
        return merged

    def _persist_detected_subtype(self, detected_subtype: str) -> None:
        """Persist runtime subtype upgrades so old config entries self-heal."""
        devices = dict(self._entry.data.get(CONF_DEVICES) or {})
        current = dict(devices.get(self._device_id) or {})
        if current.get(CONF_DEVICE_SUBTYPE) == detected_subtype:
            return
        current[CONF_DEVICE_SUBTYPE] = detected_subtype
        devices[self._device_id] = current
        self._hass.config_entries.async_update_entry(
            self._entry,
            data={**self._entry.data, CONF_DEVICES: devices},
        )

    def _known_run_mode_score(self, protocol: dict, results: dict) -> int:
        run_mode_map = protocol.get("run_mode_to_option", {})
        if "runM" not in results:
            return 0
        try:
            return 1 if int(results["runM"]) in run_mode_map else 0
        except (TypeError, ValueError):
            return 0

    async def _request_status(self, protocol: dict):
        if protocol.get("status_all_only"):
            status_all = await self._request_status_all()
            self._last_status_all_raw = status_all or {}
            if not status_all:
                return None
            field_map = protocol.get("status_all_field_map", {})
            mapped = {
                internal: status_all[external]
                for external, internal in field_map.items()
                if external in status_all
            }
            results = {
                key: value
                for key, value in status_all.items()
                if key not in field_map
            }
            results.update(mapped)
            return {"results": results}

        if protocol.get("uses_status_all"):
            json_data = await self._request_status_endpoint(protocol)
            if json_data is None:
                return None
            status_all = await self._request_status_all()
            self._last_status_all_raw = status_all or {}
            if status_all:
                field_map = protocol.get("status_all_field_map", {})
                mapped = {
                    internal: status_all[external]
                    for external, internal in field_map.items()
                    if external in status_all
                }
                results = json_data.get("results")
                if isinstance(results, dict):
                    results.update(mapped)
                    json_data["results"] = results
                else:
                    json_data["results"] = mapped
            return json_data

        json_data = await self._request_status_endpoint(protocol)
        if json_data is None:
            return None

        field_map = protocol.get("status_all_field_map")
        if field_map:
            results = json_data.get("results")
            if isinstance(results, dict):
                self._last_status_raw = results
                mapped = {
                    internal: results[external]
                    for external, internal in field_map.items()
                    if external in results
                }
                new_results = {
                    key: value
                    for key, value in results.items()
                    if key not in field_map
                }
                new_results.update(mapped)
                json_data["results"] = new_results

        if self._aux_get_url and self._aux_sensor_keys and protocol is self._protocol:
            aux = await self._request_status_aux(
                self._aux_get_url,
                self._aux_sensor_keys,
                protocol.get("status_request_id", 2),
            )
            if aux:
                results = json_data.get("results")
                if isinstance(results, dict):
                    results.update(aux)
        return json_data

    async def _request_status_aux(
        self,
        aux_get_url: str | None = None,
        aux_sensor_keys: set[str] | None = None,
        request_id: int | None = None,
    ) -> dict | None:
        url = aux_get_url or self._aux_get_url
        keys = aux_sensor_keys if aux_sensor_keys is not None else self._aux_sensor_keys
        if not url or not keys:
            return None
        payload = {
            "id": request_id if request_id is not None else self._status_request_id,
            "params": {
                "token": self._token,
                "deviceId": self._device_id,
                "usrId": self._account.usr_id,
            },
        }
        session = self._get_clientsession()
        try:
            async with async_timeout.timeout(10):
                response = await session.post(
                    url,
                    json=payload,
                    headers=self._get_headers(),
                    ssl=psmartcloud_fingerprint(),
                )
                data = await response.json()
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Aux sensor fetch failed for %s: %s", self._device_id, err)
            return None
        results = data.get("results")
        if not isinstance(results, dict):
            return None
        return {key: value for key, value in results.items() if key in keys}

    async def _request_status_all(self) -> dict | None:
        payload = {
            "id": 3,
            "uiVersion": 4.0,
            "params": {
                "realFamilyId": self._account.real_family_id,
                "familyId": self._account.family_id,
                "usrId": self._account.usr_id,
            },
        }
        session = self._get_clientsession()
        try:
            async with async_timeout.timeout(10):
                response = await session.post(
                    URL_GET_DEV,
                    json=payload,
                    headers=self._get_headers(),
                    ssl=psmartcloud_fingerprint(),
                )
                dev_res = await response.json()
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("statusAll fetch failed for %s: %s", self._device_id, err)
            return None

        for dev in dev_res.get("results", {}).get("devList", []):
            if dev.get("deviceId") == self._device_id:
                status_all = dev.get("params", {}).get("statusAll") or {}
                return self._normalize_status_all(status_all)
        return None

    @staticmethod
    def _normalize_status_all(status_all: dict) -> dict:
        normalized = {}
        for key, value in status_all.items():
            try:
                normalized[key] = int(value)
            except (TypeError, ValueError):
                normalized[key] = value
        return normalized

    def _remember_route_cookie(self, response, generation: int) -> None:
        """Reuse only the cloud route cookie on this device; never replace SSID."""
        cookie = getattr(response, "cookies", {}).get("acw_tc")
        if cookie and re.fullmatch(r"[A-Za-z0-9._=%+-]{1,512}", cookie.value):
            self._route = (generation, asyncio.get_running_loop().time() + 300, cookie.value)

    async def _request_status_endpoint(self, protocol: dict):
        if protocol.get("status_identity_top_level"):
            payload: dict[str, Any] = {
                "id": protocol.get("status_request_id", 2),
                CONF_USR_ID: self._account.usr_id,
                CONF_DEVICE_ID: self._device_id,
                CONF_TOKEN: self._token,
            }
        else:
            payload = {
                "id": protocol.get("status_request_id", 2),
                "params": {
                    "token": self._token,
                    "deviceId": self._device_id,
                    "usrId": self._account.usr_id,
                },
            }
        if protocol.get("status_ui_version") is not None:
            payload["uiVersion"] = protocol["status_ui_version"]
        session = self._get_clientsession()
        generation = self._account.generation if self._device_subtype == fridge.DEVICE_SUBTYPE_FRIDGE_11 else None
        async with async_timeout.timeout(10):
            response = await session.post(
                protocol["get_url"],
                json=payload,
                headers=self._get_headers(
                    use_xtoken=protocol.get("use_xtoken_header", False)
                ),
                ssl=psmartcloud_fingerprint(),
            )
            if generation is not None:
                self._remember_route_cookie(response, generation)
            return await response.json()

    # --- Unified SET dispatcher ---------------------------------------------

    async def async_apply_preset(self, options: dict) -> None:
        """Apply one validated split AC preset to one fresh snapshot."""
        if self._device_subtype != ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
            raise ValueError("Preset requires a split air conditioner")
        await self.async_send_command({}, _preset=dict(options))

    @serialized
    async def async_send_command(
        self,
        changes: dict,
        *,
        refresh: bool = True,
        _retried: bool = False,
        _split_sparse: bool = False,
        _preset: dict | None = None,
    ) -> None:
        """Send a control request using the active protocol's payload contract."""
        if not self._url_set:
            _LOGGER.warning(
                "Control not supported for device %s (%s)",
                self._device_id,
                self._device_subtype,
            )
            return

        if _preset is not None and self._device_subtype != ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
            raise ValueError("Cannot apply preset after a protocol change")
        seen_generation = self._account.generation
        internal_changes = dict(changes)
        if self._set_field_name_map:
            wire_changes = {
                self._set_field_name_map.get(key, key): value
                for key, value in changes.items()
            }
        else:
            wire_changes = dict(changes)

        if (self._device_subtype == ac.DEVICE_SUBTYPE_AC_SPLIT_0900
                and "sleep" in wire_changes and not _split_sparse):
            raise ValueError("AirconCommon sleep requires its guarded sparse action")
        if _split_sparse and self._device_subtype != ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
            raise ValueError("Sparse command requires AirconCommon")
        extra_sparse_keys = {"rd", "aidSleep"} if _split_sparse else set()
        if _split_sparse and wire_changes.get("cool") == 1 and wire_changes.get("nanoeX") == 0:
            extra_sparse_keys.add("nanoeX")
        allowed_changes = {
            key: value
            for key, value in wire_changes.items()
            if key in self._safe_control_keys or key in extra_sparse_keys
        }
        if wire_changes and not allowed_changes:
            _LOGGER.warning(
                "No writable control fields in command for %s: %s",
                self._device_id,
                sorted(wire_changes),
            )
            return

        if self._sparse_control_payload or _split_sparse:
            # Sparse single-field protocols (0840 humidifier, 0630 knob):
            # send ONLY the requested changed fields (plus identity if nested).
            current_params = dict(allowed_changes)
            if not self._set_identity_top_level:
                current_params[CONF_DEVICE_ID] = self._device_id
                current_params[CONF_TOKEN] = self._token
                current_params[CONF_USR_ID] = self._account.usr_id
            params = {
                key: current_params[key]
                for key in current_params
                if key in self._safe_control_keys or key in extra_sparse_keys
                or key in (CONF_DEVICE_ID, CONF_TOKEN, CONF_USR_ID)
            }
        else:
            latest_params = None
            if self._merge_current_status_for_control:
                initial_subtype = self._device_subtype
                latest_params = await self._fetch_status()
                if initial_subtype != self._device_subtype or not latest_params:
                    raise ValueError("No fresh device snapshot; command cancelled")
                if self._device_subtype == ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
                    if _preset is not None:
                        allowed_changes = ac.preset_changes(latest_params, _preset)
                    else:
                        allowed_changes = ac.heat_guard(latest_params, allowed_changes)
                    if self.is_restricted_split:
                        if latest_params.get("tempType") not in (0, 1):
                            raise ValueError("Split AC temperature scale not confirmed")
                        scale = 1 + latest_params["tempType"]
                        target = allowed_changes.get("setTemperature", latest_params["setTemperature"])
                        if not 16 * scale <= int(target) <= 30 * scale:
                            raise ValueError("Split AC setpoint incompatible with current scale")
                        allowed_changes["buzzer"] = 65
                    internal_changes.update(allowed_changes)

            if self._device_subtype in laundry.SETTINGS_SUBTYPES:
                if not latest_params or str(latest_params.get("remoteStatus")) != "1":
                    raise ValueError("Laundry remote control not confirmed")
                if laundry.SETTING_KEYS.intersection(allowed_changes):
                    if not self._has_laundry_settings:
                        raise ValueError("Unsupported laundry subtype")
                    allowed_changes = laundry.setting_changes(
                        self._device_subtype, latest_params, allowed_changes
                    )
            if (self._device_subtype == fridge.DEVICE_SUBTYPE_FRIDGE_0100
                    and self._protocol is fridge.FRIDGE_16):
                allowed_changes = fridge.fridge16_changes(latest_params or {}, allowed_changes)
                internal_changes.update(allowed_changes)
            if self._device_subtype == fridge.DEVICE_SUBTYPE_FRIDGE_11:
                allowed_changes = fridge.fridge11_changes(latest_params or {}, allowed_changes)
                internal_changes.update(allowed_changes)
            current_params = self._control_params.copy()
            if self._merge_current_status_for_control:
                # Build the echo payload exclusively from this read. A stale
                # command or a status-only action bit must not start a device.
                merged_status = dict(latest_params or {})
                if self._device_subtype in laundry.SETTINGS_SUBTYPES:
                    merged_status.pop("startType", None)
                    merged_status.pop("smartCloudProgram", None)
                if self._device_subtype == ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
                    if str(merged_status.get("elecHeatEx")) != "1":
                        merged_status.pop("elecHeat", None)
                    if self.is_restricted_split:
                        merged_status = {k: v for k, v in merged_status.items()
                                         if k in ac.WH_CONTROL_FIELDS}
                # Copy matching keys from current device status
                for key, val in merged_status.items():
                    if val is not None:
                        current_params[key] = val
                # Map status-only keys to SET snapshot keys (e.g. laundry BD158)
                for src, dst in self._status_to_set_snapshot_map.items():
                    if src in merged_status and merged_status[src] is not None:
                        current_params[dst] = merged_status[src]
                # Never replay startType, old program, fan or heater commands.
                # Only BD158 powerStatus can be write-only.
                if (self._device_subtype in laundry.SETTINGS_SUBTYPES
                        and merged_status.get("powerStatus") is None
                        and self.command_cache.get("powerStatus") in (0, 1)):
                    current_params["powerStatus"] = self.command_cache["powerStatus"]

            current_params.update(allowed_changes)
            if not self._set_identity_top_level:
                current_params[CONF_DEVICE_ID] = self._device_id
                current_params[CONF_TOKEN] = self._token
                current_params[CONF_USR_ID] = self._account.usr_id

            params = {
                key: current_params[key]
                for key in self._control_bean_keys
                if key in current_params
            }

        if self._set_identity_top_level:
            body: dict[str, Any] = {
                "id": self._set_request_id,
                CONF_USR_ID: self._account.usr_id,
                CONF_DEVICE_ID: self._device_id,
                CONF_TOKEN: self._token,
                "params": params,
            }
        else:
            body = {"id": self._set_request_id, "params": params}

        log_body = {
            key: ("***" if key == CONF_TOKEN else value)
            for key, value in body.items()
        }
        log_body["params"] = {
            key: ("***" if key in (CONF_TOKEN, "token") else value)
            for key, value in params.items()
        }
        _LOGGER.debug(
            "Device set %s (%s) -> %s body=%s",
            self._device_id,
            self._device_subtype,
            self._url_set,
            log_body,
        )

        session = self._get_clientsession()
        try:
            async with async_timeout.timeout(10):
                response = await session.post(
                    self._url_set,
                    json=body,
                    headers=self._get_headers(for_set=True),
                    ssl=psmartcloud_fingerprint(),
                )
                try:
                    response_json = await response.json()
                except Exception:  # noqa: BLE001
                    if self._allow_non_json_set_response:
                        response_json = {}
                    else:
                        raise
        except Exception as exc:
            self._record_command_result(ok=False, error=f"request failed: {exc}")
            raise

        _LOGGER.debug("Device set response %s: %s", self._device_id, response_json)

        if isinstance(response_json, dict):
            error_code = self._response_error_code(response_json)
            if error_code in AUTH_ERROR_CODES and not _retried:
                refreshed = await self._account.async_refresh_session(
                    seen_generation=seen_generation
                )
                if refreshed:
                    await self.async_send_command(
                        changes, refresh=refresh, _retried=True,
                        _split_sparse=_split_sparse, _preset=_preset,
                    )
                    return
            if error_code and error_code != "0":
                self._record_command_result(
                    ok=False,
                    error=f"cloud error code {error_code}: {response_json}",
                )
                raise RuntimeError(
                    f"Panasonic set command failed for {self._device_id}: {response_json}"
                )

        applied_internal_changes = {
            key: value
            for key, value in internal_changes.items()
            if (self._set_field_name_map.get(key, key) in self._safe_control_keys
                or self._set_field_name_map.get(key, key) in extra_sparse_keys)
        }
        if not hasattr(self, "_command_cache"):
            self._command_cache = {}
        if _split_sparse:
            for key in applied_internal_changes:
                self._command_cache.pop(key, None)
        else:
            self._command_cache.update(applied_internal_changes)
        if _split_sparse and not refresh:
            # Power step only: do not display an unconfirmed startup.
            return
        self._write_revision = getattr(self, "_write_revision", 0) + 1
        self._poll_after = asyncio.get_running_loop().time() + min(2, COMMAND_REFRESH_DELAY)
        optimistic_params = self._default_params.copy()
        optimistic_params.update(self._last_params)
        optimistic_params.update(applied_internal_changes)
        self._last_params = optimistic_params
        self.async_set_updated_data(self._last_params)
        self._record_command_result(ok=True)
        if refresh:
            await asyncio.sleep(COMMAND_REFRESH_DELAY)
            await self.async_request_refresh()

    async def _async_update_data(self) -> dict:
        # Ignore background polls while the cloud is settling. Explicit reads
        # (e.g. confirmation of power-on) must always reach the device.
        if asyncio.get_running_loop().time() < getattr(self, "_poll_after", 0):
            return self._last_params
        try:
            data = await self._fetch_status()
        except Exception as exc:
            if self._device_subtype == double_laundry.DOUBLE_WASHER:
                # Keep diagnostics visible, but clear both sensor and binary
                # sensor caches so a failed read cannot look like a finished cycle.
                self._last_status_error = (
                    str(exc) if isinstance(exc, double_laundry.DoubleStatusError)
                    else f"双筒读取失败 ({type(exc).__name__})"
                )
                self._last_params = self.data = {}
                return {}
            self._last_status_error = str(exc)[:500]
            raise
        if data is None:
            return self._last_params
        self._last_status_ok = datetime.now(timezone.utc)
        self._last_status_error = None
        return data

    def _record_command_result(self, *, ok: bool, error: str = "") -> None:
        if ok:
            self._last_command_ok = datetime.now(timezone.utc)
            self._last_command_error = None
        else:
            self._last_command_error = error[:500]

    def _response_error_code(self, response_json: dict) -> str:
        error_code = response_json.get("errorCode")
        if error_code not in (None, ""):
            return str(error_code)

        error = response_json.get("error")
        if isinstance(error, dict):
            nested_code = error.get("code")
            if nested_code not in (None, ""):
                return str(nested_code)
        return ""

    def _get_headers(
        self,
        *,
        for_set: bool = False,
        use_xtoken: bool | None = None,
    ) -> dict:
        effective_xtoken = (
            self._use_xtoken_header if use_xtoken is None else use_xtoken
        )
        headers = self._account.request_headers(use_xtoken=effective_xtoken)
        route = getattr(self, "_route", None)
        if (self._device_subtype == fridge.DEVICE_SUBTYPE_FRIDGE_11 and route
                and route[0] == self._account.generation and asyncio.get_running_loop().time() < route[1]):
            headers["Cookie"] += f"; acw_tc={route[2]}"
        if for_set and self._referer_template:
            dev_type = str(self._dev_sub_type_id or "CABINET").upper()
            headers["Referer"] = self._referer_template.format(
                dev_type=dev_type,
                device_id=quote(str(self._device_id or ""), safe=""),
                usr_id=quote(str(self._account.usr_id or ""), safe=""),
                ssid=quote(str(self._account.ssid or ""), safe=""),
                device_name=quote(str(self._device_name or ""), safe=""),
            )
        return headers
