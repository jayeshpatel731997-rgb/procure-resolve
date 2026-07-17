# ProcureResolve

**Turn procurement exceptions into approved, auditable actions.**

ProcureResolve is an agent-native operations workspace for manufacturing procurement teams. It turns scattered late orders, capacity risks, price mismatches, missing shipping information, certificate expirations, quality holds, MOQ conflicts, and unanswered RFQs into governed resolution work.

Unlike an analytics dashboard or chat wrapper, ProcureResolve collects evidence, measures exposure, selects a policy-backed playbook, drafts actions and communication, pauses for a named buyer, executes approved actions through controlled tools, and verifies the result with a correlated audit trail.

> Phase 1 uses synthetic data and simulated email/ERP actions. It is a product demonstration, not a production integration.

## Core loop

Detect → investigate evidence → triage exposure → plan resolution → draft communication → approve → simulate execution → audit → verify.

## Architecture

- `backend/`: FastAPI, Pydantic, SQLAlchemy, Alembic, SQLite/PostgreSQL-compatible configuration, and deterministic mock agents.
- `frontend/`: React, TypeScript, Vite, Tailwind CSS, Vitest, and Playwright.
- Five roles: Intake, Triage, Resolution Planner, Communication, and Execution & Audit.
- Durable workflow and immutable recommendation/approval payload versions.
- Optional OpenAI provider behind the same typed provider boundary; mock mode is the default.

See [ARCHITECTURE.md](ARCHITECTURE.md), [product spec](docs/product-spec.md), and [agent workflow](docs/agent-workflow.md).

## Quick start

```bash
cd backend
uv sync --extra dev
uv run alembic upgrade head
uv run python -m app.seed
uv run uvicorn app.main:app --reload --port 48000
```

In another terminal:

```bash
cd frontend
pnpm install
pnpm dev
```

Open `http://localhost:5173`. The demo user is **Maya Chen** (`maya.chen@procure-resolve.demo`); no password or external credential is required. API documentation is at `http://localhost:48000/docs`.

Docker alternative: `docker compose up --build`, then open `http://localhost:3000`.

## Verification

```bash
cd backend && uv run pytest && uv run ruff check . && uv run mypy app && uv run python -m compileall -q app
cd frontend && pnpm test && pnpm lint && pnpm typecheck && pnpm build && pnpm test:e2e
git diff --check
```

## Screenshots

Screenshots produced during browser verification are described in [docs/screenshots/README.md](docs/screenshots/README.md).

## Limitations and roadmap

Phase 1 excludes real email/ERP writes, production authentication, multi-tenancy, background queues, and autonomous high-impact execution. Phase 2 should add production identity/RBAC, tenant isolation, asynchronous orchestration, read-only ERP/email ingestion with prompt-injection defenses, sandboxed connector certification, and PostgreSQL deployment/observability.
