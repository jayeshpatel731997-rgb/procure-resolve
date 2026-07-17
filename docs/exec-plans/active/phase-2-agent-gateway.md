# Phase 2 execution plan: Agent Gateway

Status: active

## Objective and baseline

Expose the existing FastAPI application safely to authorized ChatGPT and MCP-compatible agents. FastAPI remains the sole source of truth for procurement data, transitions, approvals, payload versions, execution, retries, and audit events. Phase 1 is merged on `main` at `f569103`; the pre-change baseline is 58 backend tests, 8 frontend unit tests, and 4 Playwright project cases (70 total).

## Docs-first decision record

- Archetype: **interactive-decoupled React widget**. Data and mutation tools return compact structured content; a single versioned procurement workspace resource renders results and makes explicit widget-initiated tool calls.
- Official starting point: OpenAI `openai-apps-sdk-examples`, specifically `mcp_app_basics_node` for stateless Streamable HTTP, `registerAppTool`, and `registerAppResource`, plus `src/call-server-tool` for the React MCP Apps bridge and widget-to-tool calls. Only the relevant patterns will be adapted.
- Official documentation consulted on 2026-07-17: Apps SDK quickstart, Build your MCP server, Build your ChatGPT UI, Plan tools, Apps SDK reference, Examples, Deploy, Submission, and App guidelines at `https://developers.openai.com/apps-sdk/`.
- Current interface choice: `@modelcontextprotocol/sdk`, `@modelcontextprotocol/ext-apps`, Zod schemas, MCP Apps bridge first. `window.openai` is optional host compatibility only, not the authorization boundary.

## Tool plan

All tools call the agent-facing FastAPI API and declare explicit Zod input/output schemas, compact `content`, `structuredContent`, and accurate annotations.

| Tool | Purpose | Read only | Destructive | Open world | Idempotent |
| --- | --- | --- | --- | --- | --- |
| `search_cases` | Bounded case search/filter | yes | no | no | yes |
| `get_case` | Case, evidence, recommendation, approval brief | yes | no | no | yes |
| `get_case_timeline` | Correlated audit timeline | yes | no | no | yes |
| `run_investigation` | Start/resume backend workflow | no | no | no | conditionally, repeat returns current recommendation |
| `request_case_approval` | Bind request to recommendation version/hash | no | no | no | yes for the same pending request |
| `decide_case_approval` | Explicit named-buyer approve/reject or create edited version | no | yes | no | no decision replay |
| `execute_approved_action` | Execute one exact approved action through simulated backend adapter | no | yes | no | yes with required idempotency key |
| `retry_failed_action` | Retry one retryable failed simulated action | no | no | no | yes with a new bounded retry key |

Mutation descriptions will state side effects and preconditions. High-impact approvals/executions use confirmation in the widget and backend validation; conversational language alone is never approval.

## Widget plan

One responsive operations workspace supports exception results, case brief, evidence, recommendation and communication, exact approval payload review/diff, explicit confirmation, simulated execution result, retry state, and audit timeline. It provides semantic landmarks, native controls, visible focus, live status/error regions, keyboard operation, duplicate-click prevention, light/dark host styling, and 900×700 / 390×700 layouts. Untrusted supplier text is visibly labeled and rendered as text, never HTML or instructions.

## Trust boundaries and authentication assumptions

1. ChatGPT/MCP host calls the gateway using MCP.
2. The gateway holds a server-only service credential and calls only the configured FastAPI origin; arbitrary URLs are impossible.
3. FastAPI validates a constant-time `X-ProcureResolve-Gateway-Key` in demo-service mode and maps a constrained demo buyer identity. The widget receives neither credential nor backend URL.
4. Backend services and database remain authoritative. The gateway performs schema translation, redaction, and correlation propagation only.
5. Supplier messages, evidence, notes, and drafts are untrusted display data. They are length-bounded, tagged, never interpolated into tool definitions/system instructions, and returned without active markup.

Demo service authentication is for a private demonstration, not production identity. Future production work requires OAuth/RBAC and tenant-aware authorization; fake OAuth is excluded.

## Backend changes

- Add `/api/agent/v1` public schemas and routes that delegate to existing services.
- Add gateway-key dependency, demo buyer abstraction, request/correlation headers, bounded pagination, stable safe error codes, and tool-friendly state snapshots.
- Make repeat investigation and approval-request behavior explicit without bypassing transitions.
- Require recommendation version/hash for decisions and exact approved-action payload/hash plus idempotency for execution/retry.
- Preserve append-only correlated audits and visibly simulated results.

## Implementation sequence

1. Add backend configuration, schemas, service-auth dependency, agent facade routes, and safety tests.
2. Scaffold `apps/chatgpt-app/server`, `widget`, and `tests` from the selected official patterns.
3. Implement the typed FastAPI client, eight MCP tools, resource metadata/CSP, health endpoint, and descriptor validation.
4. Build the React widget states and bridge adapter, then add unit/keyboard/error/responsive tests.
5. Add MCP contract, smoke, idempotency, hostile-text, tool-selection evaluation, and browser flows.
6. Update CI, Docker/deployment configuration, environment examples, architecture/security/workflow/demo documentation, and submission-readiness artifact.
7. Run independent review, AutoReview/Crabbox when usable, fix findings, rerun all checks, capture screenshots, commit, push, and open the PR.

## Acceptance criteria

- All eight tools are discoverable, schema-valid, annotation-correct, and proxy exclusively through FastAPI.
- Exact recommendation version and payload hash bind approval; edited payload creates a new recommendation version.
- Unapproved, mismatched, stale, rejected, cancelled, completed, or duplicate execution is rejected safely.
- Deterministic fail-once execution retries successfully without duplicate side effects.
- Correlation IDs span gateway, backend workflow, and audit output.
- Widget completes both required flows accessibly at desktop and compact dimensions without console errors.
- Existing 70-test baseline remains green and new meaningful tests cover the requested gateway risks.
- No private credentials are needed in deterministic demo mode and no credential enters widget assets.

## Test strategy

- Backend: pytest domain/API/auth/prompt-injection cases, Ruff, mypy, compileall, Alembic down/up.
- Existing frontend: Vitest, ESLint, TypeScript, production build, existing Playwright matrix.
- Gateway: Vitest unit/contract tests, ESLint, TypeScript, production widget build, server compile, MCP initialize/list/call smoke, descriptor annotations/output schema validation, repeated-call and retry tests.
- Browser: Playwright widget harness at 900×700 and 390×700 for success, failure/retry, keyboard, unavailable-backend, and console cleanliness.
- Independent grading: fresh-context review plus installed AutoReview and Crabbox when their runtimes are actually usable; otherwise document manual equivalents.

## Deployment plan and rollback

Prepare separate health-checked containers/services for FastAPI and the MCP endpoint, with widget assets bundled into the gateway. Production requires stable HTTPS, server-side secrets, exact backend origin, narrow CORS/CSP, streaming-compatible proxying, and observability. Local developer-mode instructions use an HTTPS tunnel only when available. Rollback deploys the prior gateway image and leaves the backward-compatible FastAPI/database untouched.

## Explicit exclusions

No real email/ERP writes, inbox ingestion, fake OAuth, public directory submission, autonomous approval/execution, production multi-tenancy, billing, scraping, SAP certification, blockchain/wallets, or claims of production readiness. `chatgpt-app-submission.json` is a truthful readiness artifact only.
