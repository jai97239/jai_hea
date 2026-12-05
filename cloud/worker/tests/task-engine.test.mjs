import test from "node:test";
import assert from "node:assert/strict";
import { parseTaskPlan } from "../src/task-engine.ts";

test("parseTaskPlan accepts a bounded JSON plan", () => {
  const plan = parseTaskPlan('{"steps":[{"title":"Research options","objective":"Compare the official documentation and identify a verified option."}]}');
  assert.equal(plan.length, 1);
  assert.equal(plan[0].title, "Research options");
});

test("parseTaskPlan accepts fenced JSON", () => {
  const plan = parseTaskPlan('```json\n{"steps":[{"title":"Inspect code","objective":"Read the relevant source and report what it actually supports."}]}\n```');
  assert.equal(plan[0].title, "Inspect code");
});

test("parseTaskPlan rejects empty, oversized and incomplete plans", () => {
  assert.throws(() => parseTaskPlan("not json"));
  assert.throws(() => parseTaskPlan('{"steps":[]}'));
  assert.throws(() => parseTaskPlan('{"steps":[{"title":"Missing objective","objective":"short"}]}'));
  assert.throws(() => parseTaskPlan(JSON.stringify({steps:Array.from({length:5},(_,i)=>({title:"Step "+i,objective:"This objective is sufficiently long for a valid plan."}))})));
});
