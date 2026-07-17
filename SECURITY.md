# Security

Phase 1 is a credential-free demonstration. Provider keys are server-only environment variables; `.env` and databases are ignored. Inputs are Pydantic validated, searches and text fields are bounded, errors are sanitized, SQLAlchemy parameterizes queries, and there is no code execution or unsafe deserialization.

The execution authorization boundary requires an immutable recommendation, pending approval, named demo approver, exact payload hash, correct state, and idempotency key. External effects are simulated. Audit metadata avoids provider secrets and message bodies where not needed.

Future email ingestion must treat supplier content as untrusted data, isolate it from system instructions, strip active content, constrain retrieval, require citations, and test prompt-injection attempts. Production work also requires authentication/RBAC, tenant isolation, rate limiting, secret management, connector scopes, retention controls, dependency scanning, and incident telemetry.

## Phase 2 private gateway

The MCP server authenticates callers with a private-demo bearer token and authenticates to FastAPI with a separate server-only `X-ProcureResolve-Gateway-Key` checked with constant-time comparison. Defaults are deterministic demo configuration, not production identity. Neither credential is bundled into widget assets. Production requires managed secrets and user/tenant-aware OAuth or equivalent authorization.

Agent inputs are bounded and gateway URLs are fixed to the configured HTTP(S) backend. Exact recommendation version/hash binds approval; exact action payload/hash plus idempotency binds execution. Supplier messages, evidence, notes, and drafts are returned as explicitly marked untrusted data and excluded from model-visible narration. Prompts alone cannot grant approval. Email and ERP effects remain simulated.
