// Optional Dashboard module. No network calls outside HA and no account identifiers.
const tag = "panasonic-remote";
const labels = {true: "开启", false: "关闭", off: "关机", cool: "制冷", heat: "制热", dry: "除湿", auto: "自动", fan_only: "送风"};
function element(name, text) {
  const el = document.createElement(name);
  if (text !== undefined) el.textContent = text;
  return el;
}
function picker(title, items, selected, change) {
  const label = element("label", title);
  const select = element("select");
  select.append(new Option("—", ""));
  for (const value of items) select.append(new Option(labels[value] || value, value));
  select.value = selected ?? "";
  select.onchange = () => change(select.value);
  label.append(select);
  return label;
}
function devices(hass) {
  return Object.keys(hass?.states || {}).filter(id => id.startsWith("climate.") &&
    hass.states[id].attributes.panasonic_preset_fields).sort();
}
class RemoteEditor extends HTMLElement {
  setConfig(config) { this.config = config; this.render(); }
  set hass(value) { this.ha = value; this.render(); }
  render() {
    if (!this.config || !this.ha) return;
    this.replaceChildren(picker("分体空调 ", devices(this.ha), this.config.entity, entity => {
      if (!entity) return;
      this.config = {...this.config, entity};
      this.dispatchEvent(new CustomEvent("config-changed", {
        detail: {config: this.config}, bubbles: true, composed: true,
      }));
    }));
  }
}
class Remote extends HTMLElement {
  static getConfigElement() { return element(`${tag}-editor`); }
  static getStubConfig(hass) { return {entity: devices(hass)[0] || ""}; }
  getCardSize() { return 5; }
  setConfig(config) {
    if (config.entity && !/^climate\.[a-z0-9_]+$/.test(config.entity)) throw Error("请选择空调实体");
    this.entity = config.entity;
    this.draft = {};
    this.notice = "";
    this.render();
  }
  set hass(value) {
    const previous = this.state;
    this.ha = value;
    if (previous !== this.state || !this.shadowRoot) this.render();
  }
  get state() { return this.ha?.states[this.entity]; }
  change(key, value) {
    if (this.busy) return;
    if (key === "hvac_mode" && value === "off") this.draft = {};
    if (value === "") delete this.draft[key];
    else this.draft[key] = value;
    this.notice = "";
    this.render();
  }
  async apply() {
    const fields = this.state?.attributes.panasonic_preset_fields;
    if (this.busy || !fields || ["unavailable", "unknown"].includes(this.state.state) ||
        !Object.keys(this.draft).length || Object.keys(this.draft).some(k => !fields.includes(k))) return;
    const entity = this.entity;
    this.busy = true;
    this.render();
    try {
      await this.ha.callService("panasonic_smart_china", "apply_preset", {...this.draft}, {entity_id: entity});
      if (entity === this.entity) {
        this.draft = {};
        this.notice = "已发送，请核对设备状态";
      }
    } catch (err) {
      if (entity === this.entity) this.notice = err.message || "发送失败，请检查设备状态";
    } finally { this.busy = false; this.render(); }
  }
  render() {
    const root = this.shadowRoot || this.attachShadow({mode: "open"});
    const box = element("ha-card");
    root.replaceChildren(element("style", `
      ha-card{display:block;padding:20px;color:var(--primary-text-color)}
      h2{font:inherit;font-weight:600;font-size:18px;margin:0 0 4px}
      small{color:var(--secondary-text-color)}
      section{display:grid;grid-template-columns:repeat(auto-fit,minmax(116px,1fr));gap:12px;margin:18px 0}
      label{display:grid;gap:5px;font-size:13px}
      select,button{border:1px solid var(--divider-color);border-radius:12px;padding:11px;color:inherit;
        background:var(--card-background-color);font:inherit;cursor:pointer;min-width:0}
      button{width:100%;background:var(--primary-color);color:var(--text-primary-color,white)}
      button:disabled{opacity:.55;cursor:default}output{display:block;margin-top:8px;font-size:13px}
    `), box);
    const s = this.state;
    const fields = s?.attributes.panasonic_preset_fields;
    if (!fields) { box.textContent = "请在卡片配置中选择支持批量设置的松下分体空调"; return; }
    const a = s.attributes;
    box.append(element("h2", a.friendly_name || this.entity),
      element("small", `当前：${labels[s.state] || s.state} · 仅应用已选项，选择运行模式会开机`));
    const form = element("section");
    const control = (key, title, items) => {
      if (!fields.includes(key)) return;
      const label = picker(title, items, this.draft[key], v => this.change(key,
        v === "" ? "" : key === "temperature" ? Number(v) : key === "elec_heat" ? v === "true" : v));
      label.lastChild.disabled = this.busy || (key !== "hvac_mode" && this.draft.hvac_mode === "off");
      form.append(label);
    };
    control("hvac_mode", "运行模式", a.hvac_modes || []);
    const step = a.panasonic_step_c === 1 ? 1 : 0.5;
    control("temperature", "温度 °C", Array.from({length: 14 / step + 1}, (_, i) => 16 + step * i));
    control("fan_mode", "风速", a.fan_modes || []);
    control("vertical", "垂直扫风", ["方向1", "方向2", "方向3", "方向4", "方向5", "自动"]);
    control("horizontal", "水平扫风", ["最左", "偏左", "正对", "偏右", "最右", "自动"]);
    control("elec_heat", "电辅热（仅制热）", ["true", "false"]);
    const submit = element("button", this.busy ? "发送中…" : "应用设置");
    submit.disabled = this.busy || !Object.keys(this.draft).length || ["unavailable", "unknown"].includes(s.state);
    submit.onclick = () => this.apply();
    box.append(form, submit, element("output", this.notice));
  }
}
if (!customElements.get(tag)) {
  customElements.define(`${tag}-editor`, RemoteEditor);
  customElements.define(tag, Remote);
  (window.customCards ||= []).push({type: tag, name: "松下空调遥控器", description: "分体空调 · 一次应用多项设置"});
}
