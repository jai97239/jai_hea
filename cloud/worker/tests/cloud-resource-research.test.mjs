import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

test("cloud resource research is owner-authenticated and stores suggestions separately from inventory",()=>{
  const source=readFileSync(new URL("../src/index.ts",import.meta.url),"utf8");
  assert.match(source,/if \(!\(await authorized\(req,env\)\)\)/);
  assert.match(source,/\/api\/cloud-resource-research/);
  assert.match(source,/\/api\/cloud-resource-suggestions/);
  assert.match(source,/INSERT INTO cloud_resource_suggestions/);
  assert.match(source,/source_url MUST exactly match/i);
  assert.match(source,/cloud_resource_suggestion_approved/);
  assert.match(source,/cloud_resource_suggestion_rejected/);
});

test("suggestion approval checks duplicates and only then inserts an inventory record",()=>{
  const source=readFileSync(new URL("../src/index.ts",import.meta.url),"utf8");
  const duplicate=source.indexOf("const duplicate=await env.DB.prepare(\"SELECT id FROM cloud_resources WHERE lower(provider)=lower(?) AND lower(service)=lower(?) LIMIT 1\")");
  const insert=source.indexOf("INSERT INTO cloud_resources(id,provider,service,category,pricing_model,free_limit,region,billing_required,idle_policy,portability,source_url,verified_at,notes,created_at,updated_at)",duplicate);
  assert.ok(duplicate>=0);
  assert.ok(insert>duplicate);
});

test("research suggestion migration constrains categories, pricing and review status",()=>{
  const sql=readFileSync(new URL("../migrations/0010_cloud_resource_suggestions.sql",import.meta.url),"utf8");
  for(const value of ["compute","storage","database","inference","hosting","network","backup","other"]) assert.ok(sql.includes(value));
  for(const value of ["always_free","trial_credit","paid","unknown","pending","approved","rejected"]) assert.ok(sql.includes(value));
});

test("dashboard offers research, evidence review, and explicit approve/reject actions",()=>{
  const html=readFileSync(new URL("../public/index.html",import.meta.url),"utf8");
  for(const marker of ["researchCloudResources","Review source documentation","Approve & add to inventory","Reject","/api/cloud-resource-suggestions"]) assert.ok(html.includes(marker),marker);
});
