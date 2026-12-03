import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const html = readFileSync(new URL("../public/index.html", import.meta.url), "utf8");
const scripts = [...html.matchAll(/<script>([\\s\\S]*?)<\\/script>/gi)];
assert.equal(scripts.length, 1, "console should have one inline application script");
new vm.Script(scripts[0][1], { filename: "atlas-web-console.js" });
assert.match(html, /id="loginForm"/, "owner login form is present");
assert.match(html, /__Host-atlas_session|api\\/login/, "browser login flow is present");
assert.match(html, /api\\/auth\\/session/, "session restoration is present");
assert.match(html, /credentials:"same-origin"/, "browser must use same-origin secure cookies");
assert.doesNotMatch(html, /localStorage|sessionStorage/, "long-lived credentials must not be stored in browser storage");
assert.match(html, /SpeechRecognition|webkitSpeechRecognition/, "opt-in browser speech input is present");
assert.match(html, /getUserMedia|SpeechRecognition|webkitSpeechRecognition/, "voice must use an explicit browser capability");
console.log("ATLAS web console syntax and security smoke checks passed.");
