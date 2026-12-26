"""Number platform for Panasonic Smart China appliances (e.g. fridge zone temps)."""
from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfTemperature
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import get_account
from .protocols import laundry

_DEVICE_CLASS_MAP = {
    "temperature": NumberDeviceClass.TEMPERATURE,
}

_UNIT_MAP = {
    "°C": UnitOfTemperature.CELSIUS,
}


def _should_add_number(coordinator, spec) -> bool:
    if not coordinator.supports_control_field(spec.key):
        return False
    if not spec.require_present:
        return True
    data = coordinator.data or {}
    return spec.key in data and data.get(spec.key) not in (None, "", 127, 255)


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up Panasonic Smart China number entities."""
    account = get_account(hass, entry)
    added: set[tuple[str, str]] = set()

    def _add_entities() -> None:
        entities = []
        for coordinator in account.coordinators.values():
            for spec in getattr(coordinator, "declarative_numbers", ()):
                identity = (coordinator.device_id, spec.unique_suffix)
                if identity not in added and _should_add_number(coordinator, spec):
                    added.add(identity)
                    entities.append(PanasonicDeclarativeNumber(coordinator, spec))
        if entities:
            async_add_entities(entities)

    _add_entities()
    on_unload = getattr(entry, "async_on_unload", None)
    if on_unload is not None:
        for coordinator in account.coordinators.values():
            add_listener = getattr(coordinator, "async_add_listener", None)
            if add_listener is not None:
                on_unload(add_listener(_add_entities))


class PanasonicDeclarativeNumber(CoordinatorEntity, NumberEntity):
    """Declarative numeric control (e.g. refrigerator compartment target temp)."""

    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, spec) -> None:
        super().__init__(coordinator)
        self._spec = spec
        self._attr_name = f"{coordinator.device_name} {spec.name_suffix}"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_{spec.unique_suffix}"
        self._attr_device_info = coordinator.ha_device_info
        self._attr_native_max_value = spec.max_value
        self._attr_native_step = spec.step
        if spec.icon:
            self._attr_icon = spec.icon
        if spec.device_class in _DEVICE_CLASS_MAP:
            self._attr_device_class = _DEVICE_CLASS_MAP[spec.device_class]
        if spec.unit in _UNIT_MAP:
            self._attr_native_unit_of_measurement = _UNIT_MAP[spec.unit]
        elif spec.unit is not None:
            self._attr_native_unit_of_measurement = spec.unit

    @property
    def native_min_value(self) -> float:
        base_min = float(self._spec.min_value)
        if self._spec.floor_key:
            raw_floor = self.coordinator.field_value(self._spec.floor_key)
            try:
                if raw_floor is not None:
                    return max(base_min, float(raw_floor) * self._spec.scale)
            except (TypeError, ValueError):
                pass
        return base_min

    @property
    def available(self) -> bool:
        if not (
            self.coordinator.last_update_success
            and self.coordinator.supports_control_field(self._spec.key)
        ):
            return False
        if self._spec.key in laundry.SETTING_KEYS:
            return laundry.can_adjust(self.coordinator.data or {}, self._spec.key)
        if self._spec.extra_mode_key:
            raw_mode = self.coordinator.field_value(self._spec.extra_mode_key)
            try:
                if raw_mode is not None and int(raw_mode) != self._spec.extra_mode_writable_value:
                    return False
            except (TypeError, ValueError):
                pass
        return True

    @property
    def native_value(self) -> float | None:
        raw = self.coordinator.field_value(self._spec.key)
        if raw in (None, ""):
            return None
        try:
            numeric = float(raw)
        except (TypeError, ValueError):
            return None
        if int(numeric) in (127, 255):
            return None
        return round(numeric * self._spec.scale, 2)

    async def async_set_native_value(self, value: float) -> None:
        if not self.available or not self.native_min_value <= value <= self._spec.max_value:
            raise ValueError("Number unavailable or outside limits")
        if (value - self._spec.min_value) % self._spec.step:
            raise ValueError("Invalid step")
        wire_value = int(round(value / self._spec.scale))
        await self.coordinator.async_set_field(self._spec.key, wire_value)
