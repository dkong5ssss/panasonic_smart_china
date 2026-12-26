// Run locally with node --test tests/remote-card.test.cjs. No third-party packages.
const test = require("node:test");
const assert = require("node:assert/strict");
const tags = new Map();
global.customElements = { define: (k, v) => tags.set(k, v), get: k => tags.get(k) };
global.window = {};
global.HTMLElement = class {};
require("../custom_components/panasonic_smart_china/frontend/panasonic-remote.js");

test("Only explicit settings submitted; no stale edits on device change", async () => {
  const Remote = tags.get("panasonic-remote");
  const card = new Remote();
  const calls = [];
  card.render = () => {};
  card.setConfig({ entity: "climate.study" });
  card.hass = {
    services: {panasonic_smart_china: {apply_preset: {}}},
    states: {"climate.study": {state: "cool", attributes: {panasonic_preset_fields: ["temperature", "hvac_mode"]}}},
    callService: async (...args) => calls.push(args),
  };
  card.change("temperature", 22);
  assert.equal(calls.length, 0);
  card.change("hvac_mode", "off");
  await card.apply();
  assert.deepEqual(calls, [["panasonic_smart_china", "apply_preset", {hvac_mode: "off"}, {entity_id: "climate.study"}]]);
  card.change("temperature", 22);
  card.setConfig({entity: "climate.bed"});
  await card.apply();
  assert.equal(calls.length, 1);
  assert.throws(() => card.setConfig({entity: "light.other"}));
});
