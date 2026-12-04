import test from "node:test";
import assert from "node:assert/strict";
import { scoreCloudResource, buildContinuityPlan } from "../src/continuity.ts";

const now=new Date("2026-12-04T12:00:00.000Z");
const resource=(overrides={})=>({
  id:"11111111-1111-4111-8111-111111111111",provider:"Provider A",service:"Compute",
  category:"compute",pricing_model:"always_free",free_limit:"100k requests",
  region:"Asia",billing_required:0,idle_policy:"Scales to zero",
  portability:"Container export",source_url:"https://docs.example.com/pricing",
  verified_at:"2026-11-20T00:00:00.000Z",notes:"",...overrides
});

test("resource score is transparent, bounded and rewards complete fresh always-free evidence",()=>{
  const scored=scoreCloudResource(resource(),now);
  assert.equal(scored.score,100);
  assert.deepEqual(scored.breakdown,{pricing:30,billing:10,region:15,idle:10,portability:15,evidence:20});
  assert.ok(scored.score>=0&&scored.score<=100);
});

test("trial, billing and stale evidence reduce score and explain risks",()=>{
  const scored=scoreCloudResource(resource({pricing_model:"trial_credit",billing_required:1,verified_at:"2025-01-01T00:00:00.000Z",region:"",idle_policy:"",portability:""}),now);
  assert.equal(scored.score,16);
  assert.ok(scored.risks.some(x=>x.includes("temporary")));
  assert.ok(scored.risks.some(x=>x.includes("Billing")));
  assert.ok(scored.risks.some(x=>x.includes("older than one year")));
});

test("continuity plan selects a distinct-provider same-category backup and preserves gaps",()=>{
  const plan=buildContinuityPlan([
    resource(),
    resource({id:"22222222-2222-4222-8222-222222222222",provider:"Provider B",service:"Compute Backup",pricing_model:"paid",billing_required:1})
  ],"Keep service available",now);
  assert.equal(plan.primary.resource.provider,"Provider A");
  assert.equal(plan.backup.resource.provider,"Provider B");
  assert.equal(plan.objective,"Keep service available");
  assert.ok(plan.steps.some(x=>x.includes("restore drill")));
  assert.ok(plan.limitations.some(x=>x.includes("does not provision")));
});

test("same-provider resource is not falsely presented as independent backup",()=>{
  const plan=buildContinuityPlan([
    resource(),
    resource({id:"22222222-2222-4222-8222-222222222222",provider:"Provider A",service:"Second instance"})
  ],"Continuity",now);
  assert.equal(plan.backup,null);
  assert.ok(plan.gaps.some(x=>x.includes("independent-provider backup")));
});
