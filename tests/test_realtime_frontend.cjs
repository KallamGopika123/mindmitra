const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

// Load static/realtime-voice.js inside a minimal browser sandbox
const code = fs.readFileSync("static/realtime-voice.js", "utf8");
const timers = [];
const sandbox = {
  window: {
    isSecureContext: true,
    location: { hostname: "127.0.0.1" },
    setInterval: (fn, ms) => { timers.push({ fn, ms }); return timers.length; },
    clearInterval: () => {},
    setTimeout: (fn, ms) => { fn(); return 1; },
    clearTimeout: () => {},
  },
  AbortController: class { constructor() { this.signal = {}; } abort() {} },
  fetch: async () => ({ ok: false, status: 403, json: async () => ({}) }),
  console,
};
vm.runInNewContext(code, sandbox);

const { MindMitraVoiceController, formatDuration, extractCallIdFromLocation } = sandbox.window.MindMitraVoice;

assert.equal(formatDuration(0), "00:00");
assert.equal(formatDuration(65), "01:05");
assert.equal(formatDuration(600), "10:00");
assert.equal(extractCallIdFromLocation("https://api.openai.com/v1/realtime/calls/call_abc123"), "call_abc123");
assert.equal(extractCallIdFromLocation("/v1/realtime/calls/call_xyz?foo=bar"), "call_xyz");

// Verify preview state transitions: idle -> connecting -> listening -> speaking -> muted -> crisis
const phases = [];
const captions = [];
let crisisCalled = false;
const ctrl = new MindMitraVoiceController({
  translate: (k) => k,
  getCrisisText: () => "Call 14416",
  onStateChange: (s) => phases.push(s.phase),
  onCaption: (role, text) => captions.push({ role, text }),
  onClearCaptions: () => { captions.length = 0; },
  onCrisis: () => { crisisCalled = true; },
});

ctrl.startPreview();
assert.ok(phases.includes("connecting"));
assert.ok(phases.includes("listening"));

ctrl.simulateTurn();
assert.ok(phases.includes("speaking"));
assert.equal(captions.length, 2);

ctrl.toggleMute();
assert.equal(ctrl.state.muted, true);
ctrl.toggleMute();
assert.equal(ctrl.state.muted, false);

ctrl.simulateCrisisStop();
assert.equal(crisisCalled, true);
assert.equal(ctrl.state.phase, "crisis");
assert.equal(captions.length, 0);

console.log("Frontend Realtime voice controller tests passed.");
