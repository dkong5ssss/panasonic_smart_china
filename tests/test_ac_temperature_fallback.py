"""Isolated regression tests for the climate temperature fallback logic.

The methods are loaded from the integration AST so these checks also run in a
minimal environment without the Home Assistant runtime.
"""
import ast
import math
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock

from tests.test_account_data import _load_package_module

ac = _load_package_module("protocols.ac", "protocols/ac.py")

source = Path(__file__).parents[1] / "custom_components/panasonic_smart_china/climate.py"
tree = ast.parse(source.read_text())
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PanasonicClimateEntity")
methods = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in {"_external_temperature", "current_temperature"}]
module = ast.Module(body=[ast.ClassDef(name="Subject", bases=[], keywords=[], body=methods, decorator_list=[])], type_ignores=[])
ast.fix_missing_locations(module)
namespace: dict = {"ac": ac, "math": math, "UnitOfTemperature": SimpleNamespace(CELSIUS="°C", FAHRENHEIT="°F")}
exec(compile(module, str(source), "exec"), namespace)
Subject = namespace["Subject"]


class TemperatureFallbackTests(unittest.TestCase):
    def setUp(self):
        self.entity = Subject()
        self.entity.coordinator = SimpleNamespace(dev_sub_type_id="AirconARC-01-01")
        self.entity._external_temperature_sensor = "sensor.room"
        self.entity._spec = SimpleNamespace(current_temp_keys=["inhaleTemperature"], temp_scale=2)
        self.entity._int_field = MagicMock(return_value=128)
        self.entity.hass = SimpleNamespace(states=SimpleNamespace(get=MagicMock()))

    def test_vrf_intake_only(self):
        self.entity.coordinator.dev_sub_type_id = "AirconVRF-2022-01"
        self.entity._int_field.return_value = 19
        self.assertEqual(self.entity.current_temperature, 19)
        self.entity._spec.current_temp_keys = ["insideTemperature"]
        self.assertEqual(self.entity.current_temperature, 9.5)

    def state(self, value, unit="°C"):
        self.entity.hass.states.get.return_value = SimpleNamespace(state=value, attributes={"unit_of_measurement": unit})

    def test_arc_stuck_return_air_is_not_room_temperature(self):
        self.state("18.2")
        self.entity._int_field.return_value = 125
        self.assertEqual(self.entity.current_temperature, 18.2)
        self.entity._spec.current_temp_keys.append("insideTemperature")
        self.entity._int_field.side_effect = [125, 42]
        self.assertEqual(self.entity.current_temperature, 21)
        self.entity.coordinator.dev_sub_type_id = "AirconVRF-2022-01"
        self.entity._int_field.side_effect = [20]
        self.assertEqual(self.entity.current_temperature, 20)
        self.entity.coordinator.dev_sub_type_id = "AirconVRF-2022-02"
        self.entity._int_field.side_effect = [20]
        self.assertEqual(self.entity.current_temperature, 10)

    def test_cloud_value_has_priority(self):
        self.state("20")
        self.entity._int_field.return_value = 46
        self.assertEqual(self.entity.current_temperature, 23)
        self.entity.hass.states.get.assert_not_called()

    def test_celsius_and_fahrenheit(self):
        self.state("21.4")
        self.assertEqual(self.entity.current_temperature, 21.4)
        self.state("68", "°F")
        self.assertEqual(self.entity.current_temperature, 20)

    def test_invalid_external_values(self):
        for value, unit in [("unknown", "°C"), ("nan", "°C"), ("inf", "°C"), ("20", "%")]:
            with self.subTest(value=value, unit=unit):
                self.state(value, unit)
                self.assertIsNone(self.entity.current_temperature)
        self.entity.hass.states.get.return_value = None
        self.assertIsNone(self.entity.current_temperature)
        self.entity._external_temperature_sensor = None
        self.assertIsNone(self.entity.current_temperature)


if __name__ == "__main__":
    unittest.main()
