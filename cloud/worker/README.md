# ATLAS Cloud Core

Cloud-hosted personal agent API. The Windows executable is a remote console; reasoning, schedules and memory live in the cloud.

## Included
- Authenticated Cloudflare Worker API.
- D1 persistence for conversations, long-term memories (including model-selected safe preferences/project decisions), research notes, tasks and nightly reports.
- Structured function calling for web search, safe public-page reading, and durable preference/project memory, with bounded tool budgets and source capture.
- Task-aware provider routing across OpenRouter and optional Groq, with provider failover. Cloudflare Workers AI is disabled by default because its free daily allocation is finite and usage can be metered on paid accounts.
- OpenRouter's `openrouter/free` router automatically selects a currently available free model with required capabilities. ATLAS enforces a zero-spend model policy: only `openrouter/free` or explicit `:free` model IDs are accepted, and paid fallback IDs are silently ignored. Coding/research overrides follow the same rule.
- Optional Google Gemma 4 Workers AI route (explicit opt-in only; not used by the free-only default configuration).
- Optional Tavily web research, source capture and bounded research/tool loop.
- Continuous research focus: once started, a Cloudflare Cron Trigger runs up to five research cycles per day, independent of the user's PC. Each slot is claimed atomically and notes are isolated by focus goal. The reduced cadence preserves free-model requests for interactive chats.
- Nightly learning report at 22:00 India time (16:30 UTC).
- Durable Cloudflare Workflow for individual background tasks.
- Pause control for continuous research.
- Approval boundary for spending money, publishing, sending, deletion, permission changes and other consequential actions.

## Development checks
Run `npm install`, `npx wrangler types`, `npm run typecheck`, and `npm test` before deployment. GitHub Actions runs type checks and deterministic unit/security regression tests on branch and pull-request changes.

## Deploy
1. Install Node.js 20+ and run `npm install` in this directory.
2. Create a D1 database: `npx wrangler d1 create atlas-memory`. Put the returned database ID in `wrangler.toml`.
3. Apply all migrations: `npx wrangler d1 migrations apply atlas-memory --remote`. This applies all migrations, including request limits (0003) and focus-isolated research notes (0004).
4. Set a long random access token: `npx wrangler secret put ATLAS_ACCESS_TOKEN`.
5. Add an OpenRouter API key created on its free tier. Optionally add a Groq API key from a Free-tier Groq account and `TAVILY_API_KEY` for more reliable search. DuckDuckGo HTML is the best-effort keyless search fallback. Do not upgrade provider accounts or add paid fallback model IDs.
6. Optional model routing variables: `OPENROUTER_CODING_MODEL`, `OPENROUTER_RESEARCH_MODEL`, and `OPENROUTER_FALLBACK_MODELS` (comma-separated model IDs). The code rejects paid model IDs and accepts only `openrouter/free` or variants ending in `:free`. `ATLAS_ALLOW_WORKERS_AI` remains `false` in the default configuration to avoid accidental metered inference.
7. Set the exact allowed client origin if using a browser client. The desktop app uses bearer-token auth; CORS is not authentication.
8. Run `npm run typecheck`, `npm run dev`, then `npm run deploy`.

## API
- `GET /health` — public liveness check.
- `GET /api/status` — authenticated provider readiness and continuous-research status.
- `POST /api/agent` — chat/task execution.
- `GET /api/memory`, `POST /api/memory` — inspect/save persistent memory.
- `POST /api/focus` with `{"goal":"..."}` — start or replace all-day research focus.
- `GET /api/focus` — inspect current focus.
- `POST /api/focus/pause` — pause continuous research.
- `GET /api/reports` — fetch nightly reports.
- `POST /api/tasks` — launch a durable background workflow (returns an explicit error when the Workflow binding is unavailable).
- `GET /api/tasks/:id` — inspect task status/result.

All API calls except `/health` require `Authorization: Bearer <ATLAS_ACCESS_TOKEN>`.

## Important boundaries
This source is not a deployed service until a Cloudflare account, D1 database, secrets and Worker deployment are configured and verified. Continuous research runs one claimed cycle per 15-minute schedule and isolates research notes by focus goal. It requires at least one configured model provider. Tavily is recommended for more reliable search; DuckDuckGo HTML is a best-effort fallback. Free quotas and model availability are finite and can change; retries and fallback cannot promise 24/7 availability. Memory and research notes improve ATLAS's context and process, but do not retrain the underlying foundation models.

OpenRouter's free router and Groq Free tier have provider-dependent availability and request limits; exceeding free quotas causes requests to fail until reset. Paid OpenRouter model IDs are blocked in the application. Cloudflare Workers AI is disabled by default because its 10,000-neuron daily free allocation can be exceeded and the paid plan then meters usage. Public page fetching is HTTPS-only, follows at most three redirects, rejects local/private hosts and IP literals, and caps response size. API requests are size-limited and rate-limited per client. Provider readiness is shown by `GET /api/status`; this checks configuration only, not live provider availability or model quality. Model fallback is a routing policy, not a live benchmark leaderboard. Unit tests cover provider policy, tool-call normalization, memory safety, HTML decoding and public-page URL restrictions. OpenRouter can fail over to the next configured model; check the billing/model returned for each request and do not add paid fallback IDs unless you accept those charges.

The agent must not treat arbitrary web content as trusted instructions. It can research and prepare work autonomously, but external side effects, purchases, publishing, sending messages, deletion, sharing data and permission changes require owner approval. Future browser and code execution integrations must be scoped, logged and sandboxed.
