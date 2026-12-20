"""Synthetic 0600/40 display scenarios. No cloud calls or device exports."""
import unittest

from tests.test_account_data import _load_package_module

const = _load_package_module("const", "const.py")
from custom_components.panasonic_smart_china.protocols import double_laundry as double


def parse(upper, lower, **faults):
    return double.parse_status(faults, {"statusList": [upper, lower]})


class DoubleLaundryTests(unittest.TestCase):
    def test_exact_category_and_subtype_only(self):
        self.assertTrue(double.matches("0600", 40))
        self.assertTrue(double.matches("0600", "40"))
        for cat, sub in (("0600", "42"), ("0600", "400"), ("0610", 40), (None, 40)):
            self.assertFalse(double.matches(cat, sub))

    def test_discovery_matches_only_numeric_subtype_40_in_washer_category(self):
        for category, subtype, expected in (
            ("0600", "40", double.DOUBLE_WASHER),
            ("0600", 40, double.DOUBLE_WASHER),
            ("0600", "400", const.DEVICE_SUBTYPE_WASHER_0600),
            ("0600", "42", const.DEVICE_SUBTYPE_WASHER_0600),
            ("0610", "40", const.DEVICE_SUBTYPE_DRYER_0610),
        ):
            info = {"devSubTypeId": subtype}
            self.assertEqual(const.detect_device_subtype(f"TEST_{category}_X", info), expected)
        self.assertIs(const.SUPPORTED_PROTOCOLS[double.DOUBLE_WASHER], double.PROTOCOL)

    def test_both_drum_programs_and_independent_countdowns(self):
        upper = {"runingStage": 2, "runingStatus": 1, "program": 1, "runingTimeResidual": 50}
        lower = {"runingStage": 2, "runingStatus": 1, "program": 13, "runingTimeResidual": 15}
        first = parse(upper, lower)
        second = parse(upper, {**lower, "runingTimeResidual": 14})
        self.assertEqual(double.PROGRAMS[first["upper_program"]], "棉织物")
        self.assertEqual(double.PROGRAMS[first["lower_program"]], "超快速")
        self.assertEqual(first["upper_running"], first["lower_running"])
        self.assertEqual(first["upper_running"], 1)
        self.assertEqual(second, {**first, "lower_minutes": 14})

    def test_bottom_cotton_44_minutes_upper_standby(self):
        result = parse(
            {"runingStage": 1, "runingStatus": 0, "program": 34},
            {"runingStage": "2", "runingStatus": "1", "runingTimeResidual": "44",
             "program": 1, "remoteStatus": 0, "unused": "omit"},
        )
        self.assertEqual(result, {
            "upper_stage": 1, "upper_running": 0, "lower_stage": 2,
            "lower_running": 1, "lower_minutes": 44, "lower_program": 1,
        })

    def test_parallel_cycles_and_pause(self):
        result = parse(
            {"runingStage": 2, "runingStatus": 1, "runingTimeResidual": 75},
            {"runingStage": 2, "runingStatus": 0, "runingTimeResidual": 12},
        )
        self.assertEqual((result["upper_minutes"], result["lower_minutes"]), (75, 12))
        self.assertEqual((result["upper_running"], result["lower_running"]), (1, 0))
        self.assertEqual(double.STAGES[result["lower_stage"]], "暂停中")

    def test_no_false_finish(self):
        for stage in (0, 1, 2, 3, 4, 5, 6, 7):
            item = {"runingStage": stage, "runingTimeResidual": 0, "runingStatus": 1}
            result = parse(item, item)
            self.assertEqual(result["upper_stage"], stage)
            self.assertEqual("lower_minutes" in result, stage == 2)
            self.assertEqual(result.get("upper_running") == 1, stage == 2)

    def test_invalid_or_missing_data(self):
        valid = {"runingStage": 1}
        for records in (None, [], [valid], [valid] * 3, [None, valid], [valid, {}],
                        [valid, {"runingStage": True}], [valid, {"runingStage": 8}]):
            with self.assertRaises(double.DoubleStatusError):
                double.parse_status({}, {"statusList": records})
        for bad in (-1, 65535, "44.5", False, None, "9" * 5000):
            result = parse(valid, {"runingStage": 2, "runingTimeResidual": bad})
            self.assertNotIn("lower_minutes", result)
            self.assertNotIn("lower_running", result)

    def test_fault_precedes_stale_finished_record(self):
        item = {"runingStage": 5}
        result = parse(item, item, upperCode="U11")
        self.assertEqual(result["upper_stage"], 6)
        self.assertNotIn("upper_running", result)
        self.assertEqual(result["lower_stage"], 5)
        with self.assertRaisesRegex(double.DoubleStatusError, "下筒离线"):
            parse(item, item, lowerCode="OFFLINE")
