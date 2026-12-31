# Panasonic Smart China for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/integration)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-Integration-18BCF2.svg)](https://www.home-assistant.io/)
[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=dkong5ssss&repository=panasonic_smart_china&category=integration)
[![Add Integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=panasonic_smart_china)

<p align="center">
  <img src="custom_components/panasonic_smart_china/brand/logo.png" width="200" alt="Panasonic Smart China">
</p>

> **更名与升级说明（v2.0.0）**：本仓库已由原 `dkong5ssss/panasonic_smart_china_erv`（`Panasonic Smart China ERV`）正式更名并升级为 **`dkong5ssss/panasonic_smart_china`（`Panasonic Smart China`）**，从单一新风集成全面扩展为面向**中国大陆地区「松下智能家电」App 全品类家电**的统一 Home Assistant 集成。
> **存量用户平滑升级**：集成 `domain`（`panasonic_smart_china`）及所有既有新风实体的 `unique_id` 完全保持不变，在 HACS 中直接更新即可，**无需删除重建**，自动化与历史数据全部保留；升级后可在集成「配置」中直接勾选同账号下的其他松下智能家电。

**v2.2.2** · [54BDT1C 除菌、柜机控制、VRF 回风与柔湿制冷](CHANGELOG.md#222)。

**旧版升级提示** · **v2.2.1** · [Fridge-16 实体迁移、ARC 回风修正与浴霸风量选项](CHANGELOG.md#221)。升级前请检查冰箱温区自动化。

**v2.2.0** · [洗烘迁移、批量设置空调、遥控器卡片与自动化示例](docs/2.2.md)。指定非关机模式可以启动空调。新功能请先手动验证，再接入自动化。

## 功能特性

- **同一账号一条集成**：登录一次松下智能家电（中国大陆版）账号，即可统一接入名下多品类松下家电，所有设备共享同一云端会话，避免多集成/多设备互相踢下线。
- **全品类模块化协议架构**：按设备品类代号（`deviceId` 中段 4 位分类码）→ `devSubTypeId` 前缀 → `statusAll` 字段签名三级自动识别，无需维护脆弱的销售型号白名单；未适配品类默认不勾选且不误建错误实体。
- **覆盖 10 个松下云端品类代号（9 大类家电）**：新风系统（`0800`/`0850`）、风暖浴霸（`0820`）、空气净化器（`0810`/`0830`）、加湿器（`0840`）、空调/风管机（`0900`）、冰箱（`0100`）、洗衣机（`0600`）、烘护干衣机（`0610`）、自动投放旋钮（`0630`）。
- **原生 Home Assistant 多平台实体**：按设备能力自动创建 `fan`、`climate`、`humidifier`、`light`、`select`、`switch`、`number`、`sensor`、`binary_sensor`、`button` 实体。
- **自动过滤松下协议占位值**：按字段精准过滤 `127`、`255`、`65535` 等哨兵值，不污染传感器读数与历史统计。
- **自带全品类只读脱敏诊断**：Home Assistant 内「下载诊断信息」按钮一键生成脱敏诊断包（含云端全量设备清单与官方 Web 控制页探测）；`tools/probe_endpoints.py` 与 `tools/get_web_url.py` 仍可供开发者离线深度排查，便于快速适配新品类/新型号。

## 支持设备总览

> 验证状态说明：
> - **✅ 实机验证**：已在本集成或参考开源项目的真实硬件上验证状态读取与控制。
> - **🟡 协议已实现（待实机验证）**：读写接口、字段表与枚举均取自松下官方 Web 控制页（`app.psmartcloud.com/ca/cn/...`）或 APK 逆向，尚待更多实机反馈确认。
> - **🧪 实验支持**：端点与字段已确认，但部分档位语义待实机抓包补全。

### 1. 新风系统 / ERV（category `0800`、`0850`）

| 机型 / 系列 | 子类型 (`devSubTypeId`) | 品类代号 | 主要能力与实体 | 状态 |
| --- | --- | --- | --- | --- |
| FY-35ZJD2C 等 | `DCERV-03` / `DCERV*` | `0800` | `fan`、运行模式、压差模式、自定义送排风、滤网周期、PM2.5/CO2/TVOC 阈值 `select`、假日模式 `switch`、全套空气质量与滤网 `sensor` | ✅ 实机验证 |
| FY/FV ZDP1C 系列 | `MIDERV*` | `0800` | `fan`、运行模式（热交换/外循环/内循环/睡眠/自动ECO）、滤网维护 `select`、假日模式 `switch`、`sensor` | ✅ 实机验证 |
| FV-35ZXC1C / 35ZXC1C | `MIDERV_DEHUMID` | `0800` | 除湿型 MidERV 精简控制 payload | ✅ 实机验证 |
| FY-25ZDP1C 等 | `LD5C` | `0800` | `fan`、运行模式（热交换/内循环/外循环）、室外温湿度/PM2.5 及回风滤网寿命 `sensor`（Info 家族 `ADevSetStatusInfoLD5C`） | ✅ 实机验证 |
| FY-15/25/35ZDP1CX | `LD5C-X` | `0800` | `fan`、运行模式（热交换/内循环/严寒模式）、传感器（读 `ADevGetStatusInfoLD5CX`、写 `ADevSetStatusInfoLD5C`） | 🟡 协议已实现 |
| FV-50ZDP2C / 25ZDP2C 等 | `LD6C` | `0800` | `fan`（静音/低/高）、运行模式（热交换/内循环/自动ECO/消毒）、压差/自定义送排风 `select`、呼吸灯 `light`、滤网清洗/更换与空气质量 `sensor` | ✅ 实机验证 |
| FY-50ZR1C / FY-70ZR1C 柜式 | `CABINET*` | `0800` | `fan`（1–5 档）、运行模式（热交换/内循环/自动ECO/静音；睡眠仅显示）、假日模式、传感器（完整 23 字段 bean + Referer） | ✅ 实机验证 |
| FV-09ZVDH1C 等 | `ERV*`（`ERV-01`） | `0800` | `fan`（低/中/高）、运行模式（热交换/内循环/睡眠/自动ECO，睡眠联动低风）、假日模式、传感器（`ADevSetStatusInfoERV`） | ✅ 实机验证 |
| FV-25ZM2C 二代小型新风 | `smallErvSec` | `0800` | `fan`（低/高）、假日模式、室内温度及三组滤网寿命 `sensor`（按 `devSubTypeId` 固定，读写走 DCERV 端点） | ✅ 实机验证 |
| NewDCERV 系列 | `NEWDCERV` | `0800` | `fan`、运行模式与室外/滤网 `sensor` | ✅ 实机验证 |
| SmallERV 系列 | `SMALLERV*` | `0850` | `fan`（开关与风量控制） | ✅ 实机验证 |
| 其他未知新风机型 | 自动识别（`AUTO`） | `0800`/`0850` | 动态探测厂商专属端点读取状态 | 🟡 自动探测 |

### 2. 风暖浴霸（category `0820`）

| 机型 / 系列 | 子类型 | 接口 | 主要能力与实体 | 状态 |
| --- | --- | --- | --- | --- |
| FV-RB20VL1 等 | `Aircle-*` / `RB20VL1` | `ADevGetStatusInfoFV54BA1C` / `ADevSetStatusInfoFV54BA1C` | 照明 `light`（单字段开关不覆盖模式）、运行模式 `select`（待机/取暖/换气/凉干燥/热干燥）、按模式限定的定时 `select`（含连续 `0x23`）、故障 F 码与定时剩余时间 `sensor` | 🟡 协议已实现（等待实机反馈） |
| FV-JDBQVL2-W | `JDBQVL2` / `FV-JDBQVL2` | `statusAll` / `ADevSetStatusInfoFV54BA1C` | 待机、换气、凉干燥、热干燥、纳诺怡、定时、照明模式；换气风量和干燥风种见下方说明 | 🧪 风量和风种待实机验证 |
| FV-54BDT1C | `54BDT1C` | nanoeX（除菌）、取暖、换气、凉/热干燥、待机、照明与定时 | 🧪 待本版验证 |
| FV-TB30KL1 | `TB30KL1` | 取暖、换气、凉/热干燥、待机、照明与定时 | 🧪 社区实测资料，待本版验证 |
| FV-54BA1C | `54BA1C` / `FV-54BA1C` | `ADevGetStatusInfoFV54BA1C` / `ADevSetStatusInfoFV54BA1C` | 运行模式 `select`（待机/一键智能/取暖/强弱换气/强弱凉热干燥/24小时换气/除菌）、故障与定时剩余时间 `sensor` | ✅ 社区实机验证 |

**FV-JDBQVL2-W 自动化**：在「执行动作」中选择「Select option」（`select.select_option`），目标选浴霸的「运行模式」实体，选项填写 `换气`，停止时填 `待机`。不要用「下一个选项」。若要按模式触发自动化，用「状态」触发器，实体选同一个运行模式，目标状态填 `换气`。

设备上报相应字段时，换气模式可选「换气风量」（`档位 0` / `档位 1`，暂未确认强弱对应关系），凉干燥和热干燥可选「干燥风种」（`集中` / `扩散`）。自动化应先等待运行模式切换成功再调整；不支持的模式下选项不可用。固定风向的编码仍待确认。

### 3. 空气净化器与气候站（category `0810`、`0830`）

| 机型 / 系列 | 子类型 | 品类代号 | 接口与主要实体 | 状态 |
| --- | --- | --- | --- | --- |
| F-PXP60C / F-63C8PX | `PXP60C` / `63C8PX` | `0810` | `ADevGetStatusInfoPXP60C` / `ADevSetStatusInfoPXP60C`：`fan`、风量/灵敏度 `select`、纳诺怡与指示灯 `switch`、滤网剩余与污染等级 `sensor` | 🟡 协议已实现 |
| F-VXR110C / F-113C8VX | `VXR110C` / `113C8VX` | `0810` | `ADevGetStatusInfoVXR110C` / `ADevSetStatusInfoVXR110C`：`fan`（4 档 + 自动/舒缓/儿童模式）、指示灯与灵敏度 `select`、加湿/童锁/纳诺怡 `switch`、PM2.5/室内湿度/滤网剩余 `sensor` | 🟡 协议已实现 |
| 6 恒气候站 / 净化类 | `Aircle-*` | `0830` | `ADevGetStatusNeedsAP` / `ADevSetStatusNeedsAP`：电源 `fan`、纳诺怡/童锁/屏幕 `switch`、室内空气质量 `sensor` | 🧪 实验支持 |

### 4. 加湿器（category `0840`）

| 机型 / 系列 | 子类型 | 接口与主要实体 | 状态 |
| --- | --- | --- | --- |
| FE-Z16C 等 | `FE-Z16C` / `Aircle-17-05` | `ADevGetStatusHumi` / `ADevSetStatusHumi`：`humidifier`（开关、轻柔/智能恒湿模式、40–80% 步进 5% 目标湿度）、风量档位 `select`、儿童锁/除菌/灯光 `switch`、室内湿度/水位/滤网剩余/在线状态 `sensor` | ✅ 社区实机验证 |

### 5. 空调 / 风管机 / 中央空调（category `0900`）

| 机型 / 系列 | 子类型 | 接口与主要实体 | 状态 |
| --- | --- | --- | --- |
| 风管机 / 家用多联机（CZ-RD501DW2 等） | 默认 `0900` | `ACDevGetStatusInfoAW` / `ACDevSetStatusInfoAW`：`climate`（开关、制冷/制热/除湿/自动、16–30℃ 设温、风速与静音）、回风/室外温度与湿度/故障码 `sensor`、纳诺怡与节能 `switch` | ✅ 社区实机验证 |
| 家用壁挂机 | `AirconWH-2022-02` | 分体空调协议、动态温标、风向与批量设置，不继承未确认的周定时等能力 | 🟡 待本版实测 |
| 2024 分体空调（挂机/柜机） | `AirconCommon*` | 读 `ACDevGetStatusInfoAW` / 写 `ACDevSetStatusNewProtocol`：`climate`（含送风模式、按设备 0.5/1℃ 步进、20–100%/自动风速）、垂直/水平扫风与场景 `select`、强智冷与强智暖（实验性，可开机并切换冷暖模式）/自清洁/柔湿制冷/辅热/灯光/UVC 等 `switch`、新风/故障/滤网 `binary_sensor`、回风温度与故障码 `sensor` | ✅ 社区实机验证 |

### 6. 冰箱（category `0100`）

| 机型 / 系列 | 子类型 | 接口与主要实体 | 状态 |
| --- | --- | --- | --- |
| Fridge-16 | `Fridge-16` | 冷藏 1～7℃、冷冻 -25～-17℃、左右变温室独立设温（冷冻室设温至 7℃）、智能控湿缺水提示、蔬果保鲜/红酒珍藏 | 🟡 社区提供实机读数，联动写入待确认 |
| Fridge-11 | `Fridge-11` | 冷藏 1～7℃、冷冻 -25～-17℃、变温 -18～5℃，假日、速冻和制冰控制 | 🟡 官方控制页核对，待本版实测 |
| W472 / Fridge-42 / Fridge-43 / Fridge-55 / NR-W461BF-TC 等 | `Fridge-*` / 默认 `0100` | `FDevGetStatusInfo` / `FDevSetStatusInfo`：各温区实时温度与设定 `sensor`、冷藏/冷冻/变温室目标温度 `number`（变温室受档位与冷冻室下限约束）、变温室保鲜档位 `select`、纳诺怡/快冷/速冻/自动制冰/制冰清洁/智能控湿/节能导航 `switch`、各舱门与温度/缺水报警 `binary_sensor`（按机型实际返回字段动态创建） | ✅ 社区实机验证 |

### 7. 洗衣机、烘护干衣机与智能投放旋钮（category `0600`、`0610`、`0630`）

| 机型 / 系列 | 品类代号 | 接口与主要实体 | 状态 |
| --- | --- | --- | --- |
| NA-G3D57 双筒洗烘（`devSubTypeId` 为 `40`） | `0600` | `WDevGetStatusDouble` / `WDevGetStatusInfoDouble`。同一设备下分别显示上筒和下筒的阶段、程序、剩余分钟及运行状态。仅读取，不提供控制。 | ✅ 实机验证读取 |
| XQG100-L188 等洗衣机 | `0600` | `WDevGetStatusInfoBD158` / `WDevSetStatusInfoCommon`：运行阶段/程序/剩余时间/水温/洗衣液与柔软剂余量/故障码 `sensor`、运行/机门/童锁/远程控制/耗材不足 `binary_sensor`、电源与童锁 `switch`、启动/暂停 `button`、洗涤程序 `select`（控制需先按机身「远程控制」键开启） | ✅ 社区实机验证 |
| FDC-L1026D 等烘护干衣机 | `0610` | `WDevGetStatusInfoBD158` / `WDevSetStatusInfoCommon`：运行阶段/程序/剩余时间/烘干风格/模式/温度 `sensor`、运行/机门/童锁/水箱满 `binary_sensor`、电源与童锁 `switch`、启动/暂停 `button`、烘干程序与风格 `select` | ✅ 社区实机验证 |
| 自动投放旋钮配件 | `0630` | `WDevGetKnobStatus` / `WDevSetKnobStatus`：电量/充电/吸附/在线 `sensor`、「找一找」`switch` 与蜂鸣寻物 `button` | ✅ 社区实机验证 |

## 安装方法

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=dkong5ssss&repository=panasonic_smart_china&category=integration)
[![Add Integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=panasonic_smart_china)

### 通过 HACS 安装（推荐）

1. 打开 Home Assistant 中的 HACS。
2. 搜索 `Panasonic Smart China`（目录同步过渡期也可搜旧名 `Panasonic Smart China ERV`）并下载安装。
3. 或点击上方 HACS 徽章 / 手动添加自定义仓库：`https://github.com/dkong5ssss/panasonic_smart_china`（类别选 Integration）。
4. 重启 Home Assistant。

## 配置说明

洗烘扩展：`0600/32` 增加水温、水位、转速、洗涤/脱水时间、漂洗次数及烘干类型；`0610/29` 增加烘干类型和时间。只为设备上报的字段创建对应实体，新增写入仍待各程序实测。

1. 进入「设置 → 设备与服务 → 添加集成」，搜索 **Panasonic Smart China**。
2. 输入松下智能家电 App（中国大陆版）账号的手机号与密码。
3. 在设备列表中勾选要接入的家电（同一账号只创建一条集成，列表会标出品类、匹配协议与验证状态；暂未适配品类默认不勾选）。
4. 之后如需增减设备，在「设置 → 设备与服务」里点击该集成的「配置」即可。

> **关于多端登录互踢**：松下云端同一账号通常只保留一次有效会话。本集成内所有设备已共享同一会话；若手机 App 同时登录同一账号，仍可能互相踢下线。建议在手机 App 的「家庭成员」中创建第二个松下账号共享家庭设备，专供 Home Assistant 登录使用。

## 诊断报告与申请适配新设备

如果你的账号下有**暂未适配的松下智能家电**（或已有品类出现字段异常 / 控制无效），**推荐直接使用 Home Assistant 内置的一键诊断**（无需安装任何工具）：

1. 打开「设置 → 设备与服务 → Panasonic Smart China」，点击右上角 `⋮` 菜单中的 **「下载诊断信息」**；或在单台设备的详情页中点击同一按钮。
2. 浏览器会下载一份**已自动脱敏**的 JSON 诊断包（账号手机号、密码、SSID、usrId、token 与真实 MAC 均不可见；设备 ID 仅保留 `<mac:摘要>_品类_后缀`），并附上：
   - 云端**全量绑定设备清单**（含未勾选、未适配品类的新家电）；
   - 每台设备只读状态端点的实时探测结果与松下官方 Web 控制页可达性；
   - 当前协议、验证状态、读写端点与上次轮询/控制错误摘要。
3. 将该 `.json` 文件直接拖进仓库的 **「新设备适配申请」** Issue 即可。

每台设备页的「诊断」卡片还会以传感器形式直观显示**「协议与适配状态」**（例如 `YUBA（协议已验证·待实机确认）`、`暂未适配（品类 0200）`）与**「通信诊断」**（`正常` / `轮询异常：…` / `控制异常：…`），无需翻看日志即可定位常见问题。

> 面向开发者的进阶工具：仓库根目录的只读脱敏诊断脚本（`tools/probe_endpoints.py`）仍可离线输出更详细的端点字段级报告，便于适配新品类/新型号：
>
> ```bash
> python -m pip install aiohttp
> PMS_USER='松下智家账号' PMS_PASS='松下智家密码' python tools/probe_endpoints.py --report
> ```
>
> 脚本会扫描账号下的**全部品类设备**，输出脱敏后的 `endpoint_report_*.json`（自动隐藏账号、会话 SSID、token 和设备 MAC），同时报告各设备的 `category`、`devSubTypeId`、`statusAll` 字段、已知接口探测结果以及松下官方 Web 控制页可达性。

如需查看本地调试用的官方 Web 控制页入口，也可运行 `python tools/get_web_url.py --probe`（注意不要公开分享包含 `SSID` 的完整链接）。更多协议适配规范与开发流程请参考 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 仓库结构

```text
custom_components/panasonic_smart_china/
  __init__.py         # 账号级集成入口与 10 个 HA 平台挂载
  account.py          # 共享账号会话与静默重登
  api.py              # 松下智家中国区登录与设备列表 API
  coordinator.py      # 通用多品类设备协调器（按品类分桶探测 + 四种写入模式）
  erv.py              # 向后兼容别名模块
  config_flow.py      # 账号登录、多设备勾选、重认证与选项流
  const.py            # 核心常量与协议注册表重导出
  diagnostics.py      # HA 原生「下载诊断信息」脱敏诊断包（集成级 + 设备级）
  protocols/          # 分品类协议模块（纯标准库，无 HA 依赖）
    base.py           # 品类代号与声明式实体描述符
    erv.py            # 0800 / 0850 新风全系列
    yuba.py           # 0820 风暖浴霸
    purifier.py       # 0810 空气净化器 & 0830 净化/气候站
    humidifier.py     # 0840 加湿器
    ac.py             # 0900 风管机与 AirconCommon 分体空调
    fridge.py         # 0100 冰箱
    laundry.py        # 0600 洗衣机 / 0610 烘护机 / 0630 投放旋钮
    double_laundry.py # 0600/40 双筒洗烘只读状态
  fan.py / climate.py / humidifier.py / light.py / select.py /
  switch.py / number.py / sensor.py / binary_sensor.py / button.py
tools/                # 只读脱敏诊断与官方 Web 页探测工具
tests/                # 全品类 Mock 单元测试与兼容性回归测试
```

## 致谢

本项目的发展离不开整个松下智能家电中国区开源社区的共同探索，特别感谢以下项目与贡献者在各品类逆向分析与实机验证上的工作：

- [mcdona1d/panasonic_smart_china](https://github.com/mcdona1d/panasonic_smart_china)（登录认证与多品类先驱，含 PR #12 / #14 / #21）
- [rudyll/panasonic_smart_china_r](https://github.com/rudyll/panasonic_smart_china_r)（新风、空调及冰箱 PR #12 / #15 实机分析）
- [Aha-chen/panasonic_smart_cn](https://github.com/Aha-chen/panasonic_smart_cn)（App 4.101.0 目录整理及 0810 净化器 / LD5C-X 协议分析）
- [hamo/panasonic_smart_china](https://github.com/hamo/panasonic_smart_china)（2024 `AirconCommon` 分体空调实机验证）
- [hlhk2017/panasonic_smart_china](https://github.com/hlhk2017/panasonic_smart_china)（`0840` FE-Z16C 加湿器实机验证）
- [Sugsss/panasonic_smart_china_ha](https://github.com/Sugsss/panasonic_smart_china_ha) 与 [YUAN121300/panasonic_smart_china_Aircle](https://github.com/YUAN121300/panasonic_smart_china_Aircle)（`0820` 浴霸协议与 FV-54BA1C 实机验证）
- [lxg20082008/panasonic_smart_china_laundry](https://github.com/lxg20082008/panasonic_smart_china_laundry) 与 `briansun92`（`0600`/`0610` 洗烘及 `0630` 投放旋钮实机抓包）
- [nichwang88/panasonic_smart_china](https://github.com/nichwang88/panasonic_smart_china) 与 [zz23/panasonic_smart_china_ac](https://github.com/zz23/panasonic_smart_china_ac)（冰箱与空调协议参考）
- [chisaato](https://github.com/chisaato/panasonic_smart_china)（AirconWH、批量设置、设备锁与遥控器交互参考）、[delichik](https://github.com/delichik/panasonic_smart_china)（Fridge-11 适配线索）及 [CoolBuff](https://github.com/mcdona1d/panasonic_smart_china/issues/20)（TB30KL1 实测参数）
- 本仓库所有提交 Issue、PR 与实机日志的社区成员（`@rex-zsd`、`@cuichaobaobao`、`@jimmy-tsui`、`@harrygreenlxgzx-lgtm` 等）

## 注意事项与免责声明

- 本集成**仅适用于中国大陆地区「松下智能家电」App**（`app.psmartcloud.com`），不适用于海外 Comfort Cloud。
- 本项目为非官方社区集成，与松下官方无任何隶属关系，请自行评估风险并承担使用后果。
