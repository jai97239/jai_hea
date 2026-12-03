import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const html = readFileSync(new URL("../public/index.html", import.meta.url), "utf8");
const start = html.indexOf("<script>");
const end = html.indexOf("</script>", start);
assert.notEqual(start, -1, "console application script exists");
assert.notEqual(end, -1, "console application script closes");
assert.equal(html.indexOf("<script>", start + 1), -1, "console should have one inline application script");
new vm.Script(html.slice(start + 8, end), { filename: "atlas-web-console.js" });
for (const marker of ['id="loginForm"', "/api/login", "/api/auth/session", 'credentials:"same-origin"', "SpeechRecognition", "webkitSpeechRecognition", 'id="emergencyButton"', "/api/control/emergency-stop", "/api/control/resume"]) {
  assert.ok(html.includes(marker), "missing required console feature: " + marker);
}
assert.ok(!html.includes("localStorage") && !html.includes("sessionStorage"), "credentials must not be stored in browser storage");
console.log("ATLAS web console syntax and security smoke checks passed.");
