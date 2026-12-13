# 贡献与新设备适配指南（Contributing）

感谢参与 **Panasonic Smart China** 的开发与设备适配！为保证多品类长期可维护、同时避免“云端返回 200 但硬件无反应”的假适配，本项目遵循以下工程规范。

---

## 1. 核心原则

1. **禁止按销售型号子串做协议匹配**
   始终按三级数据驱动识别：`deviceId` 中段 4 位品类代号（`category`）→ 云端 `devSubTypeId` 前缀 → `statusAll`/状态响应的原始字段签名。
2. **禁止猜测协议或无依据写入**
   所有新增端点、字段名与枚举值，必须来自以下可核实来源之一：
   - 松下官方 Web 控制页（`https://app.psmartcloud.com/ca/cn/<category>/<subtype>/index.html` 及其真实 `<script src>` 引用的 `api_utility.js` / `constants.js` / `control_panel.js`）
   - 真实设备抓包（HAR / 请求响应报文）或已验证的开源实现
   未核实字段保持只读或保留协议哨兵值（`255` / `127`），严禁写入。
3. **HTTP 200 + `todoId` 不等于设备已执行**
   松下云端会静默丢弃字段不完整、端点家族错误或缺少 `Referer` 的写请求。标为“实机验证”前，必须确认设备真实动作或延时回读状态确实变化。
4. **严守存量 `unique_id` 兼容底线**
   不得修改 `domain`（`panasonic_smart_china`）、账号 `unique_id` 或任何既有实体的 `unique_id` 格式。
5. **`protocols/` 保持纯标准库**
   `custom_components/panasonic_smart_china/protocols/` 内不得导入 `homeassistant`，确保协议定义、路由和字段映射可脱离 HA 环境独立单测。

---

## 2. 如何新增一个品类或机型协议

### 第一步：采集脱敏协议数据

1. 采集脱敏协议数据（**推荐**使用 Home Assistant 集成内的一键诊断，无需安装任何工具）：
   - 普通用户路径：在 HA「设置 → 设备与服务 → Panasonic Smart China」（或单台设备详情页）右上角 `⋮` 菜单中点击 **「下载诊断信息」**，把下载的脱敏 JSON 直接拖进 Issue。
   - 开发者路径（需要字段级端点报告时）运行只读脱敏诊断脚本：
   ```bash
   PMS_USER='手机号' PMS_PASS='密码' python tools/probe_endpoints.py --report
   ```
2. 探测是否存在松下官方 Web 控制页：
   ```bash
   PMS_USER='手机号' PMS_PASS='密码' python tools/get_web_url.py --probe
   ```
   若返回 HTTP 200，解析该页面 `index.html` 的 `<script src>` 标签，读取真实的 `api_utility.js`、`common.js`、`constants.js` 与 `control_panel.js` 核对 GET/SET 端点、身份字段位置（顶层或 `params` 内）、是否需要 `xtoken` / `Referer` 以及字段值域。

### 第二步：在 `protocols/` 中新增或扩展协议定义

- 按品类选择对应模块（如 `protocols/erv.py`、`protocols/yuba.py`、`protocols/purifier.py`、`protocols/humidifier.py`、`protocols/ac.py`、`protocols/fridge.py`、`protocols/laundry.py`），或为全新品类创建新模块。
- 使用 `protocols/base.py` 中的声明式描述符（`ClimateSpec`、`HumidifierSpec`、`DeclarativeSensorSpec`、`DeclarativeBinarySensorSpec`、`DeclarativeSwitchSpec`、`DeclarativeNumberSpec`、`DeclarativeButtonSpec`、`DeclarativeLightSpec`）定义实体，尽量避免在平台代码里写死子类型判断。
- 在 `protocols/__init__.py` 中注册协议、绑定 `categories` 集合、配置 `NON_ERV_PREFIX_MAP` / `CATEGORY_DEFAULT_SUBTYPE` 与 `verification` 状态（实机确认填 `verified`，仅官方页确认填 `protocol_verified`，逆向未实机填 `experimental`）。

### 第三步：编写 Mock 单元测试

- 在 `tests/` 下补充回归测试（Mock 所有云端 HTTP 请求，绝不向真实账号发包），覆盖：
  - `detect_device_subtype` 识别（含跨品类防误判用例）
  - GET 状态解析与哨兵值过滤
  - SET 请求 URL、请求头（`Cookie` / `xtoken` / `Referer`）、身份位置与完整 `params` 校验
  - 写后乐观状态立即可读与实体 `unique_id` 校验
- 本地运行语法与单测检查：
  ```bash
  python -m compileall -q custom_components tests
  python -m unittest discover -s tests -v
  ```

### 第四步：提交 PR 并通过 CI

PR 提交后会自动触发三项检查，全部通过后方可合并：
- `Unit tests`（Python 3.13 + Home Assistant 回归测试）
- `Validate with hassfest`（HA 官方清单与翻译校验）
- `Validate`（HACS 规范校验）
