# ProcureResolve Phase 1 MVP Execution Plan

## Assumptions

- The repository is a starter containing only a license, Python-oriented ignore file, and placeholder README.
- Demo and CI use SQLite and deterministic synthetic data; PostgreSQL is supported through `DATABASE_URL`.
- The mock agent provider is the default. The optional OpenAI provider is server-only and never silently replaces a failed provider.
- All email and ERP effects are simulated and visibly labelled. The demo user is a replaceable service boundary, not production authentication.
- Phase 1 runs workflow steps synchronously behind HTTP commands while persisting every checkpoint for restart-safe resumption.

## Architecture decisions

- Monorepo: FastAPI/Pydantic/SQLAlchemy/Alembic backend and React/TypeScript/Vite/Tailwind frontend.
- Business rules live in backend domain/services rather than route handlers or provider prompts.
- Five meaningful agent roles share typed Pydantic contracts and an explicit persisted state machine.
- Policies are versioned database records retrieved before recommendations are generated.
- Recommendations and approved payloads are immutable versions; edits create new versions and require new approval.
- Execution requires an approved payload hash and idempotency key, and all tool effects go through typed simulated adapters.
- Audit events are append-only and correlated across cases, runs, approvals, and executions.

## Implementation sequence

1. Establish project configuration, database session management, models, migrations, and deterministic seed data.
2. Implement calculations, policies, workflow transitions, providers, five agent roles, approval safety, simulated tools, retry, and audit services.
3. Expose validated REST endpoints with stable errors, pagination, dependency injection, transactions, and OpenAPI documentation.
4. Build the responsive operations workspace: overview, inbox, case workspace, approval queue, and audit/policies.
5. Add backend, frontend, and browser tests plus Docker and GitHub Actions automation.
6. Complete product, architecture, security, workflow, data model, demo, and contributor documentation.
7. Run all checks, desktop/mobile browser verification, AutoReview, an independent review pass, and final diff/secret inspection.

## Acceptance criteria

- Runs without private credentials and seeds all eight labelled synthetic exception scenarios and their playbooks.
- The $185,000 late-PO scenario proceeds from investigation through approval, simulated execution, audit, and completion.
- A deterministic fail-once scenario succeeds on safe retry without duplicate effects.
- No action executes without a recommendation, visible versioned payload, recorded approver, matching payload hash, and idempotency protection.
- Required REST screens and endpoints expose loading, empty, failure, stale-version, and responsive states.
- At least 40 meaningful automated tests cover domain, workflow, API, UI, and critical browser paths.
- Backend lint/type/compile/test/migration checks, frontend lint/type/test/build checks, Playwright, and `git diff --check` pass.
- Documentation and UI make no production-integration or autonomous-execution claims.

## Test strategy

- Unit-test exposure/severity rules, transitions, policy selection, structured outputs, mock behavior, payload hashing/versioning, and retry classification.
- Integration-test migrations, transactions, audit immutability, approval gates, idempotent execution, filtering, pagination, and structured errors.
- Component-test accessible tables, filters, charts, approvals, payload diffs, timeline, and error/empty states.
- Playwright-test the primary late-PO workflow and responsive layouts at 1440x900 and 390x844 with console-error assertions.
- Run security/dependency review, AutoReview, and a fresh independent verification pass before delivery.

## Known Phase 1 limitations

- No real email, Outlook, Gmail, ERP, payment, marketplace, browser-scraping, or supplier-network integrations.
- No production authentication, authorization, multi-tenancy, background queue, HA deployment, or autonomous high-impact execution.
- OpenAI execution is optional and not exercised by credential-free CI; deterministic mock mode is the supported demo path.
- SQLite is the zero-configuration reference database; production PostgreSQL operations and scale testing are deferred.
