# ATLAS AI

A personal research and decision assistant built in a lightweight Windows desktop app.

The current starter source bundle is delivered separately as **ATLAS_AI_v0.2.zip** in the accompanying conversation. It includes the desktop client, model adapter, local SQLite memory, public web research, cognitive work modes, reflection loop, optional Supabase Auth/RLS memory sync, tests, setup guide and GitHub Actions workflow templates.

## Status of this branch

This is an ATLAS project placeholder branch. The GitHub connection can work with existing repositories, but the available integration does not expose repository creation or binary-release upload from this conversation. The complete source bundle is provided separately; no unrelated app repository was changed.

## Principles

- Evidence and source provenance over unsupported claims.
- Separate conversation history from long-term memories.
- Keep API keys out of source control; use an OS credential vault or Actions secrets.
- Test proposed upgrades before accepting them.
- Require approval for consequential external actions.

ATLAS does not claim to be AGI or to retrain its underlying model. Its learning loop improves context and reusable strategies through research, memory, reflection and evaluation.
