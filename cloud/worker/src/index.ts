import { WorkflowEntrypoint } from "cloudflare:workers";
import type { WorkflowEvent, WorkflowStep } from "cloudflare:workers";
import type { Env } from "./types";
export type { Env } from "./types";
import { runAgent, runModel, isSafeMemoryContent } from "./agent";
const json = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
function cors(req: Request, env: Env, response: Response) {
  const origin = req.headers.get("Origin") || "";
  const allowed = env.ALLOWED_ORIGIN || "";
  const headers = new Headers(response.headers);
  if (origin && allowed && origin === allowed) {
    headers.set("Access-Control-Allow-Origin", origin);
    headers.set("Vary", "Origin");
    headers.set("Access-Control-Allow-Headers", "Authorization, Content-Type");
    headers.set("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  }
  return new Response(response.body, { status: response.status, headers });
}
async function authorized(req: Request, env: Env) {
  const expected = new TextEncoder().encode(env.ATLAS_ACCESS_TOKEN || "");
  const header = req.headers.get("Authorization") || "";
  const supplied = new TextEncoder().encode(header.startsWith("Bearer ") ? header.slice(7) : "");
  if (!expected.length || supplied.length !== expected.length) return false;
  let difference = 0;
  for (let i = 0; i < expected.length; i++) difference |= expected[i] ^ supplied[i];
  return difference === 0;
}
class RequestError extends Error {
  constructor(public status: number, message: string) { super(message); }
}
async function readJson(req: Request, maxBytes = 65536): Promise<any> {
  const declared = Number(req.headers.get("Content-Length") || "0");
  if (declared > maxBytes) throw new RequestError(413, "Request body is too large");
  if (!req.body) throw new RequestError(400, "Request body is required");
  const reader = req.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    if (!value) continue;
    total += value.byteLength;
    if (total > maxBytes) {
      await reader.cancel();
      throw new RequestError(413, "Request body is too large");
    }
    chunks.push(value);
  }
  const merged = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    merged.set(chunk, offset);
    offset += chunk.byteLength;
  }
  const raw = new TextDecoder().decode(merged);
  try { return JSON.parse(raw); } catch { throw new RequestError(400, "Request body must be valid JSON"); }
}
async function enforceRateLimit(req: Request, env: Env, path: string): Promise<boolean> {
  const ip = req.headers.get("CF-Connecting-IP") || "unknown";
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(ip));
  const clientKey = Array.from(new Uint8Array(digest).slice(0, 16)).map(x => x.toString(16).padStart(2, "0")).join("");
  const bucket = Math.floor(Date.now() / 60000);
  const limit = path === "/api/agent" ? 12 : path === "/api/tasks" ? 8 : 60;
  const row = await env.DB.prepare("INSERT INTO request_limits(client_key,bucket,count) VALUES(?,?,1) ON CONFLICT(client_key,bucket) DO UPDATE SET count=count+1 RETURNING count")
    .bind(clientKey, bucket).first<{ count: number }>();
  return Number(row?.count || 0) <= limit;
}
async function saveMessage(env: Env, id: string, role: string, content: string) {
  await env.DB.prepare("INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)")
    .bind(id, role, content.slice(0, 30000), new Date().toISOString()).run();
}
import { runResearchCycle, writeNightlyReport } from "./continuous";

async function runScheduledSafely(env: Env, eventType: string, task: () => Promise<void>) {
  try {
    await task();
  } catch (error) {
    const detail = String(error).slice(0, 4000);
    console.error("ATLAS scheduled job failed", eventType, detail);
    try {
      await env.DB.prepare("INSERT INTO agent_events(event_type,detail,created_at) VALUES(?,?,?)")
        .bind(eventType + "_failure", detail, new Date().toISOString()).run();
    } catch (loggingError) {
      console.error("ATLAS could not persist scheduled failure", String(loggingError));
    }
  }
}

export default {
  async scheduled(controller: ScheduledController, env: Env, ctx: ExecutionContext) {
    if (controller.cron === "30 16 * * *") {
      ctx.waitUntil(runScheduledSafely(env,"nightly_report",() => writeNightlyReport(env)));
    } else {
      ctx.waitUntil(runScheduledSafely(env,"research_cycle",() => runResearchCycle(env)));
    }
    ctx.waitUntil(env.DB.prepare("DELETE FROM request_limits WHERE bucket < ?").bind(Math.floor(Date.now()/60000)-120).run());
  },
  async fetch(req: Request, env: Env): Promise<Response> {
    if (req.method === "OPTIONS") return cors(req,env,new Response(null,{status:204}));
    const url = new URL(req.url);
    if (url.pathname === "/health" && req.method === "GET") return cors(req,env,json({ok:true,service:"ATLAS Cloud Core",time:new Date().toISOString()}));
    if (!(await authorized(req,env))) return cors(req,env,json({error:"Unauthorized"},401));
    if (!(await enforceRateLimit(req,env,url.pathname))) return cors(req,env,json({error:"Rate limit exceeded. Try again in a minute."},429));
    try {
      if (url.pathname === "/api/agent" && req.method === "POST") {
        const body = await readJson(req,65536) as {message?:unknown;conversation_id?:unknown};
        const message = typeof body.message === "string" ? body.message.trim() : "";
        if (!message) return cors(req,env,json({error:"message is required"},400));
        if (message.length > 16000) return cors(req,env,json({error:"message exceeds 16,000 characters"},413));
        const suppliedId = typeof body.conversation_id === "string" ? body.conversation_id.trim() : "";
        if (suppliedId && !/^[a-zA-Z0-9_-]{1,100}$/.test(suppliedId)) return cors(req,env,json({error:"conversation_id has an invalid format"},400));
        const id = suppliedId || crypto.randomUUID();
        await saveMessage(env,id,"user",message);
        const result = await runAgent(env,message,id);
        await saveMessage(env,id,"assistant",result.answer);
        return cors(req,env,json({conversation_id:id,...result}));
      }
      if (url.pathname === "/api/status" && req.method === "GET") {
        const focus = await env.DB.prepare("SELECT goal,active,started_at,updated_at,next_run_at FROM focus_sessions WHERE id=1").first();
        return cors(req,env,json({ok:true,service:"ATLAS Cloud Core",providers:{workers_ai:env.ATLAS_ALLOW_WORKERS_AI === "true" && !!env.AI,openrouter:!!env.OPENROUTER_API_KEY,groq:env.ATLAS_ALLOW_GROQ_FREE === "true" && !!env.GROQ_API_KEY,tavily:env.ATLAS_ALLOW_TAVILY_FREE === "true" && !!env.TAVILY_API_KEY,duckduckgo_fallback:true,durable_workflows:!!env.ATLAS_TASKS},models:{general:env.OPENROUTER_MODEL || "openrouter/free",coding:env.OPENROUTER_CODING_MODEL || env.OPENROUTER_MODEL || "openrouter/free",research:env.OPENROUTER_RESEARCH_MODEL || env.OPENROUTER_MODEL || "openrouter/free",groq:env.GROQ_MODEL || "openai/gpt-oss-20b",workers_ai:env.WORKERS_AI_MODEL || "@cf/google/gemma-4-26b-a4b-it"},focus:focus || {active:false},free_policy:{openrouter_paid_models_blocked:true,optional_providers_opt_in_required:true,workers_ai_opt_in:env.ATLAS_ALLOW_WORKERS_AI === "true",groq_opt_in:env.ATLAS_ALLOW_GROQ_FREE === "true",tavily_opt_in:env.ATLAS_ALLOW_TAVILY_FREE === "true",research_schedule:"three cycles at 09:00, 15:00 and 20:00 IST plus 22:00 IST report"},checked_at:new Date().toISOString()}));
      }
      if (url.pathname === "/api/memory" && req.method === "GET") {
        const rows = await env.DB.prepare("SELECT id,kind,content,source,created_at FROM memories ORDER BY created_at DESC LIMIT 100").all();
        return cors(req,env,json(rows.results || []));
      }
      if (url.pathname === "/api/memory" && req.method === "POST") {
        const b = await readJson(req,24576) as {content?:unknown;kind?:unknown;source?:unknown};
        if (typeof b.content !== "string" || !b.content.trim()) return cors(req,env,json({error:"content is required"},400));
        if (b.content.length > 12000) return cors(req,env,json({error:"memory exceeds 12,000 characters"},413));
        if (!isSafeMemoryContent(b.content)) {
          return cors(req,env,json({error:"Sensitive or invalid information cannot be stored in long-term memory"},400));
        }
        const kind = typeof b.kind === "string" ? b.kind.slice(0,40) : "note";
        const source = typeof b.source === "string" ? b.source.slice(0,200) : "user";
        await env.DB.prepare("INSERT INTO memories(kind,content,source,created_at) VALUES(?,?,?,?)").bind(kind,b.content,source,new Date().toISOString()).run();
        return cors(req,env,json({saved:true}));
      }
      if (url.pathname === "/api/focus" && req.method === "GET") {
        const row = await env.DB.prepare("SELECT * FROM focus_sessions WHERE id=1").first();
        return cors(req,env,json(row || {active:false}));
      }
      if (url.pathname === "/api/focus" && req.method === "POST") {
        const b = await readJson(req,16384) as {goal?:unknown};
        if (typeof b.goal !== "string" || !b.goal.trim()) return cors(req,env,json({error:"goal is required"},400));
        if (b.goal.length > 10000) return cors(req,env,json({error:"goal exceeds 10,000 characters"},413));
        const now = new Date().toISOString();
        await env.DB.prepare("INSERT INTO focus_sessions(id,goal,active,started_at,updated_at,next_run_at) VALUES(1,?,1,?,?,?) ON CONFLICT(id) DO UPDATE SET goal=excluded.goal,active=1,started_at=excluded.started_at,updated_at=excluded.updated_at,next_run_at=excluded.next_run_at").bind(b.goal,now,now,now).run();
        return cors(req,env,json({active:true,goal:b.goal,cycle:"Every 15 minutes; nightly report at 22:00 India time."},202));
      }
      if (url.pathname === "/api/focus/pause" && req.method === "POST") {
        await env.DB.prepare("UPDATE focus_sessions SET active=0,updated_at=? WHERE id=1").bind(new Date().toISOString()).run();
        return cors(req,env,json({active:false,paused:true}));
      }
      if (url.pathname === "/api/reports" && req.method === "GET") {
        const rows = await env.DB.prepare("SELECT * FROM daily_reports ORDER BY report_date DESC LIMIT 30").all();
        return cors(req,env,json(rows.results || []));
      }
      if (url.pathname === "/api/tasks" && req.method === "POST") {
        const b = await readJson(req,16384) as {goal?:unknown};
        if (typeof b.goal !== "string" || !b.goal.trim()) return cors(req,env,json({error:"goal is required"},400));
        if (b.goal.length > 10000) return cors(req,env,json({error:"goal exceeds 10,000 characters"},413));
        if (!env.ATLAS_TASKS) {
          return cors(req,env,json({error:"Durable background tasks are not configured on this deployment. The task was not queued."},503));
        }
        const id = crypto.randomUUID();
        const goal=b.goal;
        const now = new Date().toISOString();
        await env.DB.prepare("INSERT INTO tasks(id,goal,status,created_at,updated_at) VALUES(?,?,?,?,?)").bind(id,goal,"queued",now,now).run();
        try {
          await env.ATLAS_TASKS.create({id,params:{taskId:id,goal}});
        } catch (error) {
          await env.DB.prepare("UPDATE tasks SET status=?, error=?, updated_at=? WHERE id=?")
            .bind("failed",String(error).slice(0,4000),new Date().toISOString(),id).run();
          throw error;
        }
        return cors(req,env,json({task_id:id,status:"queued"},202));
      }
      if (url.pathname.startsWith("/api/tasks/") && req.method === "GET") {
        const id = url.pathname.split("/").pop()!;
        const row = await env.DB.prepare("SELECT * FROM tasks WHERE id=?").bind(id).first();
        return cors(req,env,row?json(row):json({error:"Not found"},404));
      }
      return cors(req,env,json({error:"Not found"},404));
    } catch (e) {
      if (e instanceof RequestError) return cors(req,env,json({error:e.message},e.status));
      console.error("ATLAS request failed",e);
      return cors(req,env,json({error:"Internal server error"},500));
    }
  }
};


export class AtlasTaskWorkflow extends WorkflowEntrypoint<Env, { taskId: string; goal: string }> {
  async run(event: WorkflowEvent<{ taskId: string; goal: string }>, step: WorkflowStep) {
    const { taskId, goal } = event.payload;
    await step.do("mark-running", async () => {
      await this.env.DB.prepare("UPDATE tasks SET status=?, updated_at=? WHERE id=?").bind("running",new Date().toISOString(),taskId).run();
    });
    try {
      const result = await step.do("execute-agent-goal", { retries:{ limit:2, delay:"10 seconds", backoff:"exponential" } }, async () => {
        const output = await runAgent(this.env,goal,"task-"+taskId);
        return output.answer;
      });
      await step.do("mark-completed", async () => {
        await this.env.DB.prepare("UPDATE tasks SET status=?, result=?, updated_at=? WHERE id=?").bind("completed",result,new Date().toISOString(),taskId).run();
      });
    } catch (error) {
      await step.do("mark-failed", async () => {
        await this.env.DB.prepare("UPDATE tasks SET status=?, error=?, updated_at=? WHERE id=?").bind("failed",String(error).slice(0,4000),new Date().toISOString(),taskId).run();
      });
      throw error;
    }
  }
}
