"""Pure-Python multi-appliance protocol & detection regression tests.

Runs without Home Assistant installed (as well as in full CI):
    python3 -m unittest tests/test_multi_appliance_protocols.py -v
"""
from __future__ import annotations

import hashlib
import unittest

from tests.test_account_data import _load_package_module

const = _load_package_module("const", "const.py")


def _expected_token(device_id: str) -> str:
    mac, category, suffix = device_id.split("_")
    stoken = mac.upper()[6:] + "_" + category.upper() + "_" + mac.upper()[:6]
    inner = hashlib.sha512(stoken.encode()).hexdigest()
    return hashlib.sha512((inner + "_" + suffix).encode()).hexdigest()


class MultiApplianceProtocolTests(unittest.TestCase):
    def test_non_erv_legacy_sensor_maps_are_empty(self):
        from custom_components.panasonic_smart_china.protocols import (
            SENSOR_KEYS_BY_SUBTYPE, SUPPORTED_PROTOCOLS,
        )
        from custom_components.panasonic_smart_china.protocols.base import ERV_CATEGORIES
        for name, protocol in SUPPORTED_PROTOCOLS.items():
            if protocol.get("categories") and not set(protocol["categories"]) & ERV_CATEGORIES:
                with self.subTest(name=name):
                    self.assertEqual(SENSOR_KEYS_BY_SUBTYPE[name], ())

    def test_erv_capabilities_are_explicit(self):
        from custom_components.panasonic_smart_china.protocols.erv import ERV_PROTOCOLS
        for name, protocol in ERV_PROTOCOLS.items():
            with self.subTest(name=name):
                self.assertTrue(protocol["supports_fan_entity"])
                self.assertIn("supports_holiday_switch", protocol)

    def test_all_ten_categories_registered(self):
        expected_categories = {
            "0100",
            "0600",
            "0610",
            "0630",
            "0800",
            "0810",
            "0820",
            "0830",
            "0840",
            "0850",
            "0900",
        }
        self.assertTrue(expected_categories.issubset(const.SUPPORTED_DEVICE_CATEGORIES))
        for cat in expected_categories:
            self.assertTrue(
                const.protocols_for_category(cat),
                f"Expected at least one protocol registered for category {cat}",
            )

    def test_three_tier_category_first_detection(self):
        cases = [
            # ERV (0800 / 0850)
            ("AABBCCDDEEFF_0800_1", {"devSubTypeId": "CABINET-01"}, const.DEVICE_SUBTYPE_CABINET),
            ("AABBCCDDEEFF_0800_1", {"devSubTypeId": "ERV-01"}, const.DEVICE_SUBTYPE_ERV),
            ("AABBCCDDEEFF_0800_1", {"devSubTypeId": "smallErvSec"}, const.DEVICE_SUBTYPE_SMALL_ERV_SEC),
            ("AABBCCDDEEFF_0800_1", {"devSubTypeId": "LD5C-X"}, const.DEVICE_SUBTYPE_LD5C_X),
            ("AABBCCDDEEFF_0800_1", {"devSubTypeId": "LD5C"}, const.DEVICE_SUBTYPE_LD5C),
            ("AABBCCDDEEFF_0800_1", {"devSubTypeId": "LD6C"}, const.DEVICE_SUBTYPE_LD6C),
            ("AABBCCDDEEFF_0800_1", {"devSubTypeId": "DCERV-03"}, const.DEVICE_SUBTYPE_DC_ERV),
            ("AABBCCDDEEFF_0800_1", {"devSubTypeId": "NEWDCERV"}, const.DEVICE_SUBTYPE_NEW_DC_ERV),
            ("AABBCCDDEEFF_0850_1", {"devSubTypeId": "SMALLERV03"}, const.DEVICE_SUBTYPE_SMALL_ERV),
            ("AABBCCDDEEFF_0800_1", {"devSubTypeId": "UNKNOWN_NEW_ERV"}, const.DEVICE_SUBTYPE_AUTO),
            # YUBA (0820)
            (
                "AABBCCDDEEFF_0820_Aircle-05-15",
                {"devSubTypeId": "Aircle-05-15", "statusAll": {"lightSet": "1", "timeSet": "30"}},
                const.DEVICE_SUBTYPE_YUBA,
            ),
            ("AABBCCDDEEFF_0820_RB20VL1", {"devSubTypeId": "FV-RB20VL1"}, const.DEVICE_SUBTYPE_YUBA),
            ("AABBCCDDEEFF_0820_Aircle-05-03", {"devSubTypeId": "RB20VD1"}, const.DEVICE_SUBTYPE_YUBA),
            ("AABBCCDDEEFF_0820_RB20VD1", {"devSubTypeId": "FV-RB20VD1"}, const.DEVICE_SUBTYPE_YUBA),
            ("AABBCCDDEEFF_0820_54BA1C", {"devSubTypeId": "54BA1C"}, const.DEVICE_SUBTYPE_YUBA_54BA1C),
            ("AABBCCDDEEFF_0820_Aircle-05-15", {"devSubTypeId": "JDBQVL2"}, const.DEVICE_SUBTYPE_YUBA_JDBQVL2),
            ("AABBCCDDEEFF_0820_JDBQVL2", {"devSubTypeId": "FV-JDBQVL2"}, const.DEVICE_SUBTYPE_YUBA_JDBQVL2),
            # Air Purifiers (0810) & Air Cleaner (0830)
            ("AABBCCDDEEFF_0810_PXP60C", {"devSubTypeId": "F-PXP60C"}, const.DEVICE_SUBTYPE_PURIFIER_PXP60C),
            ("AABBCCDDEEFF_0810_63C8PX", {"devSubTypeId": "63C8PX"}, const.DEVICE_SUBTYPE_PURIFIER_PXP60C),
            ("AABBCCDDEEFF_0810_VXR110C", {"devSubTypeId": "F-VXR110C"}, const.DEVICE_SUBTYPE_PURIFIER_VXR110C),
            ("AABBCCDDEEFF_0810_113C8VX", {"devSubTypeId": "113C8VX"}, const.DEVICE_SUBTYPE_PURIFIER_VXR110C),
            ("AABBCCDDEEFF_0830_Aircle-14-01", {"devSubTypeId": "Aircle-14-01"}, const.DEVICE_SUBTYPE_AIR_CLEANER_0830),
            # Humidifier (0840)
            ("9C1221D225B3_0840_Aircle-17-05", {"devSubTypeId": "Aircle-17-05"}, const.DEVICE_SUBTYPE_HUMIDIFIER_0840),
            ("9C1221D225B3_0840_FE-Z16C", {"devSubTypeId": "FE-Z16C"}, const.DEVICE_SUBTYPE_HUMIDIFIER_0840),
            # Air Conditioners (0900)
            ("AABBCCDDEEFF_0900_1", {"devSubTypeId": "CZ-RD501DW2"}, const.DEVICE_SUBTYPE_AC_DUCTED_0900),
            ("AABBCCDDEEFF_0900_1", {"devSubTypeId": "AirconCommon-2024-03"}, const.DEVICE_SUBTYPE_AC_SPLIT_0900),
            # Refrigerator (0100)
            ("AABBCCDDEEFF_0100_Fridge-42", {"devSubTypeId": "Fridge-42"}, const.DEVICE_SUBTYPE_FRIDGE_0100),
            ("AABBCCDDEEFF_0100_Fridge-55", {"devSubTypeId": "Fridge-55"}, const.DEVICE_SUBTYPE_FRIDGE_0100),
            # Laundry & Knob (0600 / 0610 / 0630)
            ("AABBCCDDEEFF_0600_03-03", {"devSubTypeId": "32"}, const.DEVICE_SUBTYPE_WASHER_0600),
            ("AABBCCDDEEFF_0610_03-03", {"devSubTypeId": "29"}, const.DEVICE_SUBTYPE_DRYER_0610),
            ("AABBCCDDEEFF_0630_03-03", {"devSubTypeId": "45"}, const.DEVICE_SUBTYPE_KNOB_0630),
            # Unsupported category must NOT fall back to SmallERV or AUTO
            ("AABBCCDDEEFF_0200_Rice-01", {"devSubTypeId": "RC-01"}, const.DEVICE_SUBTYPE_UNSUPPORTED),
            ("AABBCCDDEEFF_0400_Toilet-01", {"devSubTypeId": "DL-01"}, const.DEVICE_SUBTYPE_UNSUPPORTED),
        ]
        for device_id, info, expected in cases:
            with self.subTest(device_id=device_id, info=info):
                self.assertEqual(const.detect_device_subtype(device_id, info), expected)

    def test_cross_category_aircle_isolation(self):
        """Aircle-* devices in 0820/0830/0840 never cross-match."""
        yuba = const.detect_device_subtype(
            "AABBCCDDEEFF_0820_Aircle-05-15",
            {"devSubTypeId": "Aircle-05-15", "statusAll": {"lightSet": "1", "timeSet": "30"}},
        )
        cleaner = const.detect_device_subtype(
            "AABBCCDDEEFF_0830_Aircle-14-01",
            {"devSubTypeId": "Aircle-14-01", "statusAll": {"lightSet": "1", "timeSet": "30"}},
        )
        humidifier = const.detect_device_subtype(
            "9C1221D225B3_0840_Aircle-17-05",
            {"devSubTypeId": "Aircle-17-05", "statusAll": {"humidSet": "6", "runSta": "1"}},
        )
        self.assertEqual(yuba, const.DEVICE_SUBTYPE_YUBA)
        self.assertEqual(cleaner, const.DEVICE_SUBTYPE_AIR_CLEANER_0830)
        self.assertEqual(humidifier, const.DEVICE_SUBTYPE_HUMIDIFIER_0840)

    def test_fridge_set_endpoint_is_not_mqtt(self):
        proto = const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_FRIDGE_0100]
        self.assertTrue(proto["get_url"].endswith("/FDevGetStatusInfo"))
        self.assertTrue(proto["set_url"].endswith("/FDevSetStatusInfo"))
        self.assertNotIn("Mqtt", proto["set_url"])

    def test_purifier_nanoe_is_inverted_per_official_js(self):
        for subtype in (
            const.DEVICE_SUBTYPE_PURIFIER_PXP60C,
            const.DEVICE_SUBTYPE_PURIFIER_VXR110C,
        ):
            proto = const.SUPPORTED_PROTOCOLS[subtype]
            switches = {sw.key: sw for sw in proto["declarative_switches"]}
            self.assertEqual(switches["nanoe"].on_value, 0)
            self.assertEqual(switches["nanoe"].off_value, 1)

    def test_humidifier_0840_excludes_th1_and_uses_sparse_nested_params(self):
        proto = const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_HUMIDIFIER_0840]
        self.assertTrue(proto["sparse_control_payload"])
        self.assertFalse(proto["set_identity_top_level"])
        self.assertNotIn("tH1", proto["safe_control_keys"])

    def test_split_ac_sleep_official_sparse_commands_and_guard(self):
        from custom_components.panasonic_smart_china.protocols.ac import split_ac_sleep_command

        on = {"runStatus": 48, "sleep": 0, "sleepEx": 1}
        self.assertEqual(split_ac_sleep_command(on, True), {
            "buzzer": 65, "runStatus": 48, "highCool": 0, "sleep": 1,
            "cool": 0, "lamp": 1, "windSet": 49, "rd": 0, "aidSleep": 0,
        })
        self.assertEqual(split_ac_sleep_command({**on, "sleep": 1}, False), {
            "buzzer": 65, "runStatus": 48, "sleep": 0,
        })
        for status in ({**on, "runStatus": 49}, {**on, "runStatus": None},
                       {**on, "sleepEx": 0}, {**on, "sleepEx": None},
                       {**on, "sleep": 255}):
            with self.subTest(status=status):
                self.assertIsNone(split_ac_sleep_command(status, True))
                self.assertIsNone(split_ac_sleep_command(status, False))

    def test_split_ac_powerful_mode_and_guard(self):
        from custom_components.panasonic_smart_china.protocols.ac import (
            split_ac_boost_state, split_ac_boost_command,
        )

        for target, mode, cap in (("powerful_cool", 66, "highCoolEx"),
                                  ("powerful_heat", 67, "highWarmEx")):
            other = 67 if mode == 66 else 66
            active = {"runStatus": "48", "runMode": str(mode), cap: "1", "highCool": "1"}
            self.assertTrue(split_ac_boost_state(active, target))
            self.assertEqual(split_ac_boost_command(active, target, True), {})
            self.assertEqual(split_ac_boost_command(active, target, False),
                             {"buzzer": 65, "runStatus": 48, "highCool": 0})
            for status in ({**active, "runMode": other}, {**active, "highCool": 0}):
                self.assertFalse(split_ac_boost_state(status, target))
                self.assertEqual(split_ac_boost_command(status, target, False), {})
                self.assertEqual(split_ac_boost_command(status, target, True),
                                 {"buzzer": 65, "runStatus": 48, "runMode": mode, "highCool": 1})
            off = {**active, "runStatus": 49}
            self.assertFalse(split_ac_boost_state(off, target))
            self.assertEqual(split_ac_boost_command(off, target, False), {})
            self.assertEqual(split_ac_boost_command(off, target, True),
                             {"buzzer": 65, "runStatus": 48})
            for key, value in (("runStatus", 255), ("runMode", None), (cap, 0),
                               (cap, 255), ("highCool", 255), ("highCool", None)):
                invalid = {**active, key: value}
                self.assertIsNone(split_ac_boost_state(invalid, target))
                for enabled in (True, False):
                    self.assertIsNone(split_ac_boost_command(invalid, target, enabled))
        proto = const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_AC_SPLIT_0900]
        spec = next(s for s in proto["declarative_switches"] if s.unique_suffix == "powerful_heat")
        self.assertEqual((spec.key, spec.capability_key), ("highCool", "highWarmEx"))

    def test_split_ac_sleep_is_capability_gated_and_excluded_from_regular_bean(self):
        proto = const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_AC_SPLIT_0900]
        spec = next(s for s in proto["declarative_switches"] if s.key == "sleep")
        self.assertEqual(spec.capability_key, "sleepEx")
        self.assertTrue(spec.require_present)
        self.assertIn("sleep", proto["safe_control_keys"])
        for key in ("sleep", "rd", "aidSleep"):
            self.assertNotIn(key, proto["control_bean_keys"])

    def test_split_ac_0900_endpoints_and_inverted_power(self):
        proto = const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_AC_SPLIT_0900]
        self.assertTrue(proto["get_url"].endswith("/ACDevGetStatusInfoAW"))
        self.assertTrue(proto["set_url"].endswith("/ACDevSetStatusNewProtocol"))
        spec = proto["climate_spec"]
        self.assertEqual(spec.power_on_value, 48)
        self.assertEqual(spec.power_off_value, 49)

    def test_split_ac_0900_temptype_scaling_and_inhale_sentinels(self):
        # Official 0900/AirconCommon JS: tempType=0 uses 1°C integers (step=1.0),
        # tempType=1 uses 0.5°C half-degrees (step=0.5). CS-CA50K410N (Refs #36)
        # reports tempType=0, setTemperature=30, and inhaleTemperature=128 (0x80).
        proto = const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_AC_SPLIT_0900]
        spec = proto["climate_spec"]
        self.assertEqual(spec.temp_scale_field, "tempType")
        self.assertEqual(spec.temp_scale_by_value, {0: 1.0, 1: 2.0})
        self.assertEqual(spec.temp_step_by_value, {0: 1.0, 1: 0.5})
        self.assertNotIn("tempType", proto["safe_control_keys"])
        intake = next(
            s for s in proto["declarative_sensors"] if s.key == "inhaleTemperature"
        )
        self.assertIn(127, intake.invalid_values)
        self.assertIn(128, intake.invalid_values)

    def test_ducted_ac_0900_maps_nanoe_mode_as_fan_only(self):
        # Official 0900/AirconET constants.js: RUN_MODE.FAN == 0x06 and
        # RUN_MODE_STR[6] == "nanoe" — the standalone nanoe menu entry the
        # official app exposes; devices report runMode=6 while in it.
        proto = const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_AC_DUCTED_0900]
        spec = proto["climate_spec"]
        self.assertEqual(spec.hvac_to_wire["fan_only"], 6)
        self.assertEqual(spec.wire_to_hvac[6], "fan_only")
        self.assertNotEqual(spec.hvac_to_wire["fan_only"], spec.hvac_to_wire["cool"])

    def test_erv_speed_step_constants_remain_isolated(self):
        self.assertEqual(
            const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_CABINET]["air_volume_steps"],
            [1, 2, 3, 4, 5],
        )
        self.assertEqual(
            const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_ERV]["air_volume_steps"],
            [1, 2, 3],
        )
        self.assertEqual(
            const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_SMALL_ERV]["air_volume_steps"],
            [1, 3],
        )
        self.assertEqual(
            const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_SMALL_ERV_SEC]["air_volume_steps"],
            [1, 3],
        )
        self.assertEqual(
            const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_DC_ERV]["air_volume_steps"],
            [0, 1],
        )
        self.assertEqual(
            const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_LD6C]["air_volume_steps"],
            [0, 1, 2],
        )

    def test_ld5c_x_uses_split_get_and_set_endpoints(self):
        proto = const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_LD5C_X]
        self.assertTrue(proto["get_url"].endswith("/ADevGetStatusInfoLD5CX"))
        self.assertTrue(proto["set_url"].endswith("/ADevSetStatusInfoLD5C"))
        self.assertEqual(proto["run_mode_to_option"][5], "严寒模式")

    def test_jdbqvl2_air_controls_are_mode_scoped(self):
        proto = const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_YUBA_JDBQVL2]
        controls = {s["field"]: s for s in proto["extra_selects"]}
        for field, modes, values in (
            ("windVoSet", (3,), (0, 1)),
            ("windKindSet", (4, 5), (1, 2)),
        ):
            self.assertIn(field, controls)
            spec = controls[field]
            self.assertTrue(spec["require_present"])
            self.assertEqual(tuple(spec["options"]), values)
            self.assertEqual(spec["options_by_field_value"], {
                "field": "runM", "allowed_values": dict.fromkeys(modes, values),
            })

    def test_yuba_jdbqvl2_uses_status_all_and_warm_temp_casing(self):
        proto = const.SUPPORTED_PROTOCOLS[const.DEVICE_SUBTYPE_YUBA_JDBQVL2]
        self.assertTrue(proto["uses_status_all"])
        self.assertTrue(proto["status_all_only"])
        self.assertTrue(proto["pin_by_dev_sub_type"])
        self.assertIn("warmTempSet", proto["signature_keys"])
        self.assertIn("warmTempset", proto["signature_keys"])
        self.assertTrue(proto["set_url"].endswith("/ADevSetStatusInfoFV54BA1C"))
        self.assertEqual(proto["verification"], const.VERIFICATION_EXPERIMENTAL)
        # Official 0820 wire timer encoding (minutes<=60: //5; >60: //30+10; continuous: 0x23).
        self.assertEqual(
            const.YUBA_TIME_SET_OPTIONS,
            {
                3: "15分钟",
                6: "30分钟",
                12: "1小时",
                16: "3小时",
                22: "6小时",
                0x23: "连续",
            },
        )
        # Remembered companion fields from 48-field JDBQVL2 status_all dumps (#16 / #27).
        self.assertEqual(
            proto["run_mode_remembered_fields"][3],
            {"timeSet": "remVentilationTimeSet", "windVoSet": "remVentilationWindVoSet"},
        )
        self.assertEqual(
            proto["run_mode_remembered_fields"][4],
            {
                "timeSet": "remCoolDryTimeSet",
                "windDirectionSet": "remCoolDryWindDirec",
                "windKindSet": "remCoolDryWindKind",
            },
        )
        self.assertEqual(
            proto["run_mode_remembered_fields"][5],
            {
                "timeSet": "remHotDryTimeSet",
                "windDirectionSet": "remHotDryWindDirec",
                "windKindSet": "remHotDryWindKind",
            },
        )
        self.assertEqual(
            proto["run_mode_remembered_fields"][6],
            {"timeSet": "remNanoeTimeSet"},
        )
        self.assertEqual(
            proto["run_mode_linked_changes"],
            {
                6: {"windDirectionSet": 6, "windKindSet": 2},
            },
        )
        for key in ("windDirectionSet", "windKindSet", "windVoSet", "timeSet", "lightSet"):
            self.assertIn(key, proto["safe_control_keys"])
        self.assertIn("windVoSet", proto["control_bean_keys"])
        self.assertEqual(len(proto["control_bean_keys"]), 13)
        self.assertEqual(proto["control_params"]["windVoSet"], 255)
        # Shared YUBA / YUBA_54BA1C keep their existing 12-field beans untouched.
        for shared_subtype in (const.DEVICE_SUBTYPE_YUBA, const.DEVICE_SUBTYPE_YUBA_54BA1C):
            shared_proto = const.SUPPORTED_PROTOCOLS[shared_subtype]
            self.assertNotIn("windVoSet", shared_proto["control_bean_keys"])
            self.assertEqual(len(shared_proto["control_bean_keys"]), 12)
        # Live-verified runningMode values from 7 FV-JDBQVL2-W diagnostic dumps (#27).
        self.assertEqual(proto["standby_run_mode"], 0)
        self.assertEqual(proto["default_on_run_mode"], 3)
        self.assertNotIn("取暖", proto["option_to_run_mode"])
        for code, expected in (
            (0, "待机"),
            (3, "换气"),
            (4, "凉干燥"),
            (5, "热干燥"),
            (6, "纳诺怡"),
        ):
            self.assertEqual(proto["run_mode_to_option"][code], expected)
            self.assertEqual(proto["option_to_run_mode"][expected], code)
            allowed = proto["extra_selects"][0]["options_by_field_value"]["allowed_values"]
            self.assertIn(code, allowed)
        self.assertEqual(
            proto["extra_selects"][1]["options"],
            {0: "关闭", 1: "黄灯", 2: "白灯", 3: "夜灯"},
        )

    def test_device_token_formula_preserves_suffix_case(self):
        """Mixed-case suffixes (Fridge-42, Aircle-05-15) must not be uppercased."""
        mixed = "AABBCCDDEEFF_0100_Fridge-42"
        upper = "AABBCCDDEEFF_0100_FRIDGE-42"
        self.assertNotEqual(_expected_token(mixed), _expected_token(upper))


if __name__ == "__main__":
    unittest.main()
