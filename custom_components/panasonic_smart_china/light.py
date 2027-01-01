"""Light entities for LD6C breathing indicator and YUBA (0820) bathroom light."""
from __future__ import annotations

from typing import ClassVar

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import get_account
from .const import (
    DEVICE_SUBTYPE_LD6C, DEVICE_SUBTYPE_YUBA, DEVICE_SUBTYPE_YUBA_54BDT1C,
    DEVICE_SUBTYPE_YUBA_JDBQVL2, DEVICE_SUBTYPE_YUBA_TB30KL1,
)

_LIGHT_ON_TWO = (DEVICE_SUBTYPE_YUBA_TB30KL1, DEVICE_SUBTYPE_YUBA_54BDT1C)

BREATH_LIGHT_FIELD = "breathLight"
YUBA_LIGHT_FIELD = "lightSet"


def _binary_light_value(coordinator, field: str) -> int | None:
    raw = coordinator.field_value(field)
    # Accept both JSON integers and their string representation. Other
    # protocol values (notably 255 = unsupported/keep) are not "on".
    if raw in (0, "0"):
        return 0
    if raw in (1, "1"):
        return 1
    return None


def _light_value(coordinator) -> int | None:
    return _binary_light_value(coordinator, BREATH_LIGHT_FIELD)


def _yuba_light_value(coordinator) -> int | None:
    if coordinator.device_subtype == DEVICE_SUBTYPE_YUBA_54BDT1C:
        # #60: yellow, white and night light all count as on.
        return {"0": 0, "1": 1, "2": 1, "3": 1}.get(str(coordinator.field_value(YUBA_LIGHT_FIELD)))
    if coordinator.device_subtype == DEVICE_SUBTYPE_YUBA_TB30KL1:
        return {"0": 0, "2": 1}.get(str(coordinator.field_value(YUBA_LIGHT_FIELD)))
    if coordinator.device_subtype == DEVICE_SUBTYPE_YUBA_JDBQVL2:
        raw = coordinator.field_value(YUBA_LIGHT_FIELD)
        # On FV-JDBQVL2 (and sibling 0820 models such as FV-TB30KL1), physical
        # panel switches can report non-1 values (e.g. 2) while lighting is on
        # (dual-color/night-light modes). Treat 0 as off, 1..254 as on, and
        # keep 255 as the unsupported/keep sentinel.
        if (
            raw is None
            or raw == ""
            or isinstance(raw, bool)
            or not isinstance(raw, (int, str))
        ):
            return None
        try:
            value = int(raw)
        except ValueError:
            return None
        if value == 0:
            return 0
        if 1 <= value < 255:
            return 1
        return None
    return _binary_light_value(coordinator, YUBA_LIGHT_FIELD)


def _supports_breath_light(coordinator) -> bool:
    return (
        coordinator.device_subtype == DEVICE_SUBTYPE_LD6C
        and coordinator.supports_control_field(BREATH_LIGHT_FIELD)
        and _light_value(coordinator) is not None
    )


def _supports_yuba_light(coordinator) -> bool:
    return (
        coordinator.device_subtype in (DEVICE_SUBTYPE_YUBA, DEVICE_SUBTYPE_YUBA_JDBQVL2, *_LIGHT_ON_TWO)
        and coordinator.supports_control_field(YUBA_LIGHT_FIELD)
        and _yuba_light_value(coordinator) is not None
    )


async def async_setup_entry(hass, entry, async_add_entities):
    """Add lights only after a device reports a supported light state."""
    account = get_account(hass, entry)
    added: set[tuple[str, str]] = set()

    def _add_entities() -> None:
        entities = []
        for coordinator in account.coordinators.values():
            breath_key = (coordinator.device_id, BREATH_LIGHT_FIELD)
            if breath_key not in added and _supports_breath_light(coordinator):
                added.add(breath_key)
                entities.append(PanasonicERVBreathLight(coordinator))

            yuba_key = (coordinator.device_id, YUBA_LIGHT_FIELD)
            if yuba_key not in added and _supports_yuba_light(coordinator):
                added.add(yuba_key)
                entities.append(PanasonicYubaLight(coordinator))
        if entities:
            async_add_entities(entities)

    _add_entities()
    for coordinator in account.coordinators.values():
        entry.async_on_unload(coordinator.async_add_listener(_add_entities))


class PanasonicERVBreathLight(CoordinatorEntity, LightEntity):
    """Control the LD6C indicator independently of ERV fan power."""

    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes: ClassVar[set[ColorMode]] = {ColorMode.ONOFF}

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = f"{coordinator.device_name} 呼吸灯"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_breath_light"
        self._attr_device_info = coordinator.ha_device_info

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and _supports_breath_light(
            self.coordinator
        )

    @property
    def is_on(self) -> bool | None:
        value = _light_value(self.coordinator)
        return None if value is None else value == 1

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_set_field(BREATH_LIGHT_FIELD, 1)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_set_field(BREATH_LIGHT_FIELD, 0)


class PanasonicYubaLight(CoordinatorEntity, LightEntity):
    """Control YUBA (0820) lighting independently of heating/ventilation mode."""

    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes: ClassVar[set[ColorMode]] = {ColorMode.ONOFF}

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = f"{coordinator.device_name} 照明"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_light"
        self._attr_device_info = coordinator.ha_device_info

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and _supports_yuba_light(
            self.coordinator
        )

    @property
    def is_on(self) -> bool | None:
        value = _yuba_light_value(self.coordinator)
        return None if value is None else value == 1

    async def async_turn_on(self, **kwargs) -> None:
        value = 2 if self.coordinator.device_subtype in _LIGHT_ON_TWO else 1
        await self.coordinator.async_set_field(YUBA_LIGHT_FIELD, value)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_set_field(YUBA_LIGHT_FIELD, 0)
