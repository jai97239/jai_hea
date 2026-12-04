import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

test("unexpected API failures return a request ID and keep detailed diagnostics server-side", () => {
  const source = readFileSync(new URL("../src/index.ts", import.meta.url), "utf8");
  assert.match(source, /const requestId = crypto\.randomUUID\(\)/);
  assert.match(source, /request_id: requestId/);
  assert.match(source, /error_name: errorName/);
  assert.match(source, /error_message: errorMessage\.slice\(0, 1200\)/);
  assert.match(source, /INSERT INTO agent_events\(event_type,detail,created_at\) VALUES\('request_failure',\?,\?\)/);
  assert.match(source, /ATLAS could not persist request diagnostic/);
  assert.match(source, /code:providerRateLimited \? "AI_PROVIDER_RATE_LIMITED" : "ATLAS_REQUEST_FAILED"/);
  assert.match(source, /retryable:/);
  assert.doesNotMatch(source, /json\(\{error:errorMessage/);
});


test("owner activity feed renders bounded request failure details", () => {
  const html = readFileSync(new URL("../public/index.html", import.meta.url), "utf8");
  assert.match(html, /e\.event_type==="request_failure"/);
  assert.match(html, /p\.error_name,p\.error_message/);
  assert.match(html, /join\(": "\)\.slice\(0,180\)/);
});