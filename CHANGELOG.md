# Changelog

## 2.2.3

- **浴霸 #60**：FV-54BDT1C 恢复「照明模式」选择（关闭、黄灯、白灯、夜灯），黄灯和夜灯下照明开关也显示开启。普通开灯默认白灯。感谢 @jiach3n 提供四档面板回读值，HA 下发效果待实机复测。

升级后请重启 Home Assistant。如遇回归可通过 HACS 回退至 v2.2.2。

## 2.2.2

- **浴霸 #60**：FV-54BDT1C 新增独立协议，nanoeX（除菌）启动时同时下发自动风向、扩散风和设备记忆定时。TB30KL1 不增加除菌选项。感谢 @jiach3n 的实机对照。
- **柜机 #59**：AirconCabinet-2022-01 改用分体机控制协议，根据有效设温原值识别整数或半度档。倍率无法确认时阻止写入。请升级后核对开关、模式和设温。
- **VRF #57**：仅 AirconVRF-2022-01 的回风传感器和空调当前温度采用整度，设定温度仍按半度换算。历史记录不会重算。
- **分体空调 #36**：柔湿制冷会开机、切到制冷并关闭冲突功能，保留有效的当前设温；支持垂直导风的设备在 climate 实体提供扫风选项。空间净化关闭时是否应联动关机仍需实机对照，未加入自动关机。

升级后请重启 Home Assistant。以上适配仍需对应机型复测；如遇回归可通过 HACS 回退至 v2.2.1。

## 2.2.1

- **冰箱（#56）**：感谢 @wangzhen16988 的实机资料和代码。为 Fridge-16 单独适配左右变温室、智能控湿缺水提示和蔬果保鲜/红酒珍藏选择。保留实际温度与设定温度的区别。其他冰箱不套用此映射。
- **风管机（#57）**：AirconARC-01-01 跳过异常回风原值 125，当前温度可回退至其他有效来源。不会改写历史数据，不改变设温和 VRF 倍率。
- **浴霸（#27）**：FV-JDBQVL2-W 新增换气风量与干燥风种选项，仅在对应模式下可调。风量暂标为档位 0/1，强弱对应关系和固定风向待确认。

**升级注意**：Fridge-16 原有 `scs1_temp_set`、`scs1_temp_cur`、`scs2_temp_cur` 等小变温室实体可能不可用，不会自动改控大变温室。请检查自动化并重新选择对应实体，右侧设温使用新实体 `scb2_temp_set`。调整冷冻室设温时，处于普通调温模式的左右变温室若低于新下限，会随之调高。新控制请先手动验证，再用于自动化。

## 2.2.0

- **洗烘（Refs #19）**：兼容机门、滤网与水箱字段，补充预约、实际水温、加漂洗、护理和投放等状态。为 `0600/32`、`0610/29` 增加按设备字段显示的参数设置，要求远程控制已开启且处于初期设定。漂洗次数写入 `rinseTime`，不覆写阶段开关。双筒 `0600/40` 仍为只读。
- **分体空调**：识别 `AirconWH-2022-02`，增加 `panasonic_smart_china.apply_preset` 和可选遥控器卡片。指定非关机模式会开机；仅制热运行允许开启电辅热，不自动开启。AirconWH 不开放未确认的周定时、睡眠和增强模式。
- **冰箱**：`Fridge-11` 专用温区限制、假日与制冰互锁，按设备和会话隔离路由 Cookie，不修改其他冰箱的温区范围。
- **浴霸**：实验支持 `FV-TB30KL1` 运行模式、照明和定时。该型号与 JDBQVL2 的模式编码不同。
- **可靠性**：同设备命令串行处理，抑制写入期间的旧轮询结果，避免历史启动参数覆盖新快照。
- 本集成存量实体 ID 保持不变。从独立洗烘项目迁入须重新核对自动化。新协议已参考官方页面或社区资料，未在本版本逐机实测，升级前请备份并检查自动化。

## 2.1.14

- **AirconCommon 分体空调（Refs #36）**：强智冷和强智暖根据开机状态与冷暖模式分别显示。关闭未激活的开关不会取消另一模式，重复操作不再重复下发。
- **操作变化**：开启强智冷或强智暖可直接开机并切换对应模式，请检查已有自动化。待机时先开机，确认后才发送增强指令；若未确认则停止，空调仍可能已开机。不会主动写入设定温度或电辅热。目标机型的启动与切换效果待实机确认。

## 2.1.13

- **风暖浴霸 FV-JDBQVL2-W（Refs #27）**：启动换气时沿用设备记忆的定时和风量，不再强制设置风向、风种。记忆风量缺失或异常时不修改风量。
- 新增换气指令回归测试。该型号仍为实验性适配，换气能否启动并保持运行待实机验证。

## 2.1.12

- **分体空调（`0900` / `AirconCommon`，PR #51，Refs #36）**：新增睡眠开关、实验性强智暖开关、周定时日历和定时总开关；可在集成选项中配置外部温度传感器，供云端当前温度无效时回退，回风温度实体仍只显示设备数据。
- 周定时为实验功能，写入会提交整个周计划；请避免同时使用松下 App 与 HA 编辑，先核对原计划并实机验证。HA 日历事件标题使用 `ON` 或 `OFF`，持续时间设为 1 分钟，每周重复；创建前须打开定时总开关。强智暖仅在开机且制热时可用；睡眠、强智暖及定时均尚需设备实测。
- **维护（PR #50）**：修正协议说明和注释，不改变运行逻辑。

## 2.1.11

- **实体隔离（PR #48）**：限制新风传感器及风扇、假日开关的发现范围，避免在不相关家电中暴露新风实体或属性，并增加回归测试。既有实体注册表中的残留实体不会自动删除。
- **浴霸（`0820` / `YUBA_JDBQVL2`，PR #47，Refs #27）**：换气模式使用包含 `windVoSet=0` 的机型专属 13 字段写入参数；其他浴霸型号仍保留原有参数。该改动仍需实机验证换气及其他模式、照明是否正常，协议继续标记为 `experimental`。

## 2.1.10

- **浴霸（`0820` / `YUBA_JDBQVL2`，PR #45，Refs #27）**：
  - 基于 `v2.1.9` 实机调试日志与 7 份 `FV-JDBQVL2-W` 设备级诊断包及官方 `0820/54BA1C` 控制页 `menuPage.js`（`case 6`）：`凉干燥`（`4`）/ `热干燥`（`5`）在不带 `windVoSet`、但带上非 `255` 的 `windDirectionSet=6` 与 `windKindSet=1` 时已可正常工作，而 `换气`（`3`）/ `纳诺怡`（`6`）因 `statusAll` 无对应 `rem*WindDirec` / `rem*WindKind` 导致下发 `255/255` 后被设备忽略并回退。
  - 为 `YUBA_JDBQVL2` 新增 `YUBA_JDBQVL2_RUN_MODE_LINKED_CHANGES`，下发 `换气`（`3`）时补充 `windDirectionSet=6, windKindSet=1`，下发 `纳诺怡`（`6`）时补充 `windDirectionSet=6, windKindSet=2`（同时保留 `remVentilationTimeSet` / `remNanoeTimeSet` 记忆定时回填）。
  - 继续保留已验证的 12 字段 `FV54BA1C` 写 bean（暂不引入未经实测的 `windVoSet`），`YUBA_JDBQVL2` 仍保持 `experimental` 标记；未改动 `domain` 或既有实体 `unique_id`。

## 2.1.9

- **浴霸（`0820` / `YUBA_JDBQVL2`，PR #43，Refs #27）**：
  - 基于 `FV-JDBQVL2-W` 实机 7 份设备级诊断包（开黄灯/开白灯/开夜灯/换气/凉干燥/热干燥/纳诺怡），修复 `YUBA_JDBQVL2` 的 `runningMode` 线协议枚举（由误用的 `RB20VL1`/`54BA1C` 码 `37/38/40/42` 改为实测值：`0`=待机、`3`=换气、`4`=凉干燥、`5`=热干燥、`6`=纳诺怡），新增「纳诺怡」模式；`default_on_run_mode` 同步改为 `3`（换气），未实测的「取暖 / 全暖（宝宝模式）」暂从可写选项移除以免猜测 `1`/`2`。
  - 将 `YUBA_JDBQVL2_MODE_ALLOWED_TIME_SETS` 与 `YUBA_JDBQVL2_RUN_MODE_REMEMBERED_FIELDS` 重建为 `3/4/5/6` 键位（补充 `6: remNanoeTimeSet`）。`windVoSet` 暂未加入共享的 12 字段 `FV54BA1C` 写 bean，待实机验证确认。
  - 新增仅针对 `YUBA_JDBQVL2` 的「照明模式」`select` 实体（`panasonic_{device_id}_light_mode`，映射实测 `lightSet`：`0`=关闭、`1`=黄灯、`2`=白灯、`3`=夜灯），既有 `light` 实体 `unique_id` 与 `domain` 保持不变。
  - `YUBA_JDBQVL2` 仍保持 `experimental` 标记，待实机确认写入 `runningMode=3/4/5/6` 与 `lightSet=2/3` 生效。

## 2.1.8

- **浴霸（`0820` / `YUBA_JDBQVL2`，PR #41，Refs #27）**：
  - 修复 `FV-JDBQVL2` / `FV-JDBQVL2-W` 通过物理墙控面板开灯后，HA 灯光实体变为 `unavailable`（必须物理关灯才能恢复）的问题：仅针对 `YUBA_JDBQVL2`，在 `light.py` 中将 `lightSet == 0` 解析为关闭、`1..254` 解析为开启（兼容双色温/夜灯/面板开灯上报如 `2` 等非 `1` 状态值），保留 `255` 占位符及缺失/异常值返回 `unavailable`；`LD6C` 与其他 `YUBA` 机型仍保持严格的 `0`/`1` 判定，下发开/关灯仍发送 `1`/`0`。
  - `YUBA_JDBQVL2` 模式切换与物理面板状态码映射未改动，仍保持 `experimental` 标记，待补充非待机运行中与面板开灯时的设备级诊断包实测值后再跟进。
  - 未改动 `domain`、既有实体 `unique_id` 或 `protocols/` 模块。

## 2.1.7

- **浴霸（`0820` / `YUBA` & `YUBA_JDBQVL2`，PR #39，Refs #27、#28）**：
  - 对照松下官方 `0820/RB20VL1`（`sendTime()`）与 `0820/54BA1C`（`setTime()` / `common.js`）控制页脚本及实机日志，修复 `YUBA_TIME_SET_OPTIONS` 与 `YUBA_MODE_ALLOWED_TIME_SETS` 的 `timeSet` 线协议编码（`<= 60 分钟` 按 `分钟 // 5`，如 `15→3`、`30→6`、`60→12`；`> 60 分钟` 按 `分钟 // 30 + 10`，如 `180→16`、`360→22`；连续为 `0x23`/`35`），修复定时选项无法正确显示和下发的问题。
  - 为 `YUBA_JDBQVL2` 新增 `run_mode_remembered_fields`（基于 #16 实机 48 字段 `status_all` 转储：`remWarm*`、`remVentilationTimeSet`、`remCoolDry*`、`remHotDry*`），并在 `coordinator.py` 切换模式时自动回填各模式记忆的 `timeSet` / `windDirectionSet` / `windKindSet`（跳过缺失、`255` 及 `timeSet=0`），将 `windDirectionSet` / `windKindSet` 纳入 `YUBA_JDBQVL2_SAFE_CONTROL_KEYS`，避免带 `timeSet=255` 下发被设备忽略。
  - 扩充 `YUBA_JDBQVL2_RUN_MODE_TO_OPTION` 与 `YUBA_JDBQVL2_MODE_ALLOWED_TIME_SETS`，覆盖物理面板 `0x15`–`0x1B`、弱档 `0x27`/`0x29`/`0x2B` 与服务端 `0x30`/`0x35`–`0x3B` 状态码；`sensor.py` 剩余时间传感器同步将 `0x30` 视为待机。
  - `YUBA_JDBQVL2` 仍保持 `experimental` 标记待实机验证模式切换、定时下发与物理面板状态同步；未改动 `domain` 或既有实体 `unique_id`。

## 2.1.6

- **空调（`0900` / `AC_SPLIT_0900` AirconCommon，PR #37，Refs #36）**：
  - 对照松下官方 `0900/AirconCommon` 控制页脚本（`chunk-695cf560` / `chunk-3a97704b` / `chunk-213f6320` / `app.js`）：`tempType == 1` 时 `setTemperature` 按 `0.5°C` 编码（倍率 `2`，步进 `0.5`），`tempType == 0` 时按 `1°C` 整数编码（倍率 `1`，步进 `1`）。
  - `ClimateSpec` 新增可选的 `temp_scale_field`、`temp_scale_by_value`、`temp_step_by_value`，并在 `climate.py` 中动态计算目标温度读写倍率与步进（缺失或未知 `tempType` 继续回退 `0.5°C` 兼容既有机型），修复 `CS-CA50K410N`（`AirconCommon-2024-01`，`tempType=0`）设定温度被误乘 2 / 目标温度 `30` 被误除 2 过滤的问题。
  - 在 `climate.py` 的 `current_temperature` 与 `AC_SPLIT_SENSORS` 的 `inhaleTemperature` 中补充过滤 `128`（`0x80`；`AC_SPLIT_SENSORS` 同步过滤 `127`）占位值，修复回风温度 / 当前温度误显示为 `64.0℃` 的问题；实机效果待确认，未改动 `domain` 或 `unique_id`。

## 2.1.5

- **空调 / 风管机（`0900`，PR #34，Refs #23）**：
  - 对照松下官方 `0900/AirconET` 控制页脚本（`js/index.js` 在 `RUN_MODE.DRY` 下隐藏 `setTemperature < 32` 或 `> 60` 的非数值预设；`js/airconSetting.js` 仅展示 `setTemperature * 0.5 <= 30`）：`climate.py` 的 `target_temperature` 新增 `[min_temp, max_temp]` 范围过滤，超出时返回 `None`。
  - 修复除湿 / 送风（纳诺怡）模式下因设备上报占位值（如 `setTemperature=192` / `0xC0`）导致目标温度误显示为 `96.0℃` 的问题；未改动任何 `domain`、`unique_id` 或写入逻辑，实机确认后关闭 #23。

## 2.1.4

- **风管机（`0900` / `AC_DUCTED_0900`，PR #32，Refs #23）**：
  - 对照松下官方 `0900/AirconET` 控制页脚本（`constants.js`：`RUN_MODE.FAN = 0x06`、`RUN_MODE_STR[6] = "nanoe"`，`common_contents.js` 纳诺怡模式菜单项写 `runMode=6`）：在 `AC_DUCTED_HVAC_TO_WIRE` 中补充独立的「纳诺怡」模式 `runMode=6`（映射为 HA `fan_only`）。
  - 修复官方 App 直接开启纳诺怡模式后，HA 空调实体因未知线协议值回退默认值而误显示「制冷」的问题；HA 的 HVAC 模式选项现在包含 `fan only`，选择后下发 `runStatus=1, runMode=6`（均为既有安全 RMW 键，未新增写端点）。
  - 未改动任何 `unique_id` / `domain`，实体数量不变；HA 侧写入 `runMode=6` 的实际效果仍待实机确认。

## 2.1.3

- **双筒洗烘一体机（`0600` / `40`，PR #26，感谢 `@hzjry123`）**：
  - 新增 `protocols/double_laundry.py`，支持松下 `NA-G3D57` 等 `0600/40` 双筒洗烘机的上/下筒只读状态读取（精确匹配品类 `0600` 且 `devSubTypeId == "40"`，内存升级不改写原配置条目）。
  - 依次读取 `WDevGetStatusDouble`（故障码）与 `WDevGetStatusInfoDouble`（`statusList[0]` 上筒 / `[1]` 下筒），轮询失败时清空缓存防止误报“已完成”；诊断页实时探测不触发重新登录。
- **风暖浴霸 `FV-JDBQVL2` / `FV-JDBQVL2-W`（`0820` / `JDBQVL2`，PR #29，Refs #27）**：
  - 修复 `v2.1.1` 引入的轮询缺陷：为 `YUBA_JDBQVL2` 新增 `status_all_only: True`，在 `coordinator.py` 中跳过对设备列表接口 `UsrGetBindDevInfo` 的错误单设备请求（避免报 `4099 缺少必须的属性` 丢弃全部状态），改为直接读取 `status_all` 全量归一化字段并按 `status_all_field_map` 映射 `runningMode` → `runM`；同步修复 `diagnostics.py` 实时探测逻辑。
  - `YUBA_JDBQVL2` 仍保持 `experimental`，待补充账号级诊断包中的完整 48 个字段与实机写入测试后再适配扩展控制项。
- **风暖浴霸 `FV-RB20VD1`（`0820` / `RB20VD1`，PR #30，Refs #28）**：
  - 在 `NON_ERV_PREFIX_MAP` 与 `YUBA` 的 `dev_sub_type_prefixes` 中登记 `RB20VD1` / `FV-RB20VD1`，并为 `YUBA` 开启 `pin_by_dev_sub_type`，使存量被兜底归类为 `YUBA_54BA1C` 的设备升级后自动迁移回 `YUBA`。
  - 对照官方 `0820/RB20VL1` 控制页脚本（`js/index.js`），新增 `YUBA_RUN_MODE_TIME_FIELDS`，在 `coordinator.py` 切换运行模式时自动回填当前记忆定时字段（`remWarmTimeSet` / `remAirHighTimeSet` / `remCoolHighTimeSet` / `remHotHighTimeSet`，非 `255` 时）。（`YUBA_TIME_SET_OPTIONS` 编码暂保持不变，待实机确认定时档位。）

## 2.1.2

- **风管机（`0900` / `AC_DUCTED_0900`，PR #24，Refs #23）**：
  - 对照松下官方 `0900/AirconET` 控制页脚本（`js/common/constants.js`、`js/common/common_contents.js`、`js/modeSetting.js`）：`DEV_TYPE_02`（`devType=1`：`4749–4755`、`6788–6792`）与 `DEV_TYPE_04`（`devType=3`：`6795`）无选配 `W-nanoeX` 模块开关，即使 `nanoeModule === 0` 也始终开放纳诺怡控制。
  - `DeclarativeSwitchSpec` 新增可选的 `capability_exempt_suffixes` 字段，为 `AC_DUCTED_SWITCHES` 的纳诺怡开关配置官方内置机型后缀集合 `AC_DUCTED_BUILTIN_NANOE_SUFFIXES`，并在 `switch.py` 中对匹配后缀跳过 `capability_key` 校验（修复 `CU-E12B09` `_0900_6789`、`CU-E27B09` `_0900_6792` 等机型在 `nanoeModule` 为 `0` 或缺失时纳诺怡实体不可用的问题）。
  - `DEV_TYPE_01` / `DEV_TYPE_03`（如 `6845`）继续保留 `nanoeModule` 能力校验，避免给未选配模块的机型误建开关。

## 2.1.1

- **洗衣机 / 烘干机（`0600` / `0610`，PR #20，Refs #19）**：
  - 对照松下官方 `0600/42` 控制页脚本，`LAUNDRY_COMMON_SENSORS` 中的 `timeRemaining` 补充 `runingTimeResidual` 作为首选回退键（修复运行中未生成剩余时间实体的问题）。
  - 新增 `WASH_TEMP_MAP`（`0=冷水, 1=30℃, 2=40℃, 3=50℃, 4=60℃, 6=70℃, 7=80℃, 8=90℃, 9=95℃, 10=100℃`），并将 `temperature` 传感器调整为枚举文本显示（移除 `device_class="temperature"` 与 `unit="°C"`，与 `dryTemp` 一致），修复设定 `40℃`/`60℃` 误显示为 `2°C`/`4°C` 的问题。
- **风暖浴霸（`0820`，PR #21，Refs #16）**：
  - 基于实机诊断包新增 `YUBA_JDBQVL2` 协议（通过 `devSubTypeId` 前缀 `JDBQVL2` / `FV-JDBQVL2` 自动固定，存量误识别为 `CABINET` 的设备在升级后首次轮询自动迁移）。
  - 读取方式使用 `uses_status_all=True`（`UsrGetBindDevInfo` 的完整 48 字段 `status_all`），补全 `warmTempSet` 大写签名并放行 `light.py` 创建照明 `light` 实体；写端点沿用 `ADevSetStatusInfoFV54BA1C` 单字段 `lightSet` 控制（标记为 `experimental`，待实机验证写入效果）。

## 2.1.0

- **集成内一键诊断（面向普通用户）**：
  - 新增 `diagnostics.py`，Home Assistant 原生「下载诊断信息」按钮（集成详情页与单台设备详情页均可用）现在会直接生成脱敏诊断包，普通用户**不再需要安装 Python 或运行命令行脚本**。
  - 集成级诊断包包含：账号元数据（手机号、密码、SSID、usrId、familyId、token 与真实 MAC 全部脱敏/哈希）、云端全量绑定设备清单（含未勾选、未适配品类的新家电）、每台设备的只读状态端点实时探测（8 秒超时、绝不发写指令）与松下官方 Web 控制页可达性探测。
  - 设备级诊断包包含：当前协议与验证状态、读/写端点与身份位置、脱敏后的原始状态字段、上次轮询/控制结果与错误摘要、官方控制页探测结果。
  - 每台设备（含未适配品类）在设备页「诊断」卡片中自动显示两个 `EntityCategory.DIAGNOSTIC` 传感器：「协议与适配状态」（如 `YUBA（协议已验证·待实机确认）`、`暂未适配（品类 0200）`）与「通信诊断」（`正常` / `轮询异常：…` / `控制异常：…`），普通用户无需查看日志即可定位问题。
  - 协调器新增轻量遥测（最近一次成功轮询/控制时间与错误摘要），正常 30 秒轮询无额外云端请求开销。
- 本地纯 Python 回归测试新增 `tests/test_diagnostics.py`（脱敏断言：导出内容绝不包含手机号、密码、SSID、token 与真实 MAC；设备 ID 以 `<mac:摘要>_品类_后缀` 形式保留排查信息）。

## 2.0.0

- **项目更名与全品类升级**：仓库与集成名称由 `Panasonic Smart China ERV`（`dkong5ssss/panasonic_smart_china_erv`）正式升级为 **`Panasonic Smart China`（`dkong5ssss/panasonic_smart_china`）**，面向中国大陆区「松下智能家电」App 全品类设备。
  - **存量用户零破坏升级**：集成 `domain`（`panasonic_smart_china`）、账号级条目与全部既有新风实体的 `unique_id` 保持不变，通过 HACS 直接更新即可，无需删除重配。
- **全品类模块化架构重构**：
  - 将原单文件 `const.py` / `erv.py` 拆分为纯标准库分品类协议包 `protocols/`（`base.py`、`erv.py`、`yuba.py`、`purifier.py`、`humidifier.py`、`ac.py`、`fridge.py`、`laundry.py`）与通用多品类协调器 `coordinator.py`（保留 `erv.py` 向后兼容导出）。
  - 实现按 `category（deviceId 中段）→ devSubTypeId 前缀 → statusAll 签名` 三级识别，彻底防止跨品类误判（如 `0820` 浴霸与 `0830`/`0840` 共用 `Aircle-*` 前缀）。
  - 暂未适配的品类在配置流中标注「暂未适配/仅诊断」并默认不勾选，不再错误回落到 `SmallERV` 或创建假风扇实体。
  - 正式启用 `climate` 平台（移除旧版弃用告警），并新增 `humidifier`、`number`、`binary_sensor`、`button` 平台，共覆盖 10 个 HA 实体平台。
- **新增与扩展全品类协议支持（覆盖 10 个松下云端品类代号）**：
  - **新风 / ERV（`0800` / `0850`）**：合入 `smallErvSec`（FV-25ZM2C，PR #15，感谢 `@rex-zsd`）及按 `devSubTypeId` 固定协议机制；新增 `LD5C-X`（FY-15/25/35ZDP1CX，读 `ADevGetStatusInfoLD5CX`、写 `ADevSetStatusInfoLD5C`，含严寒模式）。
  - **风暖浴霸（`0820`，Refs #16）**：新增 `YUBA`（FV-RB20VL1 / FV-JDBQVL2 等，支持照明 `light` 单字段控制、运行模式 `select`、按模式限定的定时 `select`、故障 F 码与定时剩余时间 `sensor`）与 `YUBA_54BA1C`（FV-54BA1C，含 24h 换气、除菌、一键智能等模式）。
  - **空气净化器与气候站（`0810` / `0830`）**：新增 `PXP60C`（F-PXP60C / F-63C8PX）与 `VXR110C`（F-VXR110C / F-113C8VX，含加湿、PM2.5、室内湿度、纳诺怡反转逻辑与 4 档风量），以及实验性 `0830`（`NeedsAP`）。
  - **加湿器（`0840`）**：新增 `HUMIDIFIER_0840`（FE-Z16C，支持 `humidifier` 目标湿度 40–80%、档位 `select`、儿童锁/除菌/灯光 `switch` 及湿度/水位/滤网 `sensor`）。
  - **空调 / 风管机 / 分体空调（`0900`）**：新增风管机 `AC_DUCTED_0900`（CZ-RD501DW2 等，`ACDev*InfoAW`）与 2024 分体机 `AC_SPLIT_0900`（`AirconCommon`，`ACDevSetStatusNewProtocol`，ASCII 枚举码、反转 `runStatus`、扫风/场景与辅助开关/传感器）。
  - **冰箱（`0100`）**：新增 `FRIDGE_0100`（W472 / Fridge-42 / 43 / 55 / NR-W461BF-TC，`FDevGetStatusInfo` / `FDevSetStatusInfo`，支持温区温度 `sensor` 与 `number`、变温室保鲜档位 `select`、快捷模式 `switch` 与门磁/报警 `binary_sensor`）。
  - **洗衣机 / 烘护干衣机 / 智能投放旋钮（`0600` / `0610` / `0630`）**：新增 `WASHER_0600`、`DRYER_0610`（`WDevGetStatusInfoBD158` / `WDevSetStatusInfoCommon` 完整快照下发）与 `KNOB_0630`（`WDevGetKnobStatus` / `WDevSetKnobStatus`）。
- **全品类诊断工具与文档升级**：`tools/probe_endpoints.py` 升级为默认扫描账号下全部品类设备（含按品类自动选择 GET 端点、顶层/嵌套身份适配与官方 Web 控制页可达性探测，全程脱敏）；重写 `README.md`、`info.md`、中英文翻译、Issue 模板并新增 `CONTRIBUTING.md`。

## 1.11.0

- **修正 CABINET 柜机运行模式表（issue #13，感谢 @harrygreenlxgzx-lgtm）**：按官方 `0800/CABINET-01` / `CABINET-02` 控制页，可写模式收敛为 **0 热交换 / 2 内循环 / 4 自动ECO / 6 静音**。
  - `1 外循环` 在两个官方读取数组里都是空位，协议不存在，已从读写表移除；
  - `3 睡眠` 只保留在读取映射中用于状态显示（面板/遥控设过仍能显示），不再作为 HA 可写 preset；
  - 新增 `6 静音`，切到静音时联动 `airVolume=1`（报告人在 FY-70ZR1C 实测通过；FY-50ZR1C 官方 UI 显示 2 档，暂统一 1 档，后续按反馈再按 `devSubTypeId` 分表）。
- README 柜机模式说明同步修正；新增回归测试覆盖模式映射、睡眠只读和静音联动。
- 其他协议（ERV-01 / LD5C / LD6C / MidERV / DCERV / NEWDCERV / SmallERV）不受影响。

## 1.10.0

- **新增 ERV 协议（`devSubTypeId` 形如 `ERV-01`，FV-09ZVDH1C 等，issue #8）**。此前这类设备被签名打分误判为 CABINET：状态能读，但 SET 发到 `ADevSetStatusInfoFloorPlacedERV`，云端回 todoId、设备不执行。现在按松下官方 Web 控制页 `0800/ERV-01` 的协议：SET 走 `ADevSetStatusInfoERV`，身份字段放顶层、带 xtoken，每次发送完整 `setData`（255 保持、定时时分 127 保持），只改目标字段；运行模式 0 热交换 / 2 内循环 / 3 睡眠 / 4 自动ECO（无外循环），切睡眠时同时发 `airVolume=1`。
- **ERV 睡眠模式的风量**：睡眠锁定最低风量。睡眠中调风量时，自动退出睡眠、回到进睡眠之前的模式（没有记录就用热交换）并设成目标风量，一次完成；从睡眠切回其他模式时恢复进睡眠之前的风量（和官方页面一致）。
- **已被误判成 CABINET 的旧条目自动迁移**：ERV 的 `statusAll` 字段表比 CABINET 多几项 ERV-01 独有字段，第一次轮询就会胜出并写回配置，不用删掉集成重加。ERV 协议只对 `devSubTypeId` 以 `ERV` 开头的设备参与探测，真正的柜机不会被移到 ERV 端点。
- 探测时 `statusAll` 按被探测协议自己的字段表映射（原来用的是当前协议的表），候选协议胜出的那一次轮询数据就完整。
- **修复 CABINET 柜机控制完全不生效（issue #10，FY-70ZR1C 等）**：按官方 `0800/CABINET` 页面和 HAR 抓包补齐两个云端校验点——SET 必须带与设备 `devSubTypeId` 匹配的 `Referer`（`CABINET-01`/`CABINET-02` 页面），且 `params` 必须是完整 23 字段 bean（旧 7 字段 bean 会被云端以 HTTP 200 + todoId 假接受后丢弃）。同时把 `windPath` 写请求映射为 `airDirection`，柜机风量由 3 档扩为官方 5 档；ERV 单独保持 3 档，不受影响。假日模式/风向等辅助实体的内部字段名校验也已修正。
- 其他协议控制字段不变。

## 1.9.0

- **LD6C 可选实体（#7，感谢 @cuichaobaobao）**：呼吸灯（`breathLight`，独立 `light`）、回风 PM2.5（`raPMC`）、滤网清洗倒计时（`resFilClTL`，小时）。仅在设备返回有效值后创建；稍后恢复有效值会自动补建。其他机型不受影响。

## 1.8.0


- **同一松下账号改为一条 config entry（issue #5）**。登录一次即可勾选账号下全部新风；所有设备共享同一份 SSID。静默重登只发生一次，并立刻写回这条账号级 entry，不再出现「A 重登把 B 踢掉、过几分钟再反过来」的互踢。
- **自动迁移**：升级后会把旧的「一设备一条集成」条目按账号合并。实体 `unique_id` 仍按 `panasonic_{deviceId}` 生成，entity_id 保持不变。合并完成后只保留一条「Panasonic {手机号}」集成。
- **认证失败立即刷新会话**：`4102` / `3003` / `3004` 不再扫完全部协议端点；刷新 SSID 后当场重试当前请求，而不是空等下一个 30 秒轮询。`UsrLogin` 不返回 `familyId` 时只要拿到新 SSID 即视为重登成功（SmallERV 常见）。
- 配置选项里可增减本账号下的设备；账号已添加时再次「添加集成」会提示已配置。
- **新增 CABINET 柜式新风协议（FY-50ZR1C 等，同步自 jimmy-tsui fork 1.7.8–1.7.10）**：`devSubTypeId` 前缀 `CABINET`；控制读 `statusAll`、传感器读 MidERV；SET 走实测可用的 `ADevSetStatusInfoFloorPlacedERV` 长驼峰 bean（避免 MidERV 短名被云端静默丢弃）。签名键刻意多于 LD5C，避免柜机被误判。
- **传感器单位对齐 HA 2027.8**：`CONCENTRATION_*` 改为 `UnitOfDensity` / `UnitOfRatio`（旧 HA 仍回退到原常量）。
- 其他协议（SmallERV / MidERV / DCERV / LD5C / LD6C / NEWDCERV）控制字段不变。

## 1.7.7

- **LD6C 运行模式/风量枚举对齐松下 App 反编译数据（issue #4 修正 v1.7.6 猜测）**。数据来自社区对松下 App `Ld6cBeanConvert` 的逆向（rudyll 仓库）：运行模式 **1=热交换 / 4=内循环 / 6=自动ECO / 7=消毒**，风量 **0=静音 / 1=低 / 2=高**（v1.7.6 误用 DCERV 的 0/1 双档，已修正为三档）。LD6C 现在支持运行模式切换（含独有的消毒模式）。
- **LD6C SET payload 对齐 App `Ld6cDevStateSetBean`**：字段从 12 个扩到完整 bean（31 个控制字段 + 6 组定时器 + res1-10，255=保持/127=定时器保持），覆盖 winDir/heatM/nanoe/dehumid/humidSet/breathLight/airBind/滤网重置等，控制更完整。
- **新增 NEWDCERV 子类型**（App `NewDevSetBean` 家族）：GET `ADevGetStatusNewDCERV` / SET `ADevSetStatusNewDCERV`（端点存活已验证），独立签名键（`pmFstFilCl`/`pmFstFilEx`/`returnInFilEx`/`InLoopFilEx`，与其他机型零冲突），复用 DCERV 运行模式/风量枚举。
- **运行时自动端点发现（新机型免发版）**：配置项新增保存云端 `devSubTypeId`；未识别机型（AUTO）启动后自动探测其专属端点 `ADevGetStatus{devSubTypeId}` / `ADevSetStatus{devSubTypeId}`，按响应字段数自动胜出——**新机型无需等待发版即可读取状态和传感器**，控制先用 LD6C 完整 bean 兜底。识别出的新机型只需补枚举映射即可正式收录。
- 其他协议（SmallERV/MidERV/DCERV/LD5C/NEWDCERV）不受影响。

## 1.7.6

- **新增 LD6C 子类型协议支持（issue #4，FV-50ZDP2C）**。用户诊断报告确认该机型云端 `devSubTypeId` 为 `LD6C`，此前被 DCERV 签名部分命中而误选 DCERV 协议——但 DCERV 的 GET 端点对 LD6C 设备返回的全是无效哨兵值（65535/127/255），导致传感器 unknown、自定义送/排风不可用。
- **LD6C 使用自己的端点**：GET `ADevGetStatusLD6C`（返回 134 个字段，含真实控制状态与传感器值）、SET `ADevSetStatusLD6C`（老协议短名风格）。已实测确认：无 Info 家族变体（`ADevSetStatusInfoLD6C` / `ADevGetStatusInfoLD6C` 均 404）、无官方 Web 控制页（`0800/LD6C` 404）——LD6C 确认走老协议，与 LD5C（Info 家族）不同。
- **识别签名用 LD6C 独有字段**（`autoAirVo`/`breathLight`/`co2Sen`/`nanoe`/`slfSendW`/`venAirVo`/`winDir` 等 22 个），与 DCERV（`coSen`/`userSupWind`/`aircJoi`）、MidERV（`HeatM`/`autoSen`）、LD5C（长驼峰名）零冲突，不会把别的机型误判为 LD6C，也不会再让 LD6C 落回 DCERV。
- **LD6C 传感器收敛为设备实际存在的 7 项**：室外 PM2.5 / 温度 / 湿度 + 外滤网、送风滤网、回风滤网、恢复滤网剩余寿命（送/回风 PM2.5、CO2、TVOC 等该机型不存在的字段不再创建 unknown 实体）。
- **LD6C 控制**：开关、风量（DCERV 风格弱/强）、压差模式/正压强度、自定义送/排风量（`slfSendW`/`slfOutW`，preSet=自定义模式时可用）。**运行模式枚举尚未实测确认，暂不暴露**（社区探测 `ADevSetStatusLD6C` 返回 todoId 但设备不动作，疑似字段词汇问题——待实机确认枚举后补模式切换，v1.7.7+）。
- 其他协议（SmallERV/MidERV/DCERV/LD5C）不受影响。

## 1.7.5

- **修复 LD5C 传感器全部显示 unknown（issue #1，v1.7.4 实测后反馈）**。v1.7.4 将 GET 切到官方实时端点 `ADevGetStatusInfoLD5C` 后，控制字段（开关/模式/风量）已实时同步，但**该端点的传感器字段对 LD5C 全是无效哨兵**（65535/255/127），导致全部传感器 unknown——设备真实传感器数据由 MidERV 端点提供。v1.7.5 改为**混合数据源**：控制字段读 Info GET（实时），传感器读 MidERV GET（真实值）按白名单合并，互不覆盖。
- **LD5C 传感器收敛为设备实际存在的 4 项**（室外 PM2.5 / 室外温度 / 室外湿度 / 回风滤网剩余寿命）：通过 `SENSOR_KEYS_BY_SUBTYPE` 白名单控制，送风/回风 PM2.5 等该机型不存在的字段不再创建 unknown 实体。
- 其他协议（SmallERV/MidERV/DCERV）不受影响。

## 1.7.4

- **修复 LD5C 状态读取不同步（issue #1，v1.7.3 实测后反馈）**。v1.7.3 控制已真实生效（开关/模式/风量均可控制设备），但 UI 仍会在几秒后跳回关闭/unknown——根因：状态读取仍走「MidERV 端点 + 设备列表 statusAll 合并」，而 statusAll 是**云端缓存**，控制命令执行后不刷新（仅面板操作时同步）。v1.7.4 将 LD5C 的 GET 一并切换到官方实时端点 **`ADevGetStatusInfoLD5C`**（与 SET 同属 Info 家族，官方 Web 控制页即以此显示实时状态），长驼峰字段（`runningStatus`/`runningMode`/`airVolume` + 传感器）映射为内部字段名。
- **LD5C 传感器扩充**：实时 Info GET 返回送风/回风/室外全量 PM2.5、温度、湿度（此前仅室外 3 项），实体自动出现。
- **LD5C 不再依赖设备列表 statusAll / familyId**：无 familyId 账号（iamkloudz）不再触发 silent re-login 与相关告警。
- 协议探测评分改为基于 Info 端点原始长字段名，避免映射后短名与通用字段冲突的误判（延续 v1.7.2 的教训）。
- 其他协议（SmallERV/MidERV/DCERV）不受影响。

## 1.7.3

- **修复 LD5C（FY-25ZDP1C）控制完全不生效的问题（issue #1，实测根因）**。此前控制命令走 `ADevSetStatusMidERV` 端点、字段用 MidERV 风格的短名（`runSta`/`runM`/`airVo`）——云端接收请求并返回成功，但 LD5C 设备不认这套字段，命令被静默丢弃，表现为"UI 点击后几秒自动回退、硬件无反应"。经排查松下官方 Web 控制页（`app.psmartcloud.com/ca/cn/0800/LD5C/`，无 SSL pinning，页面 JS 即官方协议源码）确认：LD5C 的专用控制端点是 **`ADevSetStatusInfoLD5C`**（此前社区探测的 `ADevSetStatusLD5C` 因少了 `Info` 而 404 被误排除），字段为设备原生长驼峰名（`runningStatus`/`runningMode`/`airVolume`/`heatingMode`/`pPressureMode`/`autoSensitivity`/滤网周期/定时器等 19 项），每次请求发送完整字段表、255=保持（定时器 127=保持）、只改目标字段；身份字段（`usrId`/`deviceId`/`token`）放在请求体顶层，认证头同时携带 `xtoken`。v1.7.3 按官方实现重写 LD5C 控制链路。
- **LD5C 不再展示假日模式开关**（用户实测 FY-25ZDP1C 官方 App 无假日模式功能；web 页也无此控件）。
- **控制请求/响应增加 debug 日志（脱敏）**：`ERV set <设备> -> <端点> body=...` 与 `ERV set response <设备>: ...`，便于今后远程排查控制链路。
- 其他协议（SmallERV/MidERV/DCERV）控制逻辑不受影响（行为不变）。

## 1.7.2

- **修复运行时探测把 SmallERV/MidERV 误判为 LD5C 的回归（实测发现）**。根因：LD5C 的运行时签名用了映射后的内部字段名（`runSta`/`runM`/`airVo`），而实时状态端点（`ADevGetStatusMidERV`）对**任何**设备都会返回这些通用字段，导致 SmallERV 设备在探测评分中误命中 LD5C 签名而被错误切换协议。现改为只按 `statusAll` 原始字段（`runningStatus`/`runningMode`/`airVolume`/`holidayMode`/`windPath`）判定 LD5C，与配置流程的指纹表保持一致。已误判设备会在下次轮询自动收敛回正确协议。
- **LD5C statusAll 不再依赖 familyId 硬守卫**：部分账号的登录响应（UsrLogin）不返回 `familyId`/`realFamilyId`（issue #1 中 iamkloudz 实测），而 `UsrGetBindDevInfo` 设备列表接口在参数为空时仍能正常返回——现在缺失 familyId 时也照常发起请求，成功即用、失败才降级，不再每 30 秒重复告警。此类账号也无需再删除重加集成。
- **探测全失败时先静默重登再报错**：认证类错误（4102 / 3003 / 3004，SSID 过期）时先尝试用配置项内保存的账号密码静默重登刷新会话，下一次轮询即可用新会话恢复，避免连续报错。

## 1.7.1

- **修复 LD5C 设备升级后仍无法控制的问题（issue #1）**。根因：v1.6.0 起 LD5C 控制状态需要从设备列表接口读取，该接口必须携带登录时返回的 `familyId` / `realFamilyId`，但旧版本（≤1.5.0）创建的配置项里没有保存这两个字段，导致 `statusAll` 每次轮询都失败，`runSta` / `runM` / `airVo` 停留在默认值。
- **运行时自愈**：配置项新增保存松下账号密码（HA 加密存储），LD5C 发现 `familyId` 缺失时自动静默重新登录并原地写回配置项（带 300 秒冷却防抖，避免频繁重登踢掉手机 App 会话）。此后登录过期 / 字段缺失均自动续期，无需用户干预。
- **修复配置流程缓存路径 bug**：复用旧登录缓存时若缓存缺少 `familyId`，不再把空值带入新配置项，改为强制完整登录。
- **代码重构**：登录流程（GetToken → Login → GetDev）从 config flow 抽离为公共 `api.authenticate()`，供交互式登录与运行时自愈共用，行为不变。
- 注意：v1.7.1 之前添加的配置项没有账号密码，自愈无法自动生效——**请删除集成后重新添加一次**（输入松下账号密码），之后永久自愈。

## 1.7.0

- **设备识别改为纯数据驱动**：不再使用写死的型号白名单（此前 `25ZDP1C` 子串匹配曾把 FY-25ZDP1C 误判为 MidERV）。识别顺序改为：云端 `devSubTypeId` 前缀 → statusAll 字段签名（`PROTOCOL_SIGNATURES` 指纹表）→ `AUTO` 兜底。
- **未知设备也可添加**：识别不出的设备会以 `[自动识别]` 标签出现在配置流程中，添加后由运行时探测循环自动收敛到真实协议并写回配置，无需等作者发版适配新机型。
- 删除 `MID_ERV_MODEL_HINTS` / `LD5C_MODEL_HINTS` / `DEHUMID_MID_ERV_MODEL_HINTS` / `DC_ERV_MODEL_HINTS` 四个型号集合。
- 指纹表基于真实设备数据构建：SmallERV（filSet/oaFilExPM，实测）、LD5C（runningStatus/runningMode/airVolume，社区抓包实测）等。

## 1.6.0

- **修复 FY-25ZDP1C（LD5C）状态读取与控制问题（issue #1）**。此前该机型被误判为 `MIDERV`，从 `ADevGetStatusMidERV` 端点读取控制状态，但 LD5C 的控制字段（`runningStatus` / `runningMode` / `airVolume`）只存在于设备列表 `statusAll` 中，导致 `runSta` / `runM` / `airVo` 一直停留在默认值，出现"打开后几秒自动关闭"（乐观更新后被刷新回落）且无法控制。
- 新增 `LD5C` 子类型协议：控制状态从 `UsrGetBindDevInfo` 设备列表 `statusAll` 读取并映射（`runningStatus→runSta`、`runningMode→runM`、`airVolume→airVo`），传感器继续由 `ADevGetStatusMidERV` 端点提供。
- LD5C 运行模式按实机抓包对齐：热交换（0）/ 内循环（2）/ 外循环（5）；风量弱 / 中 / 强（1/2/3）。
- `FY-25ZDP1C` 型号提示从 `MIDERV` 移入 `LD5C`，并支持从 `statusAll` 签名自动识别 LD5C 设备；已配置为 MIDERV 的 LD5C 设备会在下次轮询时自动切换到 LD5C 协议。
- 配置流程保存 `familyId` / `realFamilyId`（LD5C 状态读取需要）；不再把中文设备名当作 token 源产生 `Invalid deviceId format` 报错。
- 注意：LD5C 的 SET 控制端点仍以 `ADevSetStatusMidERV` 为准（社区实测 `LD5C` / `LD6C` / `DCERV` SET 端点均无效），如仍有控制异常请提供 `ADevSetStatusMidERV` 返回便于继续核对。

## 1.5.0

- Added DCERV-03 support with the App `ADevGetStatusDCERV` / `ADevSetStatusDCERV` endpoints, DCERV run modes, weak/strong airflow mapping, pressure controls, custom supply/exhaust airflow settings, filter cycle settings, and PM2.5/CO2/TVOC threshold selects.
- Added an ERV `sensor` platform for PM2.5, temperature, humidity, CO2, TVOC, and filter-life fields, with field-specific filtering for Panasonic protocol sentinels such as `127`, `255`, and `65535`.
- Added MidERV filter maintenance selects for PM2.5 filter replacement, return-air filter replacement, and clean-reminder cycles.
- Added a holiday-mode switch for ERV protocols exposing `holM`.
- Added `tools/probe_endpoints.py`, a read-only redacted diagnostic script for collecting endpoint/status reports without disabling TLS verification.

## 1.4.4

- Delayed the post-command ERV status refresh by 5 seconds so Panasonic cloud `todoId` control requests have time to apply before Home Assistant polls the confirmed state.
- This mirrors the timing used by a user-confirmed MidERV implementation and avoids immediately reverting the UI to the pre-command state when the cloud still returns stale status.

## 1.4.3

- Restored compatibility with Panasonic Smart Cloud's self-signed TLS certificate by pinning its SHA-256 fingerprint.
- Kept certificate verification enabled for login, discovery, status, and control requests instead of falling back to insecure `ssl=False` requests.

## 1.4.2

- Fixed standard MidERV control payloads to preserve Panasonic's `255` / `127` "do not change" sentinel values instead of replacing them with the latest status response.
- Split MidERV power, airflow, and run-mode updates into protocol-safe single-field commands, preventing `fan.set_percentage` and preset changes from being ignored by affected devices.
- Extended the ZDP1C MidERV model mapping to the FY-15, FY-35, and FY-50 family variants, including `CX` suffix models.
- Kept the smaller model-specific payload used by dehumidifying MidERV devices unchanged.

## 1.4.1

- Removed disabled TLS certificate verification from Panasonic cloud API requests so login, session, token, and device-control traffic uses the default verified HTTPS context.

## 1.4.0

- Added model-specific protocol mapping for `FY-25ZDP1C` so it is treated as a MidERV device instead of falling back to SmallERV.
- Added support for `FV-35ZXC1C` / `35ZXC1C` dehumidifying MidERV devices, using the MidERV cloud endpoints with the smaller `runSta`/`runM` control payload observed from the Panasonic app.
- Added the MidERV external-circulation run mode and exposed `offline` / `dehumid` status fields as entity attributes.
- Fixed JSON-RPC style Panasonic errors such as `{"error":{"code":4106}}` being ignored after control commands.

## 1.3.9

- Fixed a regression in `1.3.8` where some ERV devices were incorrectly treated as unavailable because their valid status payload did not include the specific fields used by the new probe filter.
- ERV probing now rejects only truly empty status payloads instead of requiring a narrow set of keys, restoring compatibility while still avoiding the empty-response issue from unsupported endpoints.
- Kept the immediate post-command refresh added in `1.3.8` so Home Assistant still updates from confirmed cloud state after a control action.

## 1.3.8

- Tightened ERV status probing so unsupported endpoints that return empty or placeholder payloads are no longer treated as valid device state.
- Fixed a regression where some MidERV-capable devices could remain stuck on the SmallERV protocol, causing panel operations to fail and app-side state changes not to propagate back into Home Assistant.
- Added an immediate refresh after successful ERV control commands so the fan state in Home Assistant updates from the cloud-confirmed device status instead of waiting for the next polling cycle.

## 1.3.7

- Improved ERV subtype detection during config flow so devices exposing `runM` or other MidERV status signatures are registered as `MIDERV` immediately.
- Persist runtime subtype upgrades back into the config entry so older `SMALLERV` entries can self-heal after refresh instead of staying stuck without run mode controls.
- This specifically addresses ERV devices such as `FY-25ZDP1C` that support internal circulation in the Panasonic app but were previously misclassified.

## 1.3.6

- Remapped ERV fan controls so airflow now uses `percentage` and MidERV run mode uses `preset_mode`.
- This allows Home Assistant fan cards to show airflow and run mode controls on the same fan entity.
- Kept the standalone run mode `select` entity for compatibility.

## 1.3.5

- Always create the ERV run mode `select` entity so it is no longer missed because of platform setup timing.
- Renamed the run mode entity to use a clearer Chinese label: `运行模式`.

## 1.3.4

- Improved ERV subtype probing to prefer the protocol with stronger signature keys.
- Fixed cases where run-mode-capable devices could be pinned to `SmallERV` too early, preventing the `MidERV` run mode `select` entity from appearing.

## 1.3.3

- Removed an unrelated YOLO training notebook that had been accidentally committed to the repository.
- No integration behavior or supported device logic changed in this release.

## 1.3.2

- Fixed validation issues reported by Home Assistant and HACS checks.
- Added `CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)` for config-entry-only setup validation.
- Reordered `manifest.json` keys to match manifest validation requirements.
- Updated GitHub Actions workflows to `actions/checkout@v5` to avoid Node.js 20 deprecation warnings.

## 1.3.1

- Added local brand assets under `custom_components/panasonic_smart_china/brand/` for modern Home Assistant and HACS validation.
- Added `issue_tracker`, `integration_type`, and `codeowners` metadata to the integration manifest.
- Added English translations for the config flow to better match custom integration localization requirements.
- Added `info.md`, GitHub Actions validation workflows, and GitHub issue templates to prepare the repository for HACS default inclusion.
- Added Home Assistant device registry information for ERV fan and select entities.

## 1.3.0

- Added a dedicated `select` entity for `MidERV` run mode control.
- Supported `heat_exchange`, `internal_circulation`, `sleep`, and `auto_eco` run modes through the existing `runM` field.
- Kept existing `fan` airflow control unchanged for both `SmallERV` and `MidERV`.
- Refactored ERV polling and command handling into a shared coordinator so `fan` and `select` stay in sync and avoid duplicate cloud requests.
