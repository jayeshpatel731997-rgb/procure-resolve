# Architecture

The browser calls a stateless FastAPI command/query API. Route handlers validate HTTP concerns and delegate to transaction-scoped services. SQLAlchemy persists business records, agent checkpoints, immutable recommendation versions, approval snapshots, action attempts, and append-only audit events.

The workflow is application-owned: Intake, Triage, Resolution Planner, and Communication run sequentially and emit Pydantic-validated outputs. The mock or optional OpenAI provider cannot execute tools. Execution & Audit validates workflow state, approval actor, approved payload hash, and idempotency before invoking a simulated adapter.

SQLite is the zero-configuration reference. Models and migrations avoid SQLite-only SQL so `DATABASE_URL` can target PostgreSQL later. Synchronous Phase 1 commands persist after every run; a queue can replace command dispatch without moving domain boundaries.

## Phase 2 agent gateway

`apps/chatgpt-app/server` exposes eight typed MCP tools over stateless Streamable HTTP. It holds a server-only demo service credential and calls only `/api/agent/v1`; it has no database dependency. FastAPI owns all transitions, payload hashes, recommendation versions, approvals, execution, retries, and audit records.

The decoupled React widget consumes `structuredContent` through the MCP Apps bridge. It displays untrusted supplier data as inert text, confirms approval/execution mutations, and never receives backend credentials. Resource CSP permits no third-party connections or frames.
