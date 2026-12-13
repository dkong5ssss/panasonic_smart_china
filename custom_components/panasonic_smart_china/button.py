"""Button platform for Panasonic Smart China appliances (laundry start/pause, knob)."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import get_account


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up Panasonic Smart China button entities."""
    account = get_account(hass, entry)
    entities = []
    for coordinator in account.coordinators.values():
        for spec in getattr(coordinator, "declarative_buttons", ()):
            entities.append(PanasonicDeclarativeButton(coordinator, spec))
    if entities:
        async_add_entities(entities)


class PanasonicDeclarativeButton(CoordinatorEntity, ButtonEntity):
    """One-shot action button (e.g. washer/dryer start/pause, knob find beep)."""

    def __init__(self, coordinator, spec) -> None:
        super().__init__(coordinator)
        self._spec = spec
        self._attr_name = f"{coordinator.device_name} {spec.name_suffix}"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_{spec.unique_suffix}"
        self._attr_device_info = coordinator.ha_device_info
        if spec.icon:
            self._attr_icon = spec.icon

    @property
    def available(self) -> bool:
        if not self.coordinator.last_update_success:
            return False
        if self._spec.require_remote_key:
            raw_remote = self.coordinator.field_value(self._spec.require_remote_key)
            try:
                if raw_remote is None or int(raw_remote) != 1:
                    return False
            except (TypeError, ValueError):
                return False
        return True

    async def async_press(self) -> None:
        await self.coordinator.async_set_fields(dict(self._spec.overrides))
