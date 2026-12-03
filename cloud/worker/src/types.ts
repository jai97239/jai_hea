export interface Env {
  DB: D1Database;
  ASSETS?: Fetcher;
  AI?: Ai;
  ATLAS_ACCESS_TOKEN: string;
  ATLAS_OWNER_PASSWORD?: string;
  ALLOWED_ORIGIN?: string;
  OPENROUTER_API_KEY?: string;
  GROQ_API_KEY?: string;
  TAVILY_API_KEY?: string;
  OPENROUTER_MODEL?: string;
  OPENROUTER_CODING_MODEL?: string;
  OPENROUTER_RESEARCH_MODEL?: string;
  OPENROUTER_FALLBACK_MODELS?: string;
  GROQ_MODEL?: string;
  WORKERS_AI_MODEL?: string;
  ATLAS_ALLOW_WORKERS_AI?: string;
  ATLAS_ALLOW_GROQ_FREE?: string;
  ATLAS_ALLOW_TAVILY_FREE?: string;
  ATLAS_TASKS?: { create(options: { id: string; params: { taskId: string; goal: string } }): Promise<unknown> };
}
