"""Regression tests for community protocols, independent of HA."""
import unittest

from tests.test_account_data import _load_package_module

const = _load_package_module("const", "const.py")


def detect(category, subtype):
    return const.detect_device_subtype(f"AABBCCDDEEFF_{category}_01", {"devSubTypeId": subtype})


class CommunityTests(unittest.TestCase):

    def test_cabinet_ac_exact(self):
        name = "AirconCabinet-2022-01"
        self.assertEqual(detect("0900", name), const.DEVICE_SUBTYPE_AC_SPLIT_0900)
        self.assertNotEqual(detect("0900", name + "0"), const.DEVICE_SUBTYPE_AC_SPLIT_0900)
        self.assertNotEqual(detect("0100", name), const.DEVICE_SUBTYPE_AC_SPLIT_0900)

    def test_wall_ac(self):
        self.assertEqual(detect("0900", "AirconWH-2022-02"), const.DEVICE_SUBTYPE_AC_SPLIT_0900)
        self.assertNotEqual(detect("0100", "AirconWH-2022-02"), const.DEVICE_SUBTYPE_AC_SPLIT_0900)
        self.assertEqual(detect("0900", "AirconET"), const.DEVICE_SUBTYPE_AC_DUCTED_0900)

    def test_wh_scale(self):
        from custom_components.panasonic_smart_china.protocols import ac
        for raw, scale in ((23, 0), (46, 1), (128, None), (31, None)):
            self.assertEqual(ac.wh_temp_type({"setTemperature": raw}), scale)
        self.assertIsNone(ac.wh_temp_type({"setTemperature": 23, "tempType": 1}))
        self.assertNotEqual(detect("0900", "AirconWH-2022-020"), const.DEVICE_SUBTYPE_AC_SPLIT_0900)

    def test_54bdt1c_light_mode(self):
        for name in ("54BDT1C", "FV-54BDT1C"):
            cfg = const.SUPPORTED_PROTOCOLS[detect("0820", name)]
            selects = {s["suffix"]: s for s in cfg["extra_selects"]}
            self.assertEqual(set(selects), {"timer", "light_mode"})
            self.assertEqual(selects["light_mode"]["field"], "lightSet")
            self.assertEqual(selects["light_mode"]["options"], {
                0: "关闭", 1: "黄灯", 2: "白灯", 3: "夜灯",
            })
        tb30 = const.SUPPORTED_PROTOCOLS["YUBA_TB30KL1"]
        self.assertEqual([s["suffix"] for s in tb30["extra_selects"]], ["timer"])

    def test_tb30(self):
        for name in ("TB30KL1", "FV-TB30KL1"):
            self.assertEqual(detect("0820", name), "YUBA_TB30KL1")
        cfg = const.SUPPORTED_PROTOCOLS["YUBA_TB30KL1"]
        self.assertEqual(set(cfg["option_to_run_mode"].values()), {0, 4, 6, 8, 10})
        self.assertEqual(cfg["lights"][0].on_value, 2)
        self.assertEqual(cfg["run_mode_time_fields"][6], "remAirHighTimeSet")
        self.assertNotEqual(detect("0820", "RB20VD1"), "YUBA_TB30KL1")

    def test_fridge11(self):
        self.assertEqual(detect("0100", "Fridge-11"), "FRIDGE_11")
        self.assertEqual(detect("0100", "Fridge-110"), "FRIDGE_0100")
        self.assertEqual(detect("0100", "Fridge-42"), "FRIDGE_0100")
        cfg = const.SUPPORTED_PROTOCOLS["FRIDGE_11"]
        self.assertEqual([(n.min_value, n.max_value) for n in cfg["declarative_numbers"]],
                         [(1, 7), (-25, -17), (-18, 5)])
        self.assertTrue({"quickicing", "icingStop", "vacation"} <=
                        {s.key for s in cfg["declarative_switches"]})

    def test_ice_and_vacation_interlocks(self):
        from custom_components.panasonic_smart_china.protocols import fridge
        status = dict(quickicing=0, icingStop=1, icingDeice=0, iceDetection=0, vacation=0,
                      PCTempSet=3, FCTempSet=-20, SCB1TempSet=0, quickFreeze=0)
        status = {**dict.fromkeys(fridge.FRIDGE_PROTOCOLS["FRIDGE_11"]["control_bean_keys"], 0), **status}
        check = fridge.fridge11_changes
        self.assertEqual(check(status, {"quickicing": 1})["icingStop"], 0)
        for state, command in [({"vacation": 1}, {"PCTempSet": 4}),
                               ({"iceDetection": 1}, {"quickicing": 1}),
                               ({}, {"FCTempSet": -10}), ({"icingDeice": 1}, {"icingStop": 1})]:
            with self.assertRaises(ValueError):
                check({**status, **state}, command)

    def test_laundry_status_and_settings(self):
        from custom_components.panasonic_smart_china.protocols import laundry
        cfg = const.SUPPORTED_PROTOCOLS["WASHER_0600"]
        self.assertTrue({"washTime", "spinTime", "rinseTime"} <=
                        {n.key for n in cfg["declarative_numbers"]})
        self.assertTrue({"waterLevel", "temperature", "spinSpeed", "dryType"} <=
                        {s["field"] for s in cfg["extra_selects"]})
        data = dict(gateStatus=0, filterCleanReminder=1, waterFullReminder=1)
        laundry.normalize_status(data)
        self.assertEqual((data["doorStatus"], data["filterCleanRemind"], data["waterBoxFull"]), (1, 1, 1))
        for raw in (255, "255", None, 4):
            data = {"gateStatus": raw}
            laundry.normalize_status(data)
            self.assertNotIn("doorStatus", data)
        data = {"gateStatus": 0, "doorStatus": 0}
        laundry.normalize_status(data)
        self.assertEqual(data["doorStatus"], 0)

    def test_fridge16_isolation(self):
        from custom_components.panasonic_smart_china.protocols import fridge
        shared = fridge.FRIDGE_PROTOCOLS["FRIDGE_0100"]
        self.assertIn("SCS1TempSet", {n.key for n in shared["declarative_numbers"]})
        self.assertNotIn("WCModeCur", {s["field"] for s in shared["extra_selects"]})
        for proto in (shared, fridge.FRIDGE_PROTOCOLS["FRIDGE_11"]):
            self.assertIn("SCS1TempCur", {s.key for s in proto["declarative_sensors"]})
            self.assertIsNone(next(s for s in proto["declarative_binary_sensors"]
                                   if s.key == "waterLack").translation_key)
        profile = fridge.FRIDGE_16
        self.assertEqual({n.key: n.unique_suffix for n in profile["declarative_numbers"]}, {
            "PCTempSet": "pc_temp_set", "FCTempSet": "fc_temp_set",
            "SCB1TempSet": "scb1_temp_set", "SCB2TempSet": "scb2_temp_set",
        })
        self.assertEqual(profile["extra_selects"][0]["options"], {0: "蔬果保鲜", 1: "红酒珍藏"})
        self.assertEqual(len(profile["control_bean_keys"]), 24)
        self.assertNotIn("SCB2TempCur", profile["control_bean_keys"])

    def test_fridge16_guard(self):
        from custom_components.panasonic_smart_china.protocols import fridge
        status = dict(PCTempSet=4, FCTempSet=-22, SCB1TempSet=-20, SCB2TempSet=-21,
                      SCB1ModeCur=0, SCB2ModeCur=0, WCModeCur=0, waterLack=0)
        check = fridge.fridge16_changes
        self.assertEqual(check(status, {"SCB2TempSet": -22}), {"SCB2TempSet": -22})
        self.assertEqual(check(status, {"WCModeCur": 1}), {"WCModeCur": 1})
        self.assertEqual(check(status, {"FCTempSet": -19}),
                         {"FCTempSet": -19, "SCB1TempSet": -19, "SCB2TempSet": -19})
        for patch, change in [({"SCB2ModeCur": 1}, {"SCB2TempSet": 0}),
                              ({"SCB2ModeCur": None}, {"SCB2TempSet": 0}),
                              ({"FCTempSet": 255}, {"SCB2TempSet": 1}),
                              ({}, {"SCB1TempSet": -23}), ({}, {"SCB2TempSet": 8}),
                              ({}, {"WCModeCur": 2}), ({"WCModeCur": 255}, {"WCModeCur": 1}),
                              ({"waterLack": 1}, {"smartHumi": 1})]:
            with self.subTest(patch=patch, change=change), self.assertRaises(ValueError):
                check({**status, **patch}, change)

    def test_laundry_guard(self):
        from custom_components.panasonic_smart_china.protocols import laundry
        status = dict(remoteStatus=1, runingStage=1, runingStatus=0, program=1,
                      waterLevel=2, rinseTime=2, washTime=15, rinseCycleOrg=1)
        check = laundry.setting_changes
        self.assertEqual(check("WASHER_0600", status, {"waterLevel": 4}),
                         {"waterLevel": 4, "waterLevelSwitch": 1})
        self.assertEqual(check("WASHER_0600", status, {"rinseTime": 3}), {"rinseTime": 3})
        for state, change in [({"remoteStatus": 0}, {"waterLevel": 1}),
                              ({"runingStage": 2}, {"washTime": 30}),
                              ({}, {"waterLevel": 3}), ({}, {"washTime": 22}),
                              ({}, {"rinseTime": 0}), ({}, {"spinTime": 5})]:
            with self.assertRaises(ValueError):
                check("WASHER_0600", {**status, **state}, change)

    def test_preset(self):
        from custom_components.panasonic_smart_china.protocols import ac
        status = dict(runMode=66, runStatus=48, tempType=1, windSet=65, elecHeatEx=1,
                      setTemperature=44, portraitWindSet=70, leftType=1, orientationWindSet=64)
        build = ac.preset_changes
        self.assertEqual(build(status, dict(hvac_mode="heat", temperature=22.5, fan_mode="60%",
                                            horizontal="偏左", vertical="方向2", elec_heat=True)),
                         dict(buzzer=65, runStatus=48, runMode=67, setTemperature=45, windSet=52,
                              orientationWindSet=108, portraitWindSet=68, elecHeat=1))
        self.assertEqual(build({**status, "tempType": 0}, {"temperature": 24}),
                         {"buzzer": 65, "setTemperature": 24})
        for opts in ({}, {"temperature": 20.5}, {"temperature": 34}, {"hvac_mode": "bad"},
                     {"elec_heat": True}, {"horizontal": "bad"}, {"hvac_mode": "off", "temperature": 20}):
            with self.assertRaises(ValueError):
                build({**status, "tempType": 0}, opts)
        self.assertNotIn("elecHeat", build(status, {"hvac_mode": "heat"}))
        self.assertEqual(build({**status, "runMode": 67, "elecHeat": 1}, {"hvac_mode": "cool"})["elecHeat"], 0)

class DeviceWriteTests(unittest.IsolatedAsyncioTestCase):

    async def test_parallel_nested_and_failed_writes(self):
        import asyncio
        from custom_components.panasonic_smart_china.write_guard import serialized
        log = []

        class Device:
            @serialized
            async def write(self, key):
                log.append(key)
                await asyncio.sleep(0)
                if key == "first":
                    await self.write("nested")
                if key == "fail":
                    raise ValueError
                log.append(key)

        device = Device()
        async with asyncio.timeout(2):
            await asyncio.gather(device.write("first"), device.write("next"))
            with self.assertRaises(ValueError):
                await device.write("fail")
            await device.write("last")
        self.assertEqual(log, ["first", "nested", "nested", "first", "next", "next", "fail", "last", "last"])
