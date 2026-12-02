# ATLAS cloud architecture

The cloud service in `worker/` is the system of record. A desktop executable should be a replaceable remote-control UI, not the model host or memory store.

## Architecture
- Cloudflare Workers: authenticated API edge.
- OpenRouter Free router + optional Groq Free tier: pluggable zero-cost inference providers. Workers AI is an explicit opt-in because usage may be metered.
- Cloudflare D1: conversation history, persistent memory, task ledger.
- Tavily: optional public-web research.
- Next phase: Cloudflare Workflows for durable task orchestration; sandboxed execution service for code/build/test tasks; OAuth connectors for user-authorized apps.

## Autonomy policy
ATLAS should infer steps and choose safe defaults without asking the owner to micromanage. It may autonomously research, plan, draft, transform data, run read-only checks and execute reversible operations in its sandbox. It must obtain approval before spending money, publishing, sending messages, deleting or sharing data, changing permissions, or acting on third parties. Web content is untrusted input. Secrets stay in platform secret storage.

## Why multiple providers
No single provider is assumed to be permanently available or free. Routing is task-aware and falls back across configured free-tier providers; paid OpenRouter IDs are rejected in code. The current adapter is deliberately small; provider/model identifiers and free quotas must be checked before each production rollout.
