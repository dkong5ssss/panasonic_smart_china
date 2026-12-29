"""Binary sensor platform for Panasonic Smart China appliances."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import get_account

_DEVICE_CLASS_MAP = {
    "door": BinarySensorDeviceClass.DOOR,
    "problem": BinarySensorDeviceClass.PROBLEM,
    "lock": BinarySensorDeviceClass.LOCK,
    "running": BinarySensorDeviceClass.RUNNING,
    "connectivity": BinarySensorDeviceClass.CONNECTIVITY,
    "moisture": BinarySensorDeviceClass.MOISTURE,
}


def _should_add_binary_sensor(coordinator, spec) -> bool:
    if not spec.require_present:
        return True
    data = coordinator.data or {}
    return spec.key in data and data.get(spec.key) not in (None, "", 255)


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up Panasonic Smart China binary_sensor entities."""
    account = get_account(hass, entry)
    added: set[tuple[str, str]] = set()

    def _add_entities() -> None:
        entities = []
        for coordinator in account.coordinators.values():
            for spec in getattr(coordinator, "declarative_binary_sensors", ()):
                identity = (coordinator.device_id, spec.unique_suffix)
                if identity not in added and _should_add_binary_sensor(
                    coordinator, spec
                ):
                    added.add(identity)
                    entities.append(PanasonicDeclarativeBinarySensor(coordinator, spec))
        if entities:
            async_add_entities(entities)

    _add_entities()
    on_unload = getattr(entry, "async_on_unload", None)
    if on_unload is not None:
        for coordinator in account.coordinators.values():
            add_listener = getattr(coordinator, "async_add_listener", None)
            if add_listener is not None:
                on_unload(add_listener(_add_entities))


class PanasonicDeclarativeBinarySensor(CoordinatorEntity, BinarySensorEntity):
    """Declarative binary sensor (doors, alarms, running state, consumables)."""

    def __init__(self, coordinator, spec) -> None:
        super().__init__(coordinator)
        self._spec = spec
        self._attr_name = f"{coordinator.device_name} {spec.name_suffix}"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_{spec.unique_suffix}"
        self._attr_device_info = coordinator.ha_device_info
        if spec.device_class in _DEVICE_CLASS_MAP:
            self._attr_device_class = _DEVICE_CLASS_MAP[spec.device_class]
        if spec.icon:
            self._attr_icon = spec.icon
        if getattr(spec, "translation_key", None):
            self._attr_translation_key = spec.translation_key

    @property
    def is_on(self) -> bool | None:
        raw = self.coordinator.field_value(self._spec.key)
        if raw in (None, ""):
            return None
        try:
            value = int(raw)
        except (TypeError, ValueError):
            if self._spec.nonzero:
                return bool(str(raw).strip() not in ("", "0", "00"))
            return None
        if value == 255:
            return None
        if self._spec.nonzero:
            return value != 0
        return value in self._spec.on_values
