"""Select platform for Panasonic Smart China appliances."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import get_account
from .const import ERV_CATEGORIES
from .protocols import laundry


def _should_add_select(coordinator, config: dict) -> bool:
    cap_key = config.get("capability_key")
    if cap_key:
        raw_cap = coordinator.field_value(cap_key)
        try:
            if raw_cap is None or int(raw_cap) == 0:
                return False
        except (TypeError, ValueError):
            return False
    if config.get("require_present"):
        data = coordinator.data or {}
        if config["field"] not in data:
            return False
    return True


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up Panasonic Smart China select entities."""
    account = get_account(hass, entry)
    added: set[tuple[str, str]] = set()

    def _add_entities() -> None:
        entities = []
        for coordinator in account.coordinators.values():
            run_mode_key = (coordinator.device_id, "run_mode")
            cat = getattr(coordinator, "device_category", None)
            if run_mode_key not in added and (
                coordinator.supports_run_mode_select
                or cat in ERV_CATEGORIES
            ):
                added.add(run_mode_key)
                entities.append(PanasonicERVRunModeSelect(coordinator))
            for config in coordinator.extra_selects:
                extra_key = (coordinator.device_id, config["suffix"])
                if extra_key not in added and _should_add_select(coordinator, config):
                    added.add(extra_key)
                    entities.append(PanasonicERVFieldSelect(coordinator, config))
        if entities:
            async_add_entities(entities)

    _add_entities()
    for coordinator in account.coordinators.values():
        entry.async_on_unload(coordinator.async_add_listener(_add_entities))


class PanasonicERVRunModeSelect(CoordinatorEntity, SelectEntity):
    """Run mode selector for ERV, YUBA, and multi-mode purifiers."""

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = f"{coordinator.device_name} 运行模式"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_run_mode"
        self._attr_device_info = coordinator.ha_device_info

    @property
    def available(self) -> bool:
        return (
            self.coordinator.last_update_success
            and self.coordinator.supports_run_mode_select
        )

    @property
    def current_option(self) -> str | None:
        return self.coordinator.current_run_mode

    @property
    def options(self) -> list[str]:
        return self.coordinator.run_mode_options

    async def async_select_option(self, option: str) -> None:
        """Select a new run mode."""
        await self.coordinator.async_set_run_mode(option)


class PanasonicERVFieldSelect(CoordinatorEntity, SelectEntity):
    """Protocol-configured selector for appliance settings."""

    def __init__(self, coordinator, config: dict) -> None:
        super().__init__(coordinator)
        self._field = config["field"]
        self._options_by_value = config["options"]
        self._values_by_option = {
            option: value for value, option in self._options_by_value.items()
        }
        self._available_when = config.get("available_when")
        self._options_by_field_value = config.get("options_by_field_value")
        self._require_remote_key = config.get("require_remote_key")
        self._write_extra = config.get("write_extra")
        self._attr_name = f"{coordinator.device_name} {config['name_suffix']}"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_{config['suffix']}"
        self._attr_options = list(dict.fromkeys(self._options_by_value.values()))
        self._attr_icon = config.get("icon")
        self._attr_device_info = coordinator.ha_device_info

    def _allowed_values(self) -> tuple[int, ...] | None:
        if not self._options_by_field_value:
            return None
        raw = self.coordinator.field_value(self._options_by_field_value["field"])
        try:
            current_key = int(raw)
        except (TypeError, ValueError):
            return ()
        return tuple(
            self._options_by_field_value["allowed_values"].get(current_key, ())
        )

    @property
    def options(self) -> list[str]:
        allowed = self._allowed_values()
        if allowed is None or not allowed:
            return self._attr_options
        return [
            self._options_by_value[value]
            for value in allowed
            if value in self._options_by_value
        ]

    @property
    def available(self) -> bool:
        if not (
            self.coordinator.last_update_success
            and self.coordinator.supports_control_field(self._field)
        ):
            return False
        if self._require_remote_key and self._field in laundry.SETTING_KEYS:
            return laundry.can_adjust(self.coordinator.data or {}, self._field)
        if self._require_remote_key:
            raw_remote = self.coordinator.field_value(self._require_remote_key)
            try:
                if raw_remote is None or int(raw_remote) != 1:
                    return False
            except (TypeError, ValueError):
                return False
        if self._available_when:
            raw = self.coordinator.field_value(self._available_when["field"])
            try:
                if int(raw) != self._available_when["value"]:
                    return False
            except (TypeError, ValueError):
                return False
        allowed = self._allowed_values()
        if allowed is not None:
            return bool(allowed)
        return True

    @property
    def current_option(self) -> str | None:
        raw = self.coordinator.field_value(self._field)
        if raw in (None, ""):
            return None
        try:
            return self._options_by_value.get(int(raw))
        except (TypeError, ValueError):
            return None

    async def async_select_option(self, option: str) -> None:
        """Select a new value for the protocol field."""
        allowed = self._allowed_values()
        if option not in self._values_by_option or (
            allowed is not None and self._values_by_option[option] not in allowed
        ):
            raise HomeAssistantError(f"Unsupported option: {option}")
        value = self._values_by_option[option]
        if self._write_extra:
            await self.coordinator.async_set_fields(
                {**self._write_extra, self._field: value}
            )
            return
        await self.coordinator.async_set_field(self._field, value)
