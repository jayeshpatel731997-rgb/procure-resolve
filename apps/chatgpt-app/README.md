# ProcureResolve ChatGPT app

Private demonstration MCP gateway and React widget. FastAPI is the source of truth; this package has no database access.

```bash
pnpm install
pnpm build
pnpm start
```

Environment: `PROCURE_RESOLVE_API_URL`, `PROCURE_RESOLVE_GATEWAY_KEY`, `MCP_DEMO_ACCESS_TOKEN`, `MCP_ALLOWED_ORIGINS`, and optional `PORT`. MCP clients must send the demo token as an `Authorization: Bearer` header. The deterministic defaults work locally without private credentials. Run `pnpm test && pnpm lint && pnpm typecheck && pnpm build && pnpm build:server && pnpm test:e2e`.

The development-only `?fixture=success|failure` harness verifies the embedded widget without putting a backend credential in browser code. Real MCP calls always pass through the server.
