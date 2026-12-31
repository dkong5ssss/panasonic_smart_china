"""Sensor platform for Panasonic Smart China appliances."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.helpers.entity import EntityCategory

try:
    from homeassistant.const import UnitOfDensity, UnitOfRatio

    _PM25_UNIT = UnitOfDensity.MICROGRAMS_PER_CUBIC_METER
    _CO2_UNIT = UnitOfRatio.PARTS_PER_MILLION
except ImportError:  # Home Assistant < 2024.11
    from homeassistant.const import (  # type: ignore[attr-defined]
        CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        CONCENTRATION_PARTS_PER_MILLION,
    )

    _PM25_UNIT = CONCENTRATION_MICROGRAMS_PER_CUBIC_METER
    _CO2_UNIT = CONCENTRATION_PARTS_PER_MILLION
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import get_account
from .const import (
    DEVICE_SUBTYPE_LD6C,
    DEVICE_SUBTYPE_YUBA,
    SENSOR_INVALID_VALUES,
    SENSOR_KEYS_BY_SUBTYPE,
    YUBA_ALARM_STATUS_MAP,
    YUBA_LEFT_TIME_CONTINUOUS,
    YUBA_TIME_CONTINUOUS,
    YUBA_TIME_CONTINUOUS_TEXT,
)
from .protocols import ac
from .protocols.base import ERV_CATEGORIES, extract_device_category

SENSOR_ALIASES = {
    "raCO2C": "raCo2C",
    "raTVC": "raTvC",
}

_DEVICE_CLASS_MAP = {
    "temperature": SensorDeviceClass.TEMPERATURE,
    "humidity": SensorDeviceClass.HUMIDITY,
    "pm25": SensorDeviceClass.PM25,
    "co2": SensorDeviceClass.CO2,
    "battery": SensorDeviceClass.BATTERY,
    "duration": SensorDeviceClass.DURATION,
}

_UNIT_MAP = {
    "°C": UnitOfTemperature.CELSIUS,
    "%": PERCENTAGE,
    "µg/m³": _PM25_UNIT,
    "ppm": _CO2_UNIT,
    "min": UnitOfTime.MINUTES,
    "h": UnitOfTime.HOURS,
}

_STATE_CLASS_MAP = {
    "measurement": SensorStateClass.MEASUREMENT,
    "total": SensorStateClass.TOTAL,
    "total_increasing": SensorStateClass.TOTAL_INCREASING,
}


@dataclass(frozen=True)
class ERVSensorSpec:
    key: str
    name_suffix: str
    unique_suffix: str
    device_class: SensorDeviceClass | None
    unit: str | None
    icon: str | None = None


SENSOR_SPECS: tuple[ERVSensorSpec, ...] = (
    ERVSensorSpec("oaPMC", "室外 PM2.5", "oa_pm25", SensorDeviceClass.PM25, _PM25_UNIT),
    ERVSensorSpec("saPMC", "送风 PM2.5", "sa_pm25", SensorDeviceClass.PM25, _PM25_UNIT),
    ERVSensorSpec("raPMC", "回风 PM2.5", "ra_pm25", SensorDeviceClass.PM25, _PM25_UNIT),
    ERVSensorSpec("oaHumC", "室外湿度", "oa_humidity", SensorDeviceClass.HUMIDITY, PERCENTAGE),
    ERVSensorSpec("saHumC", "送风湿度", "sa_humidity", SensorDeviceClass.HUMIDITY, PERCENTAGE),
    ERVSensorSpec("raHumC", "回风湿度", "ra_humidity", SensorDeviceClass.HUMIDITY, PERCENTAGE),
    ERVSensorSpec("oaTeC", "室外温度", "oa_temperature", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
    ERVSensorSpec("saTeC", "送风温度", "sa_temperature", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
    ERVSensorSpec("raTeC", "回风温度", "ra_temperature", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
    ERVSensorSpec("raCO2C", "回风 CO2", "ra_co2", SensorDeviceClass.CO2, _CO2_UNIT),
    ERVSensorSpec("raTVC", "回风 TVOC 等级", "ra_tvoc", None, None, icon="mdi:air-filter"),
    ERVSensorSpec("oaFilExTL", "外滤网剩余寿命", "oa_filter_life", None, UnitOfTime.HOURS, icon="mdi:air-filter"),
    ERVSensorSpec("saFilExTL", "送风滤网剩余寿命", "sa_filter_life", None, UnitOfTime.HOURS, icon="mdi:air-filter"),
    ERVSensorSpec("raFilExTL", "回风滤网剩余寿命", "ra_filter_life", None, UnitOfTime.HOURS, icon="mdi:air-filter"),
    ERVSensorSpec("resFilExTL", "新风集尘滤网剩余寿命", "res_filter_life", None, UnitOfTime.HOURS, icon="mdi:air-filter"),
    ERVSensorSpec(
        "resFilClTL",
        "滤网清洗提醒剩余时间",
        "res_filter_clean_remaining",
        SensorDeviceClass.DURATION,
        UnitOfTime.HOURS,
        icon="mdi:air-filter",
    ),
)

LD6C_OPTIONAL_SENSOR_KEYS = frozenset({"raPMC", "resFilClTL"})


def _has_valid_optional_value(coordinator, key: str) -> bool:
    data = coordinator.data or {}
    raw = data.get(key)
    if raw is None and key in SENSOR_ALIASES:
        raw = data.get(SENSOR_ALIASES[key])
    try:
        value = int(raw)
    except (TypeError, ValueError, OverflowError):
        return False
    return value >= 0 and value not in SENSOR_INVALID_VALUES.get(key, ())


def _specs_for_coordinator(coordinator) -> tuple[ERVSensorSpec, ...]:
    category = extract_device_category(coordinator.device_id)
    if category is not None and category not in ERV_CATEGORIES:
        return ()
    allowed_keys = SENSOR_KEYS_BY_SUBTYPE.get(coordinator.device_subtype)
    if allowed_keys is None:
        if category not in ERV_CATEGORIES:
            return ()
        return tuple(
            spec
            for spec in SENSOR_SPECS
            if _has_valid_optional_value(coordinator, spec.key)
        )
    return tuple(
        spec
        for spec in SENSOR_SPECS
        if spec.key in allowed_keys
        or (
            coordinator.device_subtype == DEVICE_SUBTYPE_LD6C
            and spec.key in LD6C_OPTIONAL_SENSOR_KEYS
            and _has_valid_optional_value(coordinator, spec.key)
        )
    )


def _declarative_sensor_present(coordinator, spec) -> bool:
    if not spec.require_present:
        return True
    data = coordinator.data or {}
    for key in (spec.key, *spec.fallback_keys):
        if key in data and data.get(key) not in (None, ""):
            raw = data.get(key)
            if raw is not None:
                try:
                    if int(raw) in spec.invalid_values:
                        continue
                except (TypeError, ValueError):
                    pass
            return True
    return False


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up Panasonic Smart China sensor entities."""
    account = get_account(hass, entry)
    added: set[tuple[str, str]] = set()

    def _add_entities() -> None:
        entities = []
        for coordinator in account.coordinators.values():
            for spec in _specs_for_coordinator(coordinator):
                identity = (coordinator.device_id, spec.key)
                if identity not in added:
                    added.add(identity)
                    entities.append(PanasonicERVSensor(coordinator, spec))

            has_yuba = getattr(
                coordinator,
                "has_yuba_sensors",
                coordinator.device_subtype == DEVICE_SUBTYPE_YUBA,
            )
            if has_yuba:
                alarm_id = (coordinator.device_id, "yuba_alarm_status")
                if alarm_id not in added:
                    added.add(alarm_id)
                    entities.append(PanasonicYubaAlarmSensor(coordinator))
                remaining_id = (coordinator.device_id, "yuba_remaining_time")
                if remaining_id not in added:
                    added.add(remaining_id)
                    entities.append(PanasonicYubaRemainingTimeSensor(coordinator))

            for spec in getattr(coordinator, "declarative_sensors", ()):
                identity = (coordinator.device_id, f"decl_{spec.unique_suffix}")
                if identity not in added and _declarative_sensor_present(
                    coordinator, spec
                ):
                    added.add(identity)
                    entities.append(PanasonicDeclarativeSensor(coordinator, spec))

            protocol_diag_id = (coordinator.device_id, "protocol_diagnostics")
            comm_diag_id = (coordinator.device_id, "comm_diagnostics")
            # Only real coordinators expose the diagnostics snapshot API;
            # test fakes keep their historical exact entity counts.
            if hasattr(coordinator, "diagnostics_snapshot"):
                if protocol_diag_id not in added:
                    added.add(protocol_diag_id)
                    entities.append(PanasonicProtocolDiagnosticsSensor(coordinator))
                if comm_diag_id not in added:
                    added.add(comm_diag_id)
                    entities.append(PanasonicCommDiagnosticsSensor(coordinator))
        if entities:
            async_add_entities(entities)

    _add_entities()
    for coordinator in account.coordinators.values():
        entry.async_on_unload(coordinator.async_add_listener(_add_entities))


class PanasonicERVSensor(CoordinatorEntity, SensorEntity):
    """Panasonic ERV measurement sensor."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, spec: ERVSensorSpec) -> None:
        super().__init__(coordinator)
        self._spec = spec
        self._attr_name = f"{coordinator.device_name} {spec.name_suffix}"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_{spec.unique_suffix}"
        self._attr_device_info = coordinator.ha_device_info
        if spec.device_class is not None:
            self._attr_device_class = spec.device_class
        if spec.unit is not None:
            self._attr_native_unit_of_measurement = spec.unit
        if spec.icon:
            self._attr_icon = spec.icon

    @property
    def native_value(self):
        raw = self._raw_value()
        if raw in (None, ""):
            return None
        if self._is_invalid_value(raw):
            return None
        try:
            return int(raw)
        except (TypeError, ValueError):
            try:
                return float(raw)
            except (TypeError, ValueError):
                return None

    def _raw_value(self):
        data = self.coordinator.data or {}
        raw = data.get(self._spec.key)
        if raw is not None:
            return raw
        alias = SENSOR_ALIASES.get(self._spec.key)
        if alias:
            return data.get(alias)
        return None

    def _is_invalid_value(self, raw) -> bool:
        try:
            numeric = int(raw)
        except (TypeError, ValueError):
            return False
        return numeric in SENSOR_INVALID_VALUES.get(self._spec.key, ())


class PanasonicDeclarativeSensor(CoordinatorEntity, SensorEntity):
    """Declarative sensor for AC, purifier, humidifier, fridge, laundry, knob."""

    def __init__(self, coordinator, spec) -> None:
        super().__init__(coordinator)
        self._spec = spec
        self._attr_name = f"{coordinator.device_name} {spec.name_suffix}"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_{spec.unique_suffix}"
        self._attr_device_info = coordinator.ha_device_info
        if spec.device_class in _DEVICE_CLASS_MAP:
            self._attr_device_class = _DEVICE_CLASS_MAP[spec.device_class]
        if spec.unit in _UNIT_MAP:
            self._attr_native_unit_of_measurement = _UNIT_MAP[spec.unit]
        elif spec.unit is not None:
            self._attr_native_unit_of_measurement = spec.unit
        if spec.state_class in _STATE_CLASS_MAP:
            self._attr_state_class = _STATE_CLASS_MAP[spec.state_class]
        if spec.icon:
            self._attr_icon = spec.icon

    def _raw_value(self):
        data = self.coordinator.data or {}
        for key in (self._spec.key, *self._spec.fallback_keys):
            if key in data and data.get(key) is not None:
                return data.get(key)
        return None

    @property
    def native_value(self):
        raw = self._raw_value()
        if raw in (None, ""):
            return None
        try:
            numeric = int(raw)
        except (TypeError, ValueError):
            try:
                fval = float(raw)
            except (TypeError, ValueError):
                return str(raw)
            return round(fval * self._spec.scale, 2) if self._spec.scale != 1.0 else fval

        if self._spec.key == "inhaleTemperature" and ac.is_stuck_return_air(
            self.coordinator.dev_sub_type_id, numeric
        ):
            return None
        if numeric in self._spec.invalid_values:
            return None
        if self._spec.key == "inhaleTemperature" and ac.whole_degree_intake(self.coordinator.dev_sub_type_id):
            return float(numeric)
        if self._spec.value_map is not None:
            return self._spec.value_map.get(numeric, str(numeric))
        if self._spec.scale != 1.0:
            return round(numeric * self._spec.scale, 2)
        return numeric


class PanasonicYubaAlarmSensor(CoordinatorEntity, SensorEntity):
    """YUBA (0820) alarmStatus F-code sensor."""

    _attr_icon = "mdi:alert-circle-outline"
    _attr_state_class = None

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = f"{coordinator.device_name} 故障状态"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_alarm_status"
        self._attr_device_info = coordinator.ha_device_info

    def _alarm_code(self) -> int | None:
        raw = (self.coordinator.data or {}).get("alarmStatus")
        if raw in (None, ""):
            return None
        try:
            code = int(raw)
        except (TypeError, ValueError):
            return None
        if code < 0 or code == 255:
            return None
        return code

    @property
    def native_value(self) -> str | None:
        code = self._alarm_code()
        if code is None:
            return None
        return YUBA_ALARM_STATUS_MAP.get(code, f"未知故障 ({code})")

    @property
    def extra_state_attributes(self) -> dict:
        data = self.coordinator.data or {}
        attrs = {}
        code = self._alarm_code()
        if code is not None:
            attrs["alarm_code"] = code
        for key in ("offline", "otaStatus"):
            if key in data:
                attrs[key] = data[key]
        return attrs


class PanasonicYubaRemainingTimeSensor(CoordinatorEntity, SensorEntity):
    """YUBA (0820) timer remaining time sensor (HH:MM or 连续)."""

    _attr_icon = "mdi:timer-outline"
    _attr_state_class = None

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = f"{coordinator.device_name} 定时剩余时间"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_remaining_time"
        self._attr_device_info = coordinator.ha_device_info

    def _int_field(self, key: str) -> int | None:
        raw = (self.coordinator.data or {}).get(key)
        if raw in (None, ""):
            return None
        try:
            return int(raw)
        except (TypeError, ValueError):
            return None

    def _is_continuous(self) -> bool:
        if self._int_field("runM") in (0x00, 0x20, 0x30):
            return False
        time_set = self._int_field("timeSet")
        hour = self._int_field("timeHourLeft")
        return time_set == YUBA_TIME_CONTINUOUS or hour == YUBA_LEFT_TIME_CONTINUOUS

    @property
    def native_value(self) -> str | None:
        if self._is_continuous():
            return YUBA_TIME_CONTINUOUS_TEXT
        hour = self._int_field("timeHourLeft")
        minute = self._int_field("timeMinuteLeft")
        if hour is None or minute is None:
            return None
        if hour < 0 or minute < 0 or hour >= 127 or minute >= 60:
            return None
        return f"{hour:02d}:{minute:02d}"

    @property
    def extra_state_attributes(self) -> dict:
        continuous = self._is_continuous()
        hour = self._int_field("timeHourLeft")
        minute = self._int_field("timeMinuteLeft")
        valid_hm = (
            hour is not None
            and minute is not None
            and 0 <= hour < 127
            and 0 <= minute < 60
        )
        return {
            "continuous": continuous,
            "remaining_minutes": (
                None if (continuous or not valid_hm) else hour * 60 + minute
            ),
            "timeHourLeft": hour,
            "timeMinuteLeft": minute,
            "timeSet": self._int_field("timeSet"),
        }


class PanasonicProtocolDiagnosticsSensor(CoordinatorEntity, SensorEntity):
    """Protocol & adaptation diagnostics card shown under the device's Diagnostics section."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:chip"
    _attr_state_class = None

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = f"{coordinator.device_name} 协议与适配状态"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_protocol_diagnostics"
        self._attr_device_info = coordinator.ha_device_info

    def _snapshot(self) -> dict:
        snapshot = getattr(self.coordinator, "diagnostics_snapshot", None)
        if snapshot is None:
            return {}
        return snapshot()

    @property
    def native_value(self) -> str:
        snapshot = self._snapshot()
        if not snapshot:
            return "未知"
        protocol = snapshot.get("protocol")
        if protocol == "UNSUPPORTED":
            category = snapshot.get("device_category")
            return f"暂未适配（品类 {category}）" if category else "暂未适配"
        return f"{protocol}（{snapshot.get('verification_label', '未知')}）"

    @property
    def extra_state_attributes(self) -> dict:
        snapshot = self._snapshot()
        from .protocols.base import CATEGORY_LABELS

        category = snapshot.get("device_category")
        return {
            "device_category": category,
            "category_label": CATEGORY_LABELS.get(category),
            "dev_sub_type_id": snapshot.get("dev_sub_type_id"),
            "protocol": snapshot.get("protocol"),
            "verification": snapshot.get("verification"),
            "verification_label": snapshot.get("verification_label"),
            "status_get_url": snapshot.get("status_get_url"),
            "status_set_url": snapshot.get("status_set_url"),
            "identity_placement": snapshot.get("identity_placement"),
            "raw_status_field_count": snapshot.get("raw_status_field_count"),
        }


class PanasonicCommDiagnosticsSensor(CoordinatorEntity, SensorEntity):
    """Polling & control health diagnostics card shown under the device's Diagnostics section."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:cloud-check"
    _attr_state_class = None

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = f"{coordinator.device_name} 通信诊断"
        self._attr_unique_id = f"panasonic_{coordinator.device_id}_comm_diagnostics"
        self._attr_device_info = coordinator.ha_device_info

    @property
    def native_value(self) -> str:
        status_error = getattr(self.coordinator, "last_status_error", None)
        command_error = getattr(self.coordinator, "last_command_error", None)
        if status_error:
            compact = " ".join(str(status_error).split())[:120]
            return f"轮询异常：{compact}"
        if command_error:
            compact = " ".join(str(command_error).split())[:120]
            return f"控制异常：{compact}"
        if getattr(self.coordinator, "last_status_ok", None):
            return "正常"
        return "等待首次轮询"

    @property
    def extra_state_attributes(self) -> dict:
        snapshot = getattr(self.coordinator, "diagnostics_snapshot", lambda: {})()
        return {
            "last_status_poll": snapshot.get("last_status_poll"),
            "last_status_poll_error": snapshot.get("last_status_poll_error"),
            "last_command": snapshot.get("last_command"),
            "last_command_error": snapshot.get("last_command_error"),
        }
