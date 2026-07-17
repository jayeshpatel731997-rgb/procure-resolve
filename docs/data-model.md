# Data model

Supplier and purchase-order records provide business context. A procurement case owns events, evidence, agent runs, recommendations, approvals, approved actions, communications, execution attempts, and audit linkage. Policies are selected by exception type and versioned when edited. Users identify approvers.

Every table uses a stable UUID and created/updated UTC timestamps. Status-bearing records use explicit strings constrained by application enums. Recommendation actions and approval payloads are immutable JSON snapshots with a canonical SHA-256 hash. Execution attempts have a unique idempotency key. Audit events are append-only by service convention and share the case correlation ID.

