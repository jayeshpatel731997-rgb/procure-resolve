# Agent workflow

`pending → investigating → recommendation_ready → awaiting_approval → approved → executing → completed`

Failure and cancellation are explicit terminal/repair paths. Failed retryable executions may return to executing; rejected approvals return to recommendation-ready without deleting the original.

1. Intake links case records and identifies evidence gaps.
2. Triage classifies urgency, exposure, confidence, facts, and assumptions.
3. Resolution Planner retrieves the matching playbook and proposes ordered actions; it cannot execute.
4. Communication drafts factual supplier/internal text with assumptions separated.
5. Execution & Audit accepts only approved action versions, invokes simulated tools, records attempts, and verifies completion.

The deterministic mock provider is default. The optional OpenAI provider uses current Agents SDK structured outputs behind the same contract and reports failures rather than silently falling back.

