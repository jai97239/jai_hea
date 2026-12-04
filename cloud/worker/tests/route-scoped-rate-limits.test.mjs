import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

test("rate limits are isolated by client, endpoint, and HTTP method",()=>{
  const source=readFileSync(new URL("../src/index.ts",import.meta.url),"utf8");
  assert.match(source,/const routeKey = path \+ ":" \+ req\.method\.toUpperCase\(\)/);
  assert.match(source,/ip \+ "\\|" \+ routeKey/);
  assert.match(source,/routeKey === "\/api\/cloud-resource-research:POST" \? 2/);
  assert.match(source,/routeKey === "\/api\/agent:POST" \? 12/);
  assert.match(source,/routeKey === "\/api\/tasks:GET" \? 120/);
});


test("login route uses the same path/method key shape as the limiter",()=>{
  const source=readFileSync(new URL("../src/index.ts",import.meta.url),"utf8");
  assert.match(source,/enforceRateLimit\(req,env,url\.pathname\)/);
  assert.doesNotMatch(source,/enforceRateLimit\(req,env,url\.pathname \+ ":" \+ req\.method\)/);
});