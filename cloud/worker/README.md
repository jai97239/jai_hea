# ATLAS Cloud Core

Cloud-hosted personal agent API. The Windows executable is a remote console; reasoning, schedules and memory live in the cloud.

## Included
- Authenticated Cloudflare Worker API.
- D1 persistence for conversations, long-term memories (including model-selected safe preferences/project decisions), research notes, tasks and nightly reports.
- Structured function calling for web search, safe public-page reading, and durable preference/project memory, with bounded tool budgets and source capture.
- Task-aware provider routing across OpenRouter, Workers AI and Groq. Coding tasks prefer OpenRouter/Groq; general and research tasks prefer OpenRouter/Workers AI, with automatic provider failover.
- OpenRouter's `openrouter/free` router automatically selects an available free model with required capabilities; explicit model IDs can use ordered fallback through `OPENROUTER_FALLBACK_MODELS`. Task-specific model overrides are supported.
- Efficient Cloudflare Workers AI fallback using Google Gemma 4 26B A4B with native function calling, reasoning and vision.
- Optional Tavily web research, source capture and bounded research/tool loop.
- Continuous research focus: once started, a Cloudflare Cron Trigger runs one research cycle every 15 minutes, independent of the user's PC. Each slot is claimed atomically and notes are isolated by focus goal.
- Nightly learning report at 22:00 India time (16:30 UTC).
- Durable Cloudflare Workflow for individual background tasks.
- Pause control for continuous research.
- Approval boundary for spending money, publishing, sending, deletion, permission changes and other consequential actions.

## Development checks
Run `npm install`, `npx wrangler types`, and `npm run typecheck` before deployment. GitHub Actions checks the Worker types on branch changes.

## Deploy
1. Install Node.js 20+ and run `npm install` in this directory.
2. Create a D1 database: `npx wrangler d1 create atlas-memory`. Put the returned database ID in `wrangler.toml`.
3. Apply all migrations: `npx wrangler d1 migrations apply atlas-memory --remote`. This applies all migrations, including request limits (0003) and focus-isolated research notes (0004).
4. Set a long random access token: `npx wrangler secret put ATLAS_ACCESS_TOKEN`.
5. Add provider secrets: `OPENROUTER_API_KEY`, `GROQ_API_KEY`, and optionally `TAVILY_API_KEY`. Workers AI is enabled by binding; DuckDuckGo HTML is the best-effort keyless search fallback.
6. Optional model routing variables: `OPENROUTER_CODING_MODEL`, `OPENROUTER_RESEARCH_MODEL`, and `OPENROUTER_FALLBACK_MODELS` (comma-separated model IDs). Model IDs must be available to your OpenRouter account. Keep fallback entries on `:free` variants if you require a free-only route; otherwise the fallback actually selected may incur its own charge.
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

OpenRouter's free router has provider-dependent availability and free-tier daily/request limits; fallback models may also have their own limits. Cloudflare Workers AI usage and limits depend on the account plan. Public page fetching is HTTPS-only, follows at most three redirects, rejects local/private hosts and IP literals, and caps response size. API requests are size-limited and rate-limited per client. Provider readiness is shown by `GET /api/status`; this checks configuration only, not live provider availability or model quality. Model fallback is a routing policy, not a live benchmark leaderboard. OpenRouter can fail over to the next configured model; check the billing/model returned for each request and do not add paid fallback IDs unless you accept those charges.

The agent must not treat arbitrary web content as trusted instructions. It can research and prepare work autonomously, but external side effects, purchases, publishing, sending messages, deletion, sharing data and permission changes require owner approval. Future browser and code execution integrations must be scoped, logged and sandboxed.
