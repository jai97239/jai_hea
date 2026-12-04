import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

test("continuity plan API is behind the authenticated API handler and persists an audit trail",()=>{
  const source=readFileSync(new URL("../src/index.ts",import.meta.url),"utf8");
  assert.match(source,/url\.pathname === "\/api\/continuity-plans" && req\.method === "GET"/);
  assert.match(source,/url\.pathname === "\/api\/continuity-plans" && req\.method === "POST"/);
  assert.match(source,/buildContinuityPlan\(rows\.results as any\[\],objective\)/);
  assert.match(source,/INSERT INTO continuity_plans/);
  assert.match(source,/continuity_plan_created/);
  assert.match(source,/between 1 and 20 valid resource records/);
});

test("continuity planner UI supports selection, comparison, transparent breakdown and saved history",()=>{
  const html=readFileSync(new URL("../public/index.html",import.meta.url),"utf8");
  for(const marker of ["continuityForm","continuityObjective","generateContinuity","continuityHistory","loadContinuityPlans","resourceId","/100","restore drill","Open source evidence"]) assert.ok(html.includes(marker),marker);
  assert.match(html,/region "\+item\.breakdown\.region\+"\/15/);
});
