const fs = require("node:fs");
const { Script } = require("node:vm");

const html = fs.readFileSync("static/index.html", "utf8");
const scripts = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script\s*>/gi)]
  .filter(([tag]) => !/\bsrc\s*=/i.test(tag));

if (scripts.length === 0) {
  throw new Error("No inline scripts found in static/index.html");
}

scripts.forEach(([, source], index) => {
  new Script(source, { filename: `static/index.html#script-${index + 1}` });
});

const realtimeJs = fs.readFileSync("static/realtime-voice.js", "utf8");
new Script(realtimeJs, { filename: "static/realtime-voice.js" });

console.log(`Validated ${scripts.length} inline script(s) and static/realtime-voice.js.`);
