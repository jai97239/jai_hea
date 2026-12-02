# ATLAS AI

A personal research and decision assistant with persistent memory, evidence-based web research, cognitive working modes, a learning/reflection loop, optional private Supabase memory sync, and automated Windows builds.

The complete source and setup guide are packaged in the source archive parts at the repository root. The Windows build workflow assembles the archive, runs the test suite, and publishes an `ATLAS-Windows` artifact.

## Important boundaries

ATLAS is not AGI and does not retrain its underlying model. It improves continuity and task performance through saved memory, web research, reflection, evaluations and controlled software upgrades. Model API keys and cloud credentials must be stored as repository Actions secrets or in the user's local OS credential vault; never commit secrets.

See the project bundle's README for setup, data-use caveats, Supabase RLS configuration and scheduled research details.
