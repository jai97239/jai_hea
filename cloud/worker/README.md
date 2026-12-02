# ATLAS Cloud Core

Cloud-hosted agent API. The Windows client is intended to be a thin remote console; memory and reasoning live in the cloud.

## Included
- Cloudflare Worker API with bearer-token authentication and strict CORS.
- Cloudflare D1 conversation history, long-term memory and task records.
- Task-aware model routing: Cloudflare Workers AI, OpenRouter and Groq, with provider fallback.
- Optional Tavily web search and a bounded research/tool loop.
- Explicit approval boundary for purchases, publishing, sending, deletion, access changes and other consequential actions.

## Development checks\nRun `npm install`, `npx wrangler types`, and `npm run typecheck` before deployment. GitHub Actions also runs the Worker type check on changes to this folder.\n\n## Deploy
1. Install Node.js 20+ and run `npm install` in this directory.
2. Create a D1 database: `npx wrangler d1 create atlas-memory`. Put the returned database ID in `wrangler.toml`.
3. Apply the migration: `npx wrangler d1 migrations apply atlas-memory --remote`.
4. Set a long random access token: `npx wrangler secret put ATLAS_ACCESS_TOKEN`.
5. Add provider secrets as available: `OPENROUTER_API_KEY`, `GROQ_API_KEY`, and `TAVILY_API_KEY`. Workers AI is enabled by the binding.
6. Set `ALLOWED_ORIGIN` to the exact client origin. For a desktop client, configure the client to send the bearer token and do not rely on CORS as authentication.
7. Run `npm run typecheck`, `npm run dev`, then `npm run deploy`.

## API
- `GET /health` — public liveness check.
- `POST /api/agent` — `{"message":"...","conversation_id":"optional-stable-id"}`.
- `GET /api/memory` — list recent memories (authenticated).
- `POST /api/memory` — save a memory (authenticated).
- `POST /api/tasks` — create a durable task record.
- `GET /api/tasks/:id` — read task status.

All API calls except `/health` require `Authorization: Bearer <ATLAS_ACCESS_TOKEN>`.

## Honest current limitations
This is an executable source foundation, not a deployed service. It does not yet have a live URL, D1 database, configured secrets or verified desktop-to-cloud connection. The Workflow class and binding are included, but they become operational only after deployment and verification. Arbitrary browser control and general code execution are intentionally not included in this first release. Provider free quotas and model availability can change; fallback cannot guarantee uninterrupted service.

Never commit secrets. Keep external actions behind explicit approvals and use isolated execution environments for future code-running tools.
\n