import { BackendClient } from "./backend-client.js";
import type { ToolDefinition } from "./contracts.js";

type Args = Record<string, any>;

export async function callBackendTool(def: ToolDefinition, args: Args, client = new BackendClient()) {
  const enc = encodeURIComponent;
  let data: any;
  if (def.name === "search_cases") {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(args)) if (value !== undefined) params.set(key === "status" ? "state" : key, String(value));
    data = await client.request(`/api/agent/v1/cases?${params}`);
  } else if (def.name === "get_case") data = await client.request(`/api/agent/v1/cases/${enc(args.case_id)}`);
  else if (def.name === "get_case_timeline") data = await client.request(`/api/agent/v1/cases/${enc(args.case_id)}/timeline`);
  else if (def.name === "run_investigation") data = await client.request(`/api/agent/v1/cases/${enc(args.case_id)}/investigate`, { method: "POST" });
  else if (def.name === "request_case_approval") data = await client.request(`/api/agent/v1/cases/${enc(args.case_id)}/approval-requests`, { method: "POST", body: JSON.stringify(args) });
  else if (def.name === "decide_case_approval") data = await client.request(`/api/agent/v1/approvals/${enc(args.approval_id)}/decision`, { method: "POST", body: JSON.stringify(args) });
  else data = await client.request(def.name === "retry_failed_action" ? "/api/agent/v1/actions/retry" : "/api/agent/v1/actions/execute", { method: "POST", headers: { "Idempotency-Key": args.idempotency_key }, body: JSON.stringify({ approved_action_id: args.approved_action_id, recommendation_version: args.recommendation_version, payload_hash: args.payload_hash, payload: args.payload }) });

  const correlationId = data?.correlation_id ?? data?.case?.correlation_id;
  const widgetData = data;
  const safeData = structuredClone(data);
  for (const evidence of safeData?.evidence ?? []) evidence.content = "[Untrusted evidence content is displayed only in the widget]";
  if (safeData?.recommendation?.communication) safeData.recommendation.communication = { subject: "[Draft displayed only in the widget]", body: "[Untrusted communication draft displayed only in the widget]" };
  if (safeData?.recommendation?.summary) safeData.recommendation.summary = "Policy-backed recommendation available for review in the widget.";
  return {
    content: [{ type: "text" as const, text: `${def.title} completed in ProcureResolve${data?.simulated ? " (simulated actions only)" : ""}. Review the structured result before any next mutation.` }],
    structuredContent: { view: def.view, data: safeData, simulated: true, ...(correlationId ? { correlation_id: correlationId } : {}) },
    _meta: { "procureResolve/widgetData": widgetData, "procureResolve/untrustedData": ["evidence", "recommendation.communication", "recommendation.summary"], "procureResolve/simulation": true },
  };
}
