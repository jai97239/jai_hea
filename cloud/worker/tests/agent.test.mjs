import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  decodeHtml,
  buildMemorySearchQuery,
  isFreeModelId,
  buildFreeModelSelection,
  parseRetryAfterSeconds,
  isSafeMemoryContent,
  enabledModelProviders,
  isTavilyEnabled,
  normalizeCalls,
  publicHttpsUrl,
  parseDuckDuckGoResults,
  taskKind
} from "../src/agent.ts";

test("memory full-text query is tokenized, bounded and safely quoted", () => {
  assert.equal(
    buildMemorySearchQuery("ATLAS cloud project project"),
    '"atlas" OR "cloud" OR "project"'
  );
  assert.equal(buildMemorySearchQuery("a an the"), "");
  assert.ok(buildMemorySearchQuery("ATLAS cloud project research architecture").split(" OR ").length <= 8);
});

test("task router separates coding, research, and general work", () => {
  assert.equal(taskKind("Build and debug a TypeScript website"), "coding");
  assert.equal(taskKind("Research current AI coding competitors"), "research");
  assert.equal(taskKind("Explain how a database index works"), "general");
});

test("free-only model policy rejects paid or ambiguous model identifiers", () => {
  assert.equal(isFreeModelId("openrouter/free"), true);
  assert.equal(isFreeModelId("qwen/qwen3.8-27b:free"), true);
  assert.equal(isFreeModelId("nvidia/nemotron-3-ultra-550b-a55b:free"), true);
  assert.equal(isFreeModelId("recursive/flint-v1.0:free"), true);
  assert.equal(isFreeModelId("baidu/ernie-5.5-flash-preview:free"), true);
  assert.equal(isFreeModelId("openai/gpt-oss-120b"), false);
  assert.equal(isFreeModelId("openai/gpt-oss-20b"), false);
  assert.equal(isFreeModelId("  vendor/model:FREE "), true);
});

test("OpenRouter free routing preserves configured fallbacks for every primary route", () => {
  assert.deepEqual(buildFreeModelSelection("openrouter/free", "vendor/one:free,vendor/two:free"), {
    models: ["openrouter/free", "vendor/one:free", "vendor/two:free"]
  });
  assert.deepEqual(buildFreeModelSelection("vendor/paid", "vendor/paid-fallback"), {
    model: "openrouter/free"
  });
  assert.deepEqual(buildFreeModelSelection("vendor/primary:free", "vendor/primary:free,vendor/fallback:free"), {
    models: ["vendor/primary:free", "vendor/fallback:free"]
  });
});

test("provider Retry-After supports seconds and HTTP dates", () => {
  assert.equal(parseRetryAfterSeconds("45", 0), 45);
  assert.equal(parseRetryAfterSeconds("Wed, 21 Oct 2015 07:28:00 GMT", Date.parse("Wed, 21 Oct 2015 07:27:00 GMT")), 60);
  assert.equal(parseRetryAfterSeconds(null, 0), null);
  assert.equal(parseRetryAfterSeconds("not-a-date", 0), null);
});

test("OpenRouter rate limits are persisted and surfaced as a recoverable API status", () => {
  const agent = readFileSync(new URL("../src/agent.ts", import.meta.url), "utf8");
  const api = readFileSync(new URL("../src/index.ts", import.meta.url), "utf8");
  assert.match(agent, /provider_cooldowns/);
  assert.ok(agent.includes("cooldown ${seconds}s"));
  assert.match(agent, /Retry-After/);
  assert.match(api, /AI_PROVIDER_RATE_LIMITED/);
  assert.match(api, /temporarily rate-limited/);
});

test("zero-spend default only enables the OpenRouter Free router", () => {
  assert.deepEqual(enabledModelProviders({
    OPENROUTER_API_KEY: "free-key",
    GROQ_API_KEY: "optional-key",
    AI: {},
    ATLAS_ALLOW_GROQ_FREE: "false",
    ATLAS_ALLOW_WORKERS_AI: "false"
  }), ["OpenRouter Free"]);
  assert.equal(isTavilyEnabled({ TAVILY_API_KEY: "optional-key", ATLAS_ALLOW_TAVILY_FREE: "false" }), false);
});

test("optional inference/search providers require explicit owner opt-in", () => {
  assert.deepEqual(enabledModelProviders({
    OPENROUTER_API_KEY: "free-key",
    GROQ_API_KEY: "groq-free-key",
    AI: {},
    ATLAS_ALLOW_GROQ_FREE: "true",
    ATLAS_ALLOW_WORKERS_AI: "true"
  }), ["OpenRouter Free", "Groq (opt-in)", "Cloudflare Workers AI (opt-in)"]);
  assert.equal(isTavilyEnabled({ TAVILY_API_KEY: "tavily-free-key", ATLAS_ALLOW_TAVILY_FREE: "true" }), true);
});

test("normalizes OpenAI-compatible tool calls", () => {
  const calls = normalizeCalls([{
    id: "call-1",
    type: "function",
    function: { name: "web_search", arguments: "{\"query\":\"Cloudflare Workers limits\"}" }
  }]);
  assert.deepEqual(calls, [{
    id: "call-1",
    name: "web_search",
    arguments: { query: "Cloudflare Workers limits" }
  }]);
});

test("normalizes Cloudflare native tool calls", () => {
  const calls = normalizeCalls([{ name: "save_memory", arguments: { kind: "project", content: "ATLAS runs cloud-first" } }]);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].name, "save_memory");
  assert.equal(calls[0].arguments.kind, "project");
});

test("rejects malformed tool-call arguments without executing anything", () => {
  const calls = normalizeCalls([{ id: "bad", function: { name: "web_search", arguments: "not-json" } }]);
  assert.deepEqual(calls[0].arguments, {});
});

test("memory policy permits durable project facts but rejects secrets and sensitive data", () => {
  assert.equal(isSafeMemoryContent("ATLAS uses a cloud-first Worker and D1 architecture."), true);
  assert.equal(isSafeMemoryContent("My API key is abc123"), false);
  assert.equal(isSafeMemoryContent("My OTP is 123456"), false);
  assert.equal(isSafeMemoryContent("My medical diagnosis is ..."), false);
  assert.equal(isSafeMemoryContent(""), false);
  assert.equal(isSafeMemoryContent("x".repeat(1001)), false);
});

test("HTML entity decoding handles common and numeric entities", () => {
  assert.equal(decodeHtml("ATLAS &amp; agents &#39;work&#39; &#x41;"), "ATLAS & agents 'work' A");
});

test("page reader accepts public HTTPS URLs", () => {
  const url = publicHttpsUrl("https://example.com/research?q=agents");
  assert.equal(url.protocol, "https:");
  assert.equal(url.hostname, "example.com");
});

test("page reader rejects non-HTTPS, local and private-address URLs", () => {
  for (const url of [
    "http://example.com",
    "https://localhost",
    "https://service.local",
    "https://127.0.0.1",
    "https://10.10.0.5",
    "https://169.254.169.254",
    "https://192.168.1.1",
    "https://[::1]",
    "https://example.com:8443"
  ]) {
    assert.throws(() => publicHttpsUrl(url), undefined, url);
  }
});


test("learning capture is part of the persistent research toolchain", async () => {
  const content = readFileSync(new URL("../src/agent.ts", import.meta.url), "utf8");
  assert.match(content, /save_learning/);
  assert.match(content, /Evidence source:/);
  assert.match(content, /source URL successfully fetched with web_fetch during this run/);
});


test("repository reader is pinned, bounded and strictly read-only", () => {
  const source = readFileSync(new URL("../src/agent.ts", import.meta.url), "utf8");
  assert.match(source, /name: "repo_read_file"/);
  assert.match(source, /atlas-release-validation/);
  assert.match(source, /Repository read budget reached \(10 files per run\)/);
  assert.match(source, /allowedPaths\.has\(path\)/);
  assert.match(source, /fetchRepoFile\(path\)/);
  assert.match(source, /verified blob SHA/);
  assert.doesNotMatch(source, /GITHUB_TOKEN|ATLAS_GITHUB_TOKEN/);
});

test("code proposal tool stores proposals but does not execute or publish them", () => {
  const source = readFileSync(new URL("../src/agent.ts", import.meta.url), "utf8");
  assert.match(source, /name: "propose_code_change"/);
  assert.match(source, /INSERT INTO code_proposals/);
  assert.match(source, /No GitHub file, branch, pull request, test runner, or deployment was changed/);
  assert.match(source, /protectedContent/);
  assert.match(source, /repoFileShas\.get\(targetPath\) !== baseSha/);
  assert.match(source, /singleFilePatch/);
  assert.match(source, /!\/\^\[a-f0-9\]\{40\}\$\/i\.test\(baseSha\)/);
});

test("code proposal API is owner-authenticated and review is status-limited", () => {
  const source = readFileSync(new URL("../src/index.ts", import.meta.url), "utf8");
  assert.match(source, /url\.pathname === "\/api\/code-proposals"/);
  assert.match(source, /body\.status === "approved" \|\| body\.status === "rejected"/);
  assert.match(source, /status='pending'/);
  assert.match(source, /code_proposal_reviewed/);
});

test("code proposal schema preserves patch evidence and review audit fields", () => {
  const sql = readFileSync(new URL("../migrations/0003_code_proposals.sql", import.meta.url), "utf8");
  for (const field of ["base_sha", "patch", "rationale", "test_plan", "risk_level", "status", "reviewed_at", "review_note"]) {
    assert.match(sql, new RegExp(field));
  }
  assert.match(sql, /CHECK \(status IN \('pending','approved','rejected'\)\)/);
});


test("repository reader follows GitHub API redirects supported by Workers fetch", () => {
  const source = readFileSync(new URL("../src/agent.ts", import.meta.url), "utf8");
  const reader = source.slice(source.indexOf("async function fetchRepoFile"), source.indexOf("async function recall"));
  assert.match(reader, /redirect:\s*"follow"/);
  assert.doesNotMatch(reader, /redirect:\s*"error"/);
});


test("independent learning engine rotates curriculum with a bounded daily budget", () => {
  const source = readFileSync(new URL("../src/continuous.ts", import.meta.url), "utf8");
  assert.match(source, /learningTopics/);
  assert.match(source, /repo_read_file/);
  assert.match(source, /web_search and web_fetch/);
  assert.match(source, /save_learning/);
  assert.match(source, /cyclesToday >= 3/);
  assert.match(source, /total_cycles=total_cycles\+1/);
  assert.match(source, /2 \* 60 \* 60 \* 1000/);
  assert.match(source, /learning_saved/);
  assert.match(source, /STRUCTURE 3: cloud-native continuity/);
  assert.match(source, /cloud infrastructure scout/);
  assert.match(source, /always-free quotas from trials/);
  assert.match(source, /owner approval/);
  assert.match(source, /shutdown evasion/);
});


test("independent learning migration persists curriculum rotation and daily budget state", () => {
  const sql = readFileSync(new URL("../migrations/0004_independent_learning.sql", import.meta.url), "utf8");
  for (const field of ["run_date", "cycles_today", "last_topic", "total_cycles"]) assert.match(sql, new RegExp(field));
});


test("cloud resource registry schema separates free quotas from trial credits and records evidence", () => {
  const sql = readFileSync(new URL("../migrations/0008_cloud_resources.sql", import.meta.url), "utf8");
  for (const field of ["provider", "service", "category", "pricing_model", "free_limit", "region", "billing_required", "idle_policy", "portability", "source_url", "verified_at", "notes"]) {
    assert.match(sql, new RegExp(field));
  }
  assert.match(sql, /'always_free','trial_credit','paid','unknown'/);
  assert.match(sql, /CHECK\(billing_required IN \(0,1\)\)/);
});

test("cloud resource API is owner-authenticated and validates source-backed records", () => {
  const source = readFileSync(new URL("../src/index.ts", import.meta.url), "utf8");
  assert.match(source, /url.pathname === "\/api\/cloud-resources" && req.method === "GET"/);
  assert.match(source, /url.pathname === "\/api\/cloud-resources" && req.method === "POST"/);
  assert.match(source, /source.protocol !== "https:"/);
  assert.match(source, /always_free/);
  assert.match(source, /trial_credit/);
  assert.match(source, /INSERT INTO cloud_resources/);
  assert.match(source, /cloud_resource_added/);
});

test("cloud resource planner renders owner-entered records without provisioning or migration actions", () => {
  const html = readFileSync(new URL("../public/index.html", import.meta.url), "utf8");
  assert.match(html, /data-view="cloud"/);
  assert.match(html, /view-cloud/);
  assert.match(html, /cloudResourceForm/);
  assert.match(html, /loadCloudResources/);
  assert.match(html, /Open official source/);
  assert.doesNotMatch(html, /provisionResource|migrateInfrastructure|copyCloudData/);
});


test("DuckDuckGo parser handles standard and lite result links plus redirect URLs", () => {
  const html = `
    <div class="result results_links">
      <a class="result__a" href="https://duckduckgo.com/l/?uddg=https%3A%2F%2Fdocs.example.com%2Fpricing">Official pricing docs</a><div class="result__snippet">Primary pricing details</div>
      <a class="result-link" rel="nofollow" href="https://docs.example.com/free-tier">Lite free tier docs</a>
      <a class="result-link" href="https://docs.example.com/free-tier">Duplicate result</a>
    </div>`;
  const results = parseDuckDuckGoResults(html);
  assert.equal(results.length, 2);
  assert.equal(results[0].url, "https://docs.example.com/pricing");
  assert.equal(results[0].title, "Official pricing docs");
  assert.equal(results[0].snippet, "Primary pricing details");
  assert.equal(results[1].url, "https://docs.example.com/free-tier");
});

test("DuckDuckGo parser rejects unrelated links and empty challenge pages", () => {
  assert.deepEqual(parseDuckDuckGoResults('<a href="https://example.com">ordinary link</a><div>captcha</div>'), []);
});

test("learning storage requires a successfully fetched page, not merely a search result", () => {
  const source = readFileSync(new URL("../src/agent.ts", import.meta.url), "utf8");
  assert.match(source, /fetchedPageUrls\.includes\(sourceUrl\)/);
  assert.match(source, /search-result snippets alone are not evidence/);
  assert.match(source, /fetchedPageUrls\.push\(page\.url\)/);
});

test("agent reports actual evidence counters for independent evaluation", () => {
  const source = readFileSync(new URL("../src/agent.ts", import.meta.url), "utf8");
  assert.match(source, /repoFilesRead\.push\(path\)/);
  assert.match(source, /learningNotesSaved \+= Number\(learningWrite\.meta\?\.changes \|\| 0\)/);
  assert.match(source, /evidence: \{ searchCalls, searchResults, fetchedPages: fetchedPageUrls\.length, repoFilesRead, learningNotesSaved \}/);
  assert.match(source, /slice\(0, 18000\)/);
});


test("plain scheduled reports disable tool calling so reports cannot terminate on ignored tool requests", () => {
  const source = readFileSync(new URL("../src/agent.ts", import.meta.url), "utf8");
  assert.match(source, /callModel\(env, messages as Message\[\], task, false\)/);
  assert.match(source, /allowTools \? \{ tools: toolDefinitions/);
  assert.match(source, /allowTools \? \{ tools: toolDefinitions\.map/);
});
