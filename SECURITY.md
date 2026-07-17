# Security

Phase 1 is a credential-free demonstration. Provider keys are server-only environment variables; `.env` and databases are ignored. Inputs are Pydantic validated, searches and text fields are bounded, errors are sanitized, SQLAlchemy parameterizes queries, and there is no code execution or unsafe deserialization.

The execution authorization boundary requires an immutable recommendation, pending approval, named demo approver, exact payload hash, correct state, and idempotency key. External effects are simulated. Audit metadata avoids provider secrets and message bodies where not needed.

Future email ingestion must treat supplier content as untrusted data, isolate it from system instructions, strip active content, constrain retrieval, require citations, and test prompt-injection attempts. Production work also requires authentication/RBAC, tenant isolation, rate limiting, secret management, connector scopes, retention controls, dependency scanning, and incident telemetry.

