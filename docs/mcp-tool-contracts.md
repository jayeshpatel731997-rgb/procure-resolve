# MCP tool contracts

The eight tools are `search_cases`, `get_case`, `get_case_timeline`, `run_investigation`, `request_case_approval`, `decide_case_approval`, `execute_approved_action`, and `retry_failed_action`. Each declares explicit Zod input/output schemas and all four behavior hints.

Retrieval tools are read-only. Investigation and approval-request tools mutate private workflow/audit state but are non-destructive. Approval decisions and initial execution are destructive because they authorize or perform high-impact business operations, although external effects remain simulated. No Phase 2 tool is open-world. Execution and retry require exact approved payloads and idempotency keys.

Model-visible content is a concise status sentence. Business records appear in `structuredContent`; untrusted evidence paths and simulation status are repeated in widget-only metadata. Correlation identifiers are returned only where needed for the requested audit workflow.
