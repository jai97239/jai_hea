import { runAgent, runModel } from "./agent";
import type { Env } from "./types";

export async function runResearchCycle(env: Env) {
  const control = await env.DB.prepare("SELECT enabled FROM system_control WHERE id=1").first<{enabled:number}>();
  if (!control || Number(control.enabled) !== 1) return;
  // Atomically claim this scheduled slot. Duplicate Cron deliveries cannot run two
  // research cycles for the same focus at once. A four-hour minimum interval preserves
  // most free-model request capacity for interactive sessions.
  const now = new Date().toISOString();
  const nextRun = new Date(Date.now() + 4 * 60 * 60 * 1000).toISOString();
  const focus = await env.DB.prepare(
    "UPDATE focus_sessions SET next_run_at=? WHERE id=1 AND active=1 AND (next_run_at IS NULL OR next_run_at <= ?) RETURNING goal"
  ).bind(nextRun, now).first<{goal:string}>();
  if (!focus) return;
  const notes = await env.DB.prepare("SELECT finding FROM research_notes WHERE focus_goal=? ORDER BY id DESC LIMIT 12")
    .bind(focus.goal).all<{finding:string}>();
  const previous = (notes.results || []).reverse().map(x => x.finding).join("\n\n").slice(-12000);
  const task = "Research goal: " + focus.goal + "\n\nPrevious work:\n" + (previous || "No previous work.") + "\n\nPerform one useful research cycle. Choose the most valuable unresolved question, research it using available web search, compare evidence, record source URLs, dates and uncertainty, avoid repeating prior work, and state the next best question. Do not perform external side effects. Return New findings, Evidence and URLs, Confidence, Next step.";
  const result = await runAgent(env, task, "continuous-" + Date.now());
  const postResearchControl = await env.DB.prepare("SELECT enabled FROM system_control WHERE id=1").first<{enabled:number}>();
  if (!postResearchControl || Number(postResearchControl.enabled) !== 1) return;
  const sourceText = (result.sources || []).map((s:any) => (s.title || "Source") + ": " + (s.url || "")).join("\n");
  const fullFinding = result.answer + "\n\nSources captured:\n" + sourceText;
  await env.DB.prepare("INSERT INTO research_notes(finding,sources,provider,focus_goal,created_at) VALUES(?,?,?,?,?)")
    .bind(fullFinding.slice(0,18000), JSON.stringify(result.sources || []), result.provider, focus.goal, new Date().toISOString()).run();
  await env.DB.prepare("UPDATE focus_sessions SET updated_at=? WHERE id=1 AND active=1")
    .bind(new Date().toISOString()).run();
  await env.DB.prepare("INSERT INTO agent_events(event_type,detail,created_at) VALUES(?,?,?)")
    .bind("research_cycle", JSON.stringify({provider:result.provider,steps:result.steps}), new Date().toISOString()).run();
}

export async function writeNightlyReport(env: Env) {
  const control = await env.DB.prepare("SELECT enabled FROM system_control WHERE id=1").first<{enabled:number}>();
  if (control && Number(control.enabled) !== 1) return;
  const notes = await env.DB.prepare("SELECT finding,sources,provider,created_at FROM research_notes WHERE created_at >= ? ORDER BY id ASC")
    .bind(new Date(Date.now()-24*60*60*1000).toISOString()).all<{finding:string;sources:string;provider:string;created_at:string}>();
  if (!notes.results?.length) return;
  const body = notes.results.map((x,i) => "Cycle " + (i+1) + " / " + x.created_at + " / " + x.provider + "\n" + x.finding + "\nSources: " + x.sources).join("\n\n");
  const result = await runModel(env, [
    {role:"system",content:"Write a concise evidence-led nightly report. Separate verified facts from hypotheses. Never invent results."},
    {role:"user",content:"Summarize today's research. Include source links present in notes, uncertainty, failures, progress and best next steps.\n\n"+body}
  ]);
  const postReportControl = await env.DB.prepare("SELECT enabled FROM system_control WHERE id=1").first<{enabled:number}>();
  if (!postReportControl || Number(postReportControl.enabled) !== 1) return;
  const day = new Date().toISOString().slice(0,10);
  await env.DB.prepare("INSERT INTO daily_reports(report_date,summary,created_at) VALUES(?,?,?) ON CONFLICT(report_date) DO UPDATE SET summary=excluded.summary,created_at=excluded.created_at")
    .bind(day,result.text,new Date().toISOString()).run();
  await env.DB.prepare("INSERT INTO memories(kind,content,source,created_at) VALUES(?,?,?,?)")
    .bind("daily_research",result.text,"ATLAS nightly report",new Date().toISOString()).run();
}
