# ATLAS Cloud Core

Cloud-hosted personal agent API. The Windows executable is a remote console; reasoning, schedules and memory live in the cloud.

## Included
- Authenticated Cloudflare Worker API.
- D1 persistence for conversations, long-term memories (including model-selected safe preferences/project decisions), research notes, tasks and nightly reports. FTS5 provides ranked full-text memory retrieval without paid embeddings.
- Structured function calling for web search, safe public-page reading, durable preference/project memory, and persistent learning/skill capture. Learning artifacts require a source URL retrieved during the current research run and are stored in D1 with their evidence link.
- Zero-spend default inference uses three task-specialist OpenRouter free models: Nemotron 3 Ultra for general reasoning, Flint for coding, and ERNIE 5.5 Flash for research. If model IDs are not configured, the code can fall back to OpenRouter's `openrouter/free` router. Groq, Tavily and Cloudflare Workers AI are disabled by default and require separate explicit opt-in flags before they can be called.
- ATLAS enforces a zero-spend model policy: only `openrouter/free` or explicit `:free` model IDs are accepted, and paid fallback IDs are silently ignored. Coding and research use specialist free models, with explicit free-only fallbacks.
- Optional Google Gemma 4 Workers AI route (explicit opt-in only; not used by the zero-spend default configuration).
- Optional Tavily web research, source capture and bounded research/tool loop.
- Continuous research focus: once started, a Cloudflare Cron Trigger runs three research cycles per day at 09:00, 15:00 and 20:00 India time, independent of the user's PC. Each slot is claimed atomically and notes are isolated by focus goal. The reduced cadence preserves free-model requests for interactive chats.
- Nightly learning report at 22:00 India time (16:30 UTC).
- Durable Cloudflare Workflow for individual background tasks.
- Pause control for continuous research.
- Approval boundary for spending money, publishing, sending, deletion, permission changes and other consequential actions.

## Private phone voice

- Local speech recognition uses `faster-whisper` with PyAV pinned to `18.1.1`. Do not downgrade to yanked PyAV 18.1.0 or upgrade to PyAV 19.x while the published faster-whisper 1.2.1 still passes the removed `metadata_errors` parameter to `av.open()`. Windows CI synthesizes a short speech sample and verifies a real local transcription before packaging the EXE.


The Windows console includes **Connect phone microphone**. It starts a loopback-only companion on the PC and creates a temporary HTTPS Quick Tunnel so the phone browser can request microphone permission without installing a separate phone app.

- The local companion binds only to 127.0.0.1; it does not open a listening port on the PC's Wi-Fi/hotspot interface.
- Each launch creates a temporary Quick Tunnel without Cloudflare's `--allowed-mail` gate. That gate has an open session-expiry bug that can return plain 401 responses after email OTP. ATLAS instead generates a 32-character (128-bit) one-time pairing code. It expires after 10 minutes, allows one paired phone, locks after five incorrect attempts, and issues a 12-hour HttpOnly/Secure/SameSite session cookie. The random tunnel URL is internet-reachable while active, so keep both the URL and pairing code private. Stopping the feature or closing ATLAS kills the tunnel and invalidates the session.
- The Quick Tunnel hostname is internet-routable while active, but the tunnel enforces the configured email one-time-PIN gate before reaching the PC service; ATLAS then separately requires its pairing code and session cookie for voice/chat actions. Keep both email access and pairing code private. Quick Tunnels are temporary development links with changing hostnames and no uptime guarantee.
- Phone audio is sent over HTTPS through Cloudflare's relay to the PC. It is transcribed on the PC using the local multilingual faster-whisper base model (downloaded on first use to %LOCALAPPDATA%/ATLAS/models). The temporary audio file is deleted after transcription. Only the resulting text is sent to the configured ATLAS Cloud Worker/OpenRouter route for AI reasoning and cloud conversation history.
- The desktop dialog displays a scannable QR code and copyable link. No phone-link email setting or Cloudflare account is required. The phone page supports auto language detection, English, Hindi and Gujarati selection, transcript correction before sending, and browser speech playback of ATLAS replies.
- This version is **push-to-talk**, not a permanently open or real-time streaming microphone. A recording stops automatically after 90 seconds and is limited to 24 MB. The phone and PC both need an Internet connection; using the phone hotspot for the PC is supported.

The Cloudflare Tunnel client is downloaded from the official cloudflare/cloudflared GitHub release and checked against a pinned SHA-256 before use. Windows CI downloads that exact binary and executes `cloudflared --version` as a release smoke test. No Cloudflare account, domain, inbound router port or additional API key is required for the temporary Quick Tunnel.

## Development checks
Run `npm install`, `npx wrangler types`, `npm run typecheck`, and `npm test` before deployment. CI also runs `python3 scripts/test-migrations.py` to apply all five migrations to a temporary SQLite database and verify FTS rebuild and triggers. GitHub Actions runs type checks and deterministic unit/security regression tests on branch and pull-request changes. The public repository uses GitHub-hosted standard runners, which GitHub currently lists as free for public repositories.

## Deploy
1. Install Node.js 20+ and run `npm install` in this directory.
2. Create a D1 database: `npx wrangler d1 create atlas-memory`. Put the returned database ID in `wrangler.toml`.
3. Apply all migrations: `npx wrangler d1 migrations apply atlas-memory --remote`. This applies all migrations, including request limits (0003), focus-isolated research notes (0004) and ranked FTS5 memory search (0005).
4. Set a long random access token: `npx wrangler secret put ATLAS_ACCESS_TOKEN`.
5. Add only an OpenRouter API key created on its free tier. No Groq or Tavily key is needed for the default setup; ATLAS uses a best-effort DuckDuckGo HTML search fallback. Do not upgrade provider accounts or add paid fallback model IDs.
6. Optional model routing variables: `OPENROUTER_CODING_MODEL`, `OPENROUTER_RESEARCH_MODEL`, and `OPENROUTER_FALLBACK_MODELS` (comma-separated model IDs). The code rejects paid model IDs and accepts only `openrouter/free` or variants ending in `:free`. `ATLAS_ALLOW_WORKERS_AI`, `ATLAS_ALLOW_GROQ_FREE` and `ATLAS_ALLOW_TAVILY_FREE` all remain `false` by default. Keep them false for the strict no-charge setup.
7. Set the exact allowed client origin if using a browser client. The desktop app uses bearer-token auth; CORS is not authentication.
8. Run `npm run typecheck`, `npm run dev`, then `npm run deploy`.

## One-click deployment

The repository includes `.github/workflows/atlas-cloud-deploy.yml`. Once its GitHub Actions secrets are configured, running **ATLAS Cloud Bootstrap and Deploy** creates or reuses the D1 database, writes the database ID into `wrangler.toml`, applies every migration, stores the Worker secrets, deploys the Worker and Workflow, and prints the `workers.dev` URL.

Configure these four repository Actions secrets once, before merging this PR to `master`:

- `CLOUDFLARE_API_TOKEN` — an account API token with Workers Admin plus D1 Read and D1 Edit. Workers Admin is required to create the Worker; D1 Read/Edit let the workflow find/create the database and apply migrations.
- `CLOUDFLARE_ACCOUNT_ID` — your Cloudflare account ID.
- `ATLAS_ACCESS_TOKEN` — a private random token shared between the Worker and the Windows console. Generate one locally in PowerShell:
  ```powershell
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $bytes = New-Object byte[] 48
  $rng.GetBytes($bytes)
  [Convert]::ToBase64String($bytes)
  ```
  Save the output as the `ATLAS_ACCESS_TOKEN` repository secret. Enter the same value in ATLAS Settings after deployment.
- `OPENROUTER_API_KEY` — create an API key on the OpenRouter free tier. The default model routes are Nemotron 3 Ultra (`nvidia/nemotron-3-ultra-550b-a55b:free`), Flint for coding (`recursive/flint-v1.0:free`) and ERNIE 5.5 Flash for research (`baidu/ernie-5.5-flash-preview:free`). ATLAS rejects paid model IDs.

Do not send these values in chat or commit them to the repository. Add them at **GitHub repository → Settings → Secrets and variables → Actions → New repository secret**. GitHub encrypts repository Actions secrets; they are not written into the public source tree. No Groq, Tavily or Workers AI keys are needed for the zero-spend default.

After these one-time secrets are saved, merging this PR into `master` triggers the deployment workflow automatically. It provisions the D1 database, applies all migrations, stores Worker secrets and deploys the Worker. You do not need to manually create the database, install Wrangler or copy a database ID. The Worker URL appears in the deploy job output; enter that URL and the same `ATLAS_ACCESS_TOKEN` in the Windows console settings.

## API
- `GET /health` — public liveness check.
- `GET /api/status` — authenticated provider readiness and continuous-research status.
- `POST /api/agent` — chat/task execution.
- `GET /api/memory`, `POST /api/memory` — inspect/save persistent memory.
- `POST /api/focus` with `{"goal":"..."}` — start or replace all-day research focus.
- `GET /api/focus` — inspect current focus.
- `POST /api/focus/pause` — pause continuous research.
- `GET /api/reports` — fetch nightly reports.
- `GET /api/control` — inspect owner-controlled system state.
- `POST /api/control/emergency-stop` — owner emergency stop; blocks agent work and scheduled jobs.
- `POST /api/control/resume` — owner-only explicit resume.
- `POST /api/tasks` — launch a durable background workflow (returns an explicit error when the Workflow binding is unavailable).
- `GET /api/tasks/:id` — inspect task status/result.

The desktop/API client uses `Authorization: Bearer <ATLAS_ACCESS_TOKEN>`. The browser console uses a same-origin, host-only, `Secure` and `HttpOnly` session cookie after owner-password login; no bearer token is stored in browser JavaScript.

## Important boundaries
This source is not a deployed service until a Cloudflare account, D1 database, secrets and Worker deployment are configured and verified. Continuous research runs up to three claimed cycles per day and isolates research notes by focus goal. It requires at least one configured model provider. DuckDuckGo HTML is the default keyless search route. Tavily is optional, off by default, and only called after `ATLAS_ALLOW_TAVILY_FREE=true`. Free quotas and model availability are finite and can change; retries and fallback cannot promise 24/7 availability. Memory, research notes, learning artifacts and reusable skills improve ATLAS's context and process, but do not retrain the underlying foundation models. When asked to learn, ATLAS can search and read public sources, synthesise actionable notes or procedures, and save them as `learning` or `skill` records in the existing memories table. These appear in the owner Memory view and are recalled for relevant future tasks. A saved skill is not automatically considered tested: ATLAS must state whether it actually performed the verification steps and include a checklist when it has not.

OpenRouter's free router has provider-dependent availability and request limits; exceeding free quotas causes requests to fail until reset. Paid OpenRouter model IDs are blocked in the application. Groq, Tavily and Cloudflare Workers AI cannot run unless their individual `ATLAS_ALLOW_*` opt-in flags are changed from `false`. Workers AI has a 10,000-neuron daily free allocation and can meter usage on paid plans. Public page fetching is HTTPS-only, follows at most three redirects, rejects local/private hosts and IP literals, and caps response size. API requests are size-limited and rate-limited per client. Provider readiness is shown by `GET /api/status`; this checks configuration only, not live provider availability or model quality. Task-specific model selection is a capability-based default, not a measured benchmark leaderboard. Unit tests cover provider policy, tool-call normalization, FTS query generation, memory safety, HTML decoding and public-page URL restrictions. The migration integration test covers all tables/indexes, FTS rebuild, and memory insert/update/delete triggers. OpenRouter can fail over to the next configured model; check the billing/model returned for each request and do not add paid fallback IDs unless you accept those charges.

The agent must not treat arbitrary web content as trusted instructions. It can research and prepare work autonomously, but external side effects, purchases, publishing, sending messages, deletion, sharing data and permission changes require owner approval. Future browser and code execution integrations must be scoped, logged and sandboxed.


## ATLAS Web Console (owner-only)

The Worker serves the responsive browser console from `cloud/worker/public/index.html`.
It provides an owner login, cloud chat, task submission, status, memory and reports views.
The browser session uses a random 256-bit token stored only as a SHA-256 hash in D1;
the cookie is `Secure`, `HttpOnly`, `SameSite=Strict`, host-only, and expires after
seven days. The owner password is a Cloudflare Worker secret and is never stored in D1.

### Required web-login secret

Set a strong, unique owner password (at least 16 characters) as a Worker secret:

```sh
npx wrangler secret put ATLAS_OWNER_PASSWORD
```

Keep `ATLAS_ACCESS_TOKEN` for the existing desktop/API bearer-token client.
Do not put either credential in frontend code, GitHub repository files, or browser storage.
The `0006_owner_sessions.sql` migration creates the session table.

The web assets are bound through Wrangler's `[assets]` configuration and served by the
same Worker origin as the API. This avoids storing a long-lived bearer token in the browser.
After deployment, open the Worker URL (or a custom domain attached to the Worker) to reach
the login page. A custom domain must be configured in the Cloudflare account for a stable
branded address.

### Browser microphone

The dashboard includes opt-in speech-to-text through the browser Speech Recognition API
when supported (for example, Chrome on Android). Microphone use requires HTTPS and explicit
browser permission. Browser speech recognition support and background listening vary by
browser/device; this is not an always-on background microphone service. Voice text is
placed in the chat composer and is sent only when the owner presses Send.

### Deployment requirements

The web console is not live merely because it is committed. Deployment requires a working
Cloudflare API token/account ID, a D1 database, the existing model-provider secrets, and
the new `ATLAS_OWNER_PASSWORD` secret. Run the **ATLAS Cloud Bootstrap and Deploy**
workflow manually against this branch after those secrets are configured. Confirm the
deployment URL and `/health` response before using it. Never claim the site is live
until that verification succeeds.

## Owner emergency stop and authority boundary

Migration `0007_owner_emergency_stop.sql` creates the single-row `system_control`
state. The owner-only dashboard exposes **Emergency stop** and **Resume ATLAS**.
When stopped, authenticated API requests that start agent work are rejected with
HTTP 423; continuous research and nightly reporting return without running; queued
and running task rows are marked paused; durable workflows recheck the control state
before execution and the agent rechecks between model/tool rounds. If the control
record is missing, execution fails closed.

The emergency stop is a logical application-level kill switch, not a physical
termination of the Cloudflare account or an instantaneous cancellation of a model
request already in flight. A provider request already executing may finish before
the next control check. For an out-of-band infrastructure stop, the owner must use
the Cloudflare dashboard to disable/delete the Worker or revoke its deployment/API
credentials. Keep Cloudflare and GitHub account recovery under owner control.

ATLAS's current cloud tool set is deliberately narrow: public web search, safe
public HTTPS page reading and saving non-sensitive memory. The model is explicitly
instructed not to spend, create accounts, accept terms, send messages, publish,
delete data, share private information, change permissions, move infrastructure,
or weaken its own controls. Those require a future owner approval queue and audited
integrations. It cannot currently operate arbitrary websites or run arbitrary code
inside this Worker. Those capabilities must be added as isolated, permission-scoped
services—not by giving the model unrestricted Worker or cloud-account credentials.

The current dashboard's emergency control is visible after owner login. Login uses
a single owner password; use a long random password and enable MFA on both GitHub
and Cloudflare. The repository should be made private before storing project-specific
business logic or expanding connected integrations. The code repository is currently
public; do not commit secrets or personal data.
