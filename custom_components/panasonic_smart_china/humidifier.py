"""Humidifier platform for Panasonic Smart China category 0840 humidifiers."""
from __future__ import annotations

from homeassistant.components.humidifier import (
    HumidifierEntity,
    HumidifierEntityFeature,
)
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import get_account


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up Panasonic Smart China humidifier entities (category 0840)."""
    account = get_account(hass, entry)
    entities = [
        PanasonicHumidifierEntity(coordinator)
        for coordinator in account.coordinators.values()
        if coordinator.humidifier_spec is not None
    ]
    if entities:
        async_add_entities(entities)


class PanasonicHumidifierEntity(CoordinatorEntity, HumidifierEntity):
    """Panasonic Smart China humidifier entity (e.g. FE-Z16C)."""

    _attr_supported_features = HumidifierEntityFeature.MODES

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        spec = coordinator.humidifier_spec
        self._spec = spec
        self._attr_name = coordinator.device_name
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_humidifier"
        self._attr_device_info = coordinator.ha_device_info
        self._attr_available_modes = list(spec.mode_to_wire.keys())
        self._attr_min_humidity = spec.min_humidity
        self._attr_max_humidity = spec.max_humidity

    def _int_field(self, key: str) -> int | None:
        raw = self.coordinator.field_value(key)
        if raw in (None, ""):
            return None
        try:
            return int(raw)
        except (TypeError, ValueError):
            return None

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    @property
    def is_on(self) -> bool:
        return self._int_field(self._spec.power_field) == self._spec.power_on_value

    @property
    def mode(self) -> str | None:
        raw = self._int_field(self._spec.mode_field)
        return self._spec.wire_to_mode.get(raw)

    @property
    def current_humidity(self) -> int | None:
        raw = self._int_field(self._spec.current_humidity_key)
        if raw is None or raw in self._spec.invalid_humidity_values:
            return None
        return raw

    @property
    def target_humidity(self) -> int | None:
        raw = self._int_field(self._spec.target_humidity_field)
        if raw is None or raw in self._spec.invalid_humidity_values:
            return None
        value = raw * self._spec.humidity_scale + self._spec.humidity_offset
        if value < self._spec.min_humidity or value > self._spec.max_humidity:
            return None
        return value

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_set_field(
            self._spec.power_field, self._spec.power_on_value
        )

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_set_field(
            self._spec.power_field, self._spec.power_off_value
        )

    async def async_set_mode(self, mode: str) -> None:
        wire_mode = self._spec.mode_to_wire.get(mode)
        if wire_mode is None:
            return
        await self.coordinator.async_set_field(self._spec.mode_field, wire_mode)

    async def async_set_humidity(self, humidity: int) -> None:
        clamped = max(
            self._spec.min_humidity,
            min(self._spec.max_humidity, int(round(humidity / self._spec.step)) * self._spec.step),
        )
        wire_value = (clamped - self._spec.humidity_offset) // self._spec.humidity_scale
        await self.coordinator.async_set_field(
            self._spec.target_humidity_field, wire_value
        )
