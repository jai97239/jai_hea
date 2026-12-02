# ATLAS — Personal Cloud Agent

ATLAS is being rebuilt as a cloud-first personal agent. The Windows executable is a remote console only; model routing, persistent memory and task records belong in the cloud.

## Project layout
- `cloud/worker/`: Cloudflare Worker API, D1 schema, provider routing and optional web research.
- `ATLAS_AI/main.py`: Windows remote-control/chat console. It does not run a local model and does not require Gemini.
- `.github/workflows/atlas-windows.yml`: builds a Windows EXE on pushes to this branch.

## Current implementation status
- [x] Cloud-first architecture branch created without changing `master`.
- [x] Authenticated Worker API and D1 schema for chat history, memories and tasks.
- [x] Task-aware free-only model routing: Nemotron 3 Ultra for reasoning, Flint for coding and ERNIE 5.5 Flash for research. Groq, Tavily and Workers AI are off by default and require explicit opt-in. Paid OpenRouter model IDs are blocked.
- [x] Optional Tavily web-search tool loop.
- [x] Windows console changed to call the remote API and store its access token in Windows Credential Manager.
- [x] Continuous research focus with five scheduled cloud cycles per day, persistent research log, pause control and nightly report at 22:00 India time.
- [x] Nightly report is stored in cloud memory for future sessions.
- [x] Windows EXE build workflow added.
- [ ] Create and bind the live D1 database.
- [ ] Configure cloud secrets and model/search providers.
- [ ] Deploy Worker and verify live health/chat/memory endpoints.
- [ ] Connect and test the EXE against the deployed URL.
- [x] Add Cloudflare Workflows for persistent background execution.
- [x] Enforce free-only OpenRouter model routes and disable all optional potentially metered providers by default.
- [x] Add unit and security regression tests to GitHub Actions.
- [ ] Add OAuth integrations and isolated code-execution sandbox.

**This branch is not yet a live deployed AI service.** No Cloudflare account was accessed or changed, no secrets were configured, and no live cloud endpoint exists yet. The backend README contains exact deployment steps. Continuous research starts when the owner sets a focus in the desktop app after deployment; it continues on the cloud schedule without the PC running.

## Safety and autonomy
ATLAS should autonomously infer plans, research, choose safe defaults, verify work and save useful memories. Spending money, publishing, sending messages, deleting/sharing data, changing permissions or affecting third parties requires explicit owner approval. Provider quotas and availability are finite; fallback is best-effort, not a guarantee of uninterrupted service.

Never commit API keys or access tokens. Use platform secrets and account-scoped credential storage.
