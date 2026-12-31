"""Climate platform for Panasonic Smart China category 0900 AC devices.

Supports both:
- Ducted / central AC controllers (``ACDevGetStatusInfoAW`` / ``ACDevSetStatusInfoAW``)
- 2024 AirconCommon split room AC units (``ACDevGetStatusInfoAW`` /
  ``ACDevSetStatusNewProtocol`` with inverted ASCII runStatus and mode/fan codes)

Non-climate devices (ERV, YUBA, purifiers, fridges, laundry, etc.) are
silently skipped without deprecation warnings.
"""
from __future__ import annotations

import math

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import get_account, preset
from .protocols import ac

CONF_EXTERNAL_TEMPERATURE_SENSOR = "external_temperature_sensor"

_STR_TO_HVAC = {
    "off": HVACMode.OFF,
    "auto": HVACMode.AUTO,
    "cool": HVACMode.COOL,
    "heat": HVACMode.HEAT,
    "dry": HVACMode.DRY,
    "fan_only": HVACMode.FAN_ONLY,
}


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up Panasonic Smart China climate entities for category 0900 AC units."""
    account = get_account(hass, entry)
    entities = [
        PanasonicClimateEntity(coordinator, getattr(entry, "options", {}).get(CONF_EXTERNAL_TEMPERATURE_SENSOR))
        for coordinator in account.coordinators.values()
        if coordinator.climate_spec is not None
    ]
    if entities:
        preset.register_legacy()
        async_add_entities(entities)


class PanasonicClimateEntity(CoordinatorEntity, ClimateEntity):
    """Panasonic Smart China AC climate entity (ducted & split AC)."""

    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _enable_turn_on_off_backwards_compatibility = False

    def __init__(self, coordinator, external_temperature_sensor=None) -> None:
        super().__init__(coordinator)
        self._external_temperature_sensor = external_temperature_sensor
        spec = coordinator.climate_spec
        self._spec = spec
        self._attr_name = coordinator.device_name
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_climate"
        self._attr_device_info = coordinator.ha_device_info
        self._attr_min_temp = spec.min_temp
        self._attr_max_temp = spec.max_temp
        self._attr_hvac_modes = [HVACMode.OFF] + [
            _STR_TO_HVAC[mode]
            for mode in spec.hvac_to_wire
            if mode in _STR_TO_HVAC
        ]
        self._attr_fan_modes = list(spec.fan_to_wire.keys())
        features = (
            ClimateEntityFeature.TARGET_TEMPERATURE
            | ClimateEntityFeature.TURN_ON
            | ClimateEntityFeature.TURN_OFF
        )
        if self._attr_fan_modes:
            features |= ClimateEntityFeature.FAN_MODE
        self._attr_swing_modes = None
        vertical = ac.AC_SPLIT_EXTRA_SELECTS[0]
        if (coordinator.device_subtype == ac.DEVICE_SUBTYPE_AC_SPLIT_0900
                and self._int_field(vertical["field"]) in vertical["options"]):
            self._attr_swing_modes = list(vertical["options"].values())
            features |= ClimateEntityFeature.SWING_MODE
        self._attr_supported_features = features

    @property
    def swing_mode(self) -> str | None:
        if not self._attr_swing_modes:
            return None
        vertical = ac.AC_SPLIT_EXTRA_SELECTS[0]
        return vertical["options"].get(self._int_field(vertical["field"]))

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        await self.async_apply_preset(vertical=swing_mode)

    @property
    def extra_state_attributes(self) -> dict:
        if self.coordinator.device_subtype != ac.DEVICE_SUBTYPE_AC_SPLIT_0900:
            return {}
        status = self.coordinator.data or {}
        supported = ["hvac_mode", "fan_mode", "temperature"]
        if str(status.get("elecHeatEx")) == "1":
            supported.append("elec_heat")
        if str(status.get("portraitWindSet")) in {str(k) for k in ac.AC_SPLIT_EXTRA_SELECTS[0]["options"]}:
            supported.append("vertical")
        if (str(status.get("leftType")) == "1" and str(status.get("orientationWindSet"))
                in {str(k) for k in ac.AC_SPLIT_EXTRA_SELECTS[1]["options"]}):
            supported.append("horizontal")
        return {"panasonic_preset_fields": supported, "panasonic_step_c": self.target_temperature_step}

    async def async_apply_preset(self, **kwargs) -> None:
        """Submit a single climate action rather than independent service calls."""
        try:
            await self.coordinator.async_apply_preset(kwargs)
        except ValueError as exc:
            raise HomeAssistantError(str(exc)) from exc

    def _int_field(self, key: str) -> int | None:
        raw = self.coordinator.field_value(key)
        if raw in (None, ""):
            return None
        try:
            return int(raw)
        except (TypeError, ValueError):
            return None

    def _is_power_on(self) -> bool:
        return self._int_field(self._spec.power_field) == self._spec.power_on_value

    def _with_extra(self, changes: dict) -> dict:
        if self._spec.command_extra:
            return {**self._spec.command_extra, **changes}
        return changes

    def _effective_temp_scale(self) -> float:
        spec = self._spec
        if spec.temp_scale_field and spec.temp_scale_by_value:
            mode = self._int_field(spec.temp_scale_field)
            if mode is not None and mode in spec.temp_scale_by_value:
                return spec.temp_scale_by_value[mode]
        return spec.temp_scale

    @property
    def target_temperature_step(self) -> float:
        spec = self._spec
        if spec.temp_scale_field and spec.temp_step_by_value:
            mode = self._int_field(spec.temp_scale_field)
            if mode is not None and mode in spec.temp_step_by_value:
                return spec.temp_step_by_value[mode]
        return spec.temp_step

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._external_temperature_sensor:
            self.async_on_remove(async_track_state_change_event(
                self.hass, [self._external_temperature_sensor], self._external_changed
            ))

    @callback
    def _external_changed(self, event) -> None:
        self.async_write_ha_state()

    def _external_temperature(self) -> float | None:
        if not self._external_temperature_sensor or not self.hass:
            return None
        state = self.hass.states.get(self._external_temperature_sensor)
        if state is None:
            return None
        try:
            value = float(state.state)
        except (TypeError, ValueError):
            return None
        unit = state.attributes.get("unit_of_measurement")
        if unit == UnitOfTemperature.FAHRENHEIT:
            value = (value - 32) * 5 / 9
        elif unit != UnitOfTemperature.CELSIUS:
            return None
        return round(value, 1) if math.isfinite(value) else None

    @property
    def current_temperature(self) -> float | None:
        for key in self._spec.current_temp_keys:
            val = self._int_field(key)
            if val is None or val in (127, 128, 255, 65535):
                continue
            if key == "inhaleTemperature" and ac.is_stuck_return_air(
                self.coordinator.dev_sub_type_id, val
            ):
                continue
            if key == "inhaleTemperature" and ac.whole_degree_intake(self.coordinator.dev_sub_type_id):
                return float(val)
            return round(val / self._spec.temp_scale, 1)
        return self._external_temperature()

    @property
    def target_temperature(self) -> float | None:
        val = self._int_field(self._spec.temp_field)
        if val is None or val in (255, 65535):
            return None
        temp = round(val / self._effective_temp_scale(), 1)
        # Official 0900/AirconET js/index.js hides non-numeric dry-mode presets
        # (e.g. setTemperature=192 -> 96.0°C, outside 32..60 / 16..30°C) and
        # js/airconSetting.js only displays setTemperature * 0.5 <= 30.
        if not (self._spec.min_temp <= temp <= self._spec.max_temp):
            return None
        return temp

    @property
    def hvac_mode(self) -> HVACMode:
        if not self._is_power_on():
            return HVACMode.OFF
        wire_mode = self._int_field(self._spec.mode_field)
        mode_str = self._spec.wire_to_hvac.get(wire_mode)
        if mode_str and mode_str in _STR_TO_HVAC:
            return _STR_TO_HVAC[mode_str]
        return _STR_TO_HVAC.get(self._spec.default_hvac_mode, HVACMode.COOL)

    @property
    def fan_mode(self) -> str | None:
        if (
            self._spec.mute_field
            and self._spec.mute_fan_mode
            and self._int_field(self._spec.mute_field) == self._spec.mute_on_value
        ):
            return self._spec.mute_fan_mode
        wire_fan = self._int_field(self._spec.fan_field)
        return self._spec.wire_to_fan.get(wire_fan)

    async def async_turn_on(self) -> None:
        default_wire = self._spec.hvac_to_wire.get(self._spec.default_hvac_mode)
        changes = {self._spec.power_field: self._spec.power_on_value}
        if default_wire is not None and self._int_field(self._spec.mode_field) is None:
            changes[self._spec.mode_field] = default_wire
        await self.coordinator.async_set_fields(self._with_extra(changes))

    async def async_turn_off(self) -> None:
        await self.coordinator.async_set_fields(
            self._with_extra({self._spec.power_field: self._spec.power_off_value})
        )

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            await self.async_turn_off()
            return
        wire_mode = self._spec.hvac_to_wire.get(hvac_mode.value)
        if wire_mode is None:
            return
        await self.coordinator.async_set_fields(
            self._with_extra(
                {
                    self._spec.power_field: self._spec.power_on_value,
                    self._spec.mode_field: wire_mode,
                }
            )
        )

    async def async_set_temperature(self, **kwargs) -> None:
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            return
        # Guard against polluting stored target temperature while powered off.
        if not self._is_power_on():
            return
        wire_temp = int(round(float(temperature) * self._effective_temp_scale()))
        await self.coordinator.async_set_fields(
            self._with_extra({self._spec.temp_field: wire_temp})
        )

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        overrides = (self._spec.fan_payload_overrides or {}).get(fan_mode)
        if overrides:
            await self.coordinator.async_set_fields(self._with_extra(dict(overrides)))
            return
        wire_fan = self._spec.fan_to_wire.get(fan_mode)
        if wire_fan is None:
            return
        changes = {self._spec.fan_field: wire_fan}
        if self._spec.mute_field:
            changes[self._spec.mute_field] = 0
        await self.coordinator.async_set_fields(self._with_extra(changes))
