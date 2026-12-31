"""Switch platform for Panasonic Smart China appliances."""
from __future__ import annotations

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import get_account
from .protocols.ac import DEVICE_SUBTYPE_AC_SPLIT_0900, SPLIT_BOOST_MODES, split_ac_boost_state

_DEVICE_CLASS_MAP = {
    "outlet": SwitchDeviceClass.OUTLET,
    "switch": SwitchDeviceClass.SWITCH,
}


def _device_id_suffix(device_id: str | None) -> str | None:
    if not device_id:
        return None
    parts = str(device_id).split("_")
    return parts[2] if len(parts) >= 3 else None


def _should_add_switch(coordinator, spec) -> bool:
    if not coordinator.supports_control_field(spec.key):
        return False
    exempt_suffixes = getattr(spec, "capability_exempt_suffixes", frozenset())
    suffix = _device_id_suffix(getattr(coordinator, "device_id", None))
    if spec.capability_key and not (exempt_suffixes and suffix in exempt_suffixes):
        raw_cap = coordinator.field_value(spec.capability_key)
        try:
            if raw_cap is None or int(raw_cap) == 0:
                return False
        except (TypeError, ValueError):
            return False
    if spec.require_present:
        data = coordinator.data or {}
        if spec.key not in data:
            return False
        raw = data.get(spec.key)
        try:
            if raw is None or int(raw) == 255:
                return False
        except (TypeError, ValueError):
            return False
    return True


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up Panasonic Smart China switch entities."""
    account = get_account(hass, entry)
    added: set[tuple[str, str]] = set()

    def _add_entities() -> None:
        entities = []
        for coordinator in account.coordinators.values():
            timer_key = (coordinator.device_id, "weekly_timer_enabled")
            if (timer_key not in added
                    and coordinator.device_subtype == DEVICE_SUBTYPE_AC_SPLIT_0900
                    and not getattr(coordinator, "is_restricted_split", False)):
                added.add(timer_key)
                entities.append(PanasonicTimerMasterSwitch(coordinator))
            holiday_key = (coordinator.device_id, "holiday")
            if holiday_key not in added and coordinator.supports_holiday_switch:
                added.add(holiday_key)
                entities.append(PanasonicERVHolidaySwitch(coordinator))
            for spec in getattr(coordinator, "declarative_switches", ()):
                sw_key = (coordinator.device_id, spec.unique_suffix)
                if sw_key not in added and _should_add_switch(coordinator, spec):
                    added.add(sw_key)
                    entities.append(PanasonicDeclarativeSwitch(coordinator, spec))
        if entities:
            async_add_entities(entities)

    _add_entities()
    on_unload = getattr(entry, "async_on_unload", None)
    if on_unload is not None:
        for coordinator in account.coordinators.values():
            add_listener = getattr(coordinator, "async_add_listener", None)
            if add_listener is not None:
                on_unload(add_listener(_add_entities))


class PanasonicTimerMasterSwitch(SwitchEntity):
    """Independent weekly timer master switch, read from its own endpoint."""

    _attr_icon = "mdi:calendar-clock"
    _attr_should_poll = True

    def __init__(self, coordinator) -> None:
        self.coordinator = coordinator
        self._attr_name = f"{coordinator.device_name} 周定时总开关"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_weekly_timer_enabled"
        self._attr_device_info = coordinator.ha_device_info
        self._attr_available = False
        self._attr_is_on = None

    async def async_update(self) -> None:
        try:
            self._attr_is_on = bool(await self.coordinator.async_get_timer_status())
            self._attr_available = True
        except Exception:
            self._attr_available = False
            self._attr_is_on = None

    async def _set(self, enabled: bool) -> None:
        try:
            await self.coordinator.async_set_timer_status(enabled)
        except Exception as err:
            self._attr_available = False
            self._attr_is_on = None
            self.async_write_ha_state()
            raise HomeAssistantError(str(err)) from err
        self._attr_available = True
        self._attr_is_on = enabled
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set(False)


class PanasonicERVHolidaySwitch(CoordinatorEntity, SwitchEntity):
    """ERV holiday mode switch."""

    _attr_icon = "mdi:beach"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = f"{coordinator.device_name} 假日模式"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_holiday"
        self._attr_device_info = coordinator.ha_device_info

    @property
    def available(self) -> bool:
        return (
            self.coordinator.last_update_success
            and self.coordinator.supports_control_field("holM")
        )

    @property
    def is_on(self) -> bool | None:
        raw = self.coordinator.field_value("holM")
        if raw in (None, ""):
            return None
        try:
            value = int(raw)
        except (TypeError, ValueError):
            return None
        return None if value == 255 else value == 1

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_set_field("holM", 1)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_set_field("holM", 0)


class PanasonicDeclarativeSwitch(CoordinatorEntity, SwitchEntity):
    """Declarative boolean switch for purifiers, humidifiers, AC, fridges, laundry."""

    def __init__(self, coordinator, spec) -> None:
        super().__init__(coordinator)
        self._spec = spec
        self._attr_name = f"{coordinator.device_name} {spec.name_suffix}"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_{spec.unique_suffix}"
        self._attr_device_info = coordinator.ha_device_info
        if spec.icon:
            self._attr_icon = spec.icon
        if spec.device_class in _DEVICE_CLASS_MAP:
            self._attr_device_class = _DEVICE_CLASS_MAP[spec.device_class]

    @property
    def available(self) -> bool:
        if not (
            self.coordinator.last_update_success
            and self.coordinator.supports_control_field(self._spec.key)
        ):
            return False
        if self._spec.require_remote_key:
            raw_remote = self.coordinator.field_value(self._spec.require_remote_key)
            try:
                if raw_remote is None or int(raw_remote) != 1:
                    return False
            except (TypeError, ValueError):
                return False
        if self.coordinator.device_subtype == DEVICE_SUBTYPE_AC_SPLIT_0900 and self._spec.key == "elecHeat":
            status = self.coordinator.data or {}
            return (str(status.get("runStatus")) == "48" and str(status.get("runMode")) == "67"
                    and str(status.get("elecHeatEx")) == "1")
        if self._is_boost:
            return self.is_on is not None
        return True

    @property
    def _is_boost(self) -> bool:
        return (self.coordinator.device_subtype == DEVICE_SUBTYPE_AC_SPLIT_0900
                and self._spec.unique_suffix in SPLIT_BOOST_MODES)

    @property
    def is_on(self) -> bool | None:
        if self._is_boost:
            # Missing status must not fall back to a previous command's mode.
            return split_ac_boost_state(self.coordinator.data or {}, self._spec.unique_suffix)
        raw = self.coordinator.field_value(self._spec.key)
        if raw in (None, ""):
            return None
        try:
            value = int(raw)
        except (TypeError, ValueError):
            return None
        if value == 255:
            return None
        if value == self._spec.on_value:
            return True
        if value == self._spec.off_value:
            return False
        return None

    async def async_turn_on(self, **kwargs) -> None:
        if self._is_boost:
            await self.coordinator.async_set_split_boost(self._spec.unique_suffix, True)
        elif self.coordinator.device_subtype == DEVICE_SUBTYPE_AC_SPLIT_0900 and self._spec.key == "sleep":
            await self.coordinator.async_set_split_sleep(True)
        else:
            await self.coordinator.async_set_field(self._spec.key, self._spec.on_value)

    async def async_turn_off(self, **kwargs) -> None:
        if self._is_boost:
            await self.coordinator.async_set_split_boost(self._spec.unique_suffix, False)
        elif self.coordinator.device_subtype == DEVICE_SUBTYPE_AC_SPLIT_0900 and self._spec.key == "sleep":
            await self.coordinator.async_set_split_sleep(False)
        else:
            await self.coordinator.async_set_field(self._spec.key, self._spec.off_value)
