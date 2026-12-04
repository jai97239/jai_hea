import test from "node:test";
import assert from "node:assert/strict";
import { evaluateLearningCycle } from "../src/learning-evaluation.ts";
import { readFileSync } from "node:fs";

const complete = {
  answer: "Experiment: compare two retrieval approaches. Measurable success criterion: improve citation accuracy to at least 90%.",
  searchCalls: 1,
  searchResults: 2,
  fetchedPages: 1,
  repoFilesRead: ["cloud/worker/src/agent.ts"],
  learningNotesSaved: 1
};

test("learning evaluation passes only when every evidence and quality requirement is met", () => {
  const result = evaluateLearningCycle(complete);
  assert.equal(result.score, 100);
  assert.equal(result.passed, true);
  assert.equal(result.checks.length, 6);
});

test("learning evaluation marks missing repository inspection as incomplete", () => {
  const result = evaluateLearningCycle({ ...complete, repoFilesRead: [] });
  assert.equal(result.passed, false);
  assert.equal(result.score, 83);
  assert.equal(result.checks.find(check => check.id === "repository_inspection").passed, false);
});

test("learning evaluation does not count search snippets as fetched source evidence", () => {
  const result = evaluateLearningCycle({ ...complete, fetchedPages: 0 });
  assert.equal(result.passed, false);
  assert.equal(result.checks.find(check => check.id === "source_fetch").passed, false);
});

test("learning evaluation does not pass if no new learning was persisted", () => {
  const result = evaluateLearningCycle({ ...complete, learningNotesSaved: 0 });
  assert.equal(result.passed, false);
  assert.equal(result.checks.find(check => check.id === "learning_persisted").passed, false);
});

test("learning evaluation requires an experiment and measurable criterion", () => {
  const result = evaluateLearningCycle({ ...complete, answer: "I read some articles and learned about the topic." });
  assert.equal(result.passed, false);
  assert.equal(result.checks.find(check => check.id === "experiment_defined").passed, false);
  assert.equal(result.checks.find(check => check.id === "measurable_criterion").passed, false);
});


test("dashboard status reports the actual three daily research cycles and provider cooldown", () => {
  const source = readFileSync(new URL("../src/index.ts", import.meta.url), "utf8");
  const html = readFileSync(new URL("../public/index.html", import.meta.url), "utf8");
  assert.match(source, /09:00, 15:00 and 20:00 IST \(three daily cycles\)/);
  assert.match(source, /provider_cooldowns/);
  assert.match(source, /provider_health:/);
  assert.match(html, /id="apiStatusBadge"/);
  assert.match(html, /AI rate-limited/);
  assert.doesNotMatch(source, /Every two hours/);
  assert.doesNotMatch(source, /Every 15 minutes/);
});


test("learning evaluation fails when search runs but returns no usable results", () => {
  const result = evaluateLearningCycle({ ...complete, searchResults: 0 });
  assert.equal(result.passed, false);
  assert.equal(result.checks.find(check => check.id === "web_research").passed, false);
});
