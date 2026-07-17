# Agent Guide

- Structure: `backend/` API/domain/workflow, `frontend/` operations UI, `docs/` product and engineering decisions.
- Setup and verification: follow `README.md`; run every backend and frontend check before delivery.
- Boundaries: routes call services; providers only produce typed recommendations; execution tools accept only approved actions.
- Never commit secrets, direct work to `main`, require provider credentials for demo mode, or execute an action without exact payload approval and idempotency.
- Treat all Phase 1 integrations as simulated and keep that label visible.
- Update architecture, workflow, data, security, and demo documentation when their behavior changes.

