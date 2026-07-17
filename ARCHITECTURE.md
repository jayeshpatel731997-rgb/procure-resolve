# Architecture

The browser calls a stateless FastAPI command/query API. Route handlers validate HTTP concerns and delegate to transaction-scoped services. SQLAlchemy persists business records, agent checkpoints, immutable recommendation versions, approval snapshots, action attempts, and append-only audit events.

The workflow is application-owned: Intake, Triage, Resolution Planner, and Communication run sequentially and emit Pydantic-validated outputs. The mock or optional OpenAI provider cannot execute tools. Execution & Audit validates workflow state, approval actor, approved payload hash, and idempotency before invoking a simulated adapter.

SQLite is the zero-configuration reference. Models and migrations avoid SQLite-only SQL so `DATABASE_URL` can target PostgreSQL later. Synchronous Phase 1 commands persist after every run; a queue can replace command dispatch without moving domain boundaries.

