import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

test("cloud research prompt requires strict zero-cost eligibility and excludes billing, cards, trials and overages",()=>{
  const source=readFileSync(new URL("../src/index.ts",import.meta.url),"utf8");
  for(const marker of ["STRICT ZERO-COST ONLY policy","no billing account is required","no credit/debit card or payment method is required","no trial credits","no automatic paid overage","payment_method_required","overage_can_bill","trial_or_credit_based","free_only_eligible","evidence_excerpt"]) assert.ok(source.includes(marker),marker);
});

test("research only persists candidates with every zero-cost flag false and an exact fetched-source excerpt",()=>{
  const source=readFileSync(new URL("../src/index.ts",import.meta.url),"utf8");
  for(const marker of ['pricing === "always_free"','item.billing_required === false','item.payment_method_required === false','item.overage_can_bill === false','item.trial_or_credit_based === false','item.free_only_eligible === true','evidenceText.toLowerCase().includes(evidenceExcerpt.toLowerCase())','!zeroCostEligible']) assert.ok(source.includes(marker),marker);
});

test("approval is server-blocked unless strict zero-cost flags and evidence are present",()=>{
  const source=readFileSync(new URL("../src/index.ts",import.meta.url),"utf8");
  const guard=source.indexOf('Blocked: this resource has not passed every strict zero-cost eligibility check.');
  const insert=source.indexOf('INSERT INTO cloud_resources(id,provider,service,category,pricing_model,free_limit,region,billing_required,idle_policy,portability,source_url,verified_at,notes,created_at,updated_at)',guard);
  assert.ok(guard>=0);
  assert.ok(insert>guard);
});

test("legacy suggestions default to ineligible until re-researched",()=>{
  const sql=readFileSync(new URL("../migrations/0011_strict_free_only_research.sql",import.meta.url),"utf8");
  assert.match(sql,/payment_method_required INTEGER NOT NULL DEFAULT 1/);
  assert.match(sql,/overage_can_bill INTEGER NOT NULL DEFAULT 1/);
  assert.match(sql,/trial_or_credit_based INTEGER NOT NULL DEFAULT 1/);
  assert.match(sql,/free_only_eligible INTEGER NOT NULL DEFAULT 0/);
  assert.match(sql,/evidence_excerpt TEXT NOT NULL DEFAULT ''/);
});

test("dashboard explains zero-cost rules, displays evidence and disables approval for ineligible suggestions",()=>{
  const html=readFileSync(new URL("../public/index.html",import.meta.url),"utf8");
  for(const marker of ["FREE-ONLY MODE","Payment method: No","Billable overage: No","Official-source evidence","strict zero-cost checks have not passed"]) assert.ok(html.includes(marker),marker);
});
