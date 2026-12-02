# ATLAS Cloud Core

Cloud-hosted personal agent API. The Windows executable is a remote console; reasoning, schedules and memory live in the cloud.

## Included
- Authenticated Cloudflare Worker API.
- D1 persistence for conversations, long-term memories, research notes, tasks and nightly reports.
- Task-aware model routing across Workers AI, OpenRouter and Groq, with best-effort provider fallback.
- Optional Tavily web research, source capture and bounded research/tool loop.
- Continuous research focus: once started, a Cloudflare Cron Trigger runs one research cycle every 15 minutes, independent of the user's PC.
- Nightly learning report at 22:00 India time (16:30 UTC).
- Durable Cloudflare Workflow for individual background tasks.
- Pause control for continuous research.
- Approval boundary for spending money, publishing, sending, deletion, permission changes and other consequential actions.

## Development checks
Run `npm install`, `npx wrangler types`, and `npm run typecheck` before deployment. GitHub Actions checks the Worker types on branch changes.

## Deploy
1. Install Node.js 20+ and run `npm install` in this directory.
2. Create a D1 database: `npx wrangler d1 create atlas-memory`. Put the returned database ID in `wrangler.toml`.
3. Apply migrations: `npx wrangler d1 migrations apply atlas-memory --remote`.
4. Set a long random access token: `npx wrangler secret put ATLAS_ACCESS_TOKEN`.
5. Add provider secrets: `OPENROUTER_API_KEY`, `GROQ_API_KEY`, and `TAVILY_API_KEY`. Workers AI is enabled by binding.
6. Set the exact allowed client origin if using a browser client. The desktop app uses bearer-token auth; CORS is not authentication.
7. Run `npm run typecheck`, `npm run dev`, then `npm run deploy`.

## API
- `GET /health` — public liveness check.
- `POST /api/agent` — chat/task execution.
- `GET /api/memory`, `POST /api/memory` — inspect/save persistent memory.
- `POST /api/focus` with `{"goal":"..."}` — start or replace all-day research focus.
- `GET /api/focus` — inspect current focus.
- `POST /api/focus/pause` — pause continuous research.
- `GET /api/reports` — fetch nightly reports.
- `POST /api/tasks` — launch a durable background workflow.
- `GET /api/tasks/:id` — inspect task status/result.

All API calls except `/health` require `Authorization: Bearer <ATLAS_ACCESS_TOKEN>`.

## Important boundaries
This source is not a deployed service until a Cloudflare account, D1 database, secrets and Worker deployment are configured and verified. Continuous research requires a configured model provider and Tavily search key. Free quotas and model availability are finite and can change; retries and fallback cannot promise 24/7 availability. Memory and research notes improve ATLAS's context and process, but do not retrain the underlying foundation models.

The agent must not treat arbitrary web content as trusted instructions. It can research and prepare work autonomously, but external side effects, purchases, publishing, sending messages, deletion, sharing data and permission changes require owner approval. Future browser and code execution integrations must be scoped, logged and sandboxed.
