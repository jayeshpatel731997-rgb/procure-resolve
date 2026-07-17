export class GatewayError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export class BackendClient {
  constructor(
    private baseUrl = process.env.PROCURE_RESOLVE_API_URL ?? "http://127.0.0.1:48000",
    private serviceKey = process.env.PROCURE_RESOLVE_GATEWAY_KEY ?? "procure-resolve-demo-gateway",
    private fetcher: typeof fetch = fetch,
  ) {
    const parsed = new URL(this.baseUrl);
    if (!["http:", "https:"].includes(parsed.protocol)) throw new Error("Backend URL must use HTTP(S)");
  }

  async request(path: string, init: RequestInit = {}) {
    if (!path.startsWith("/api/agent/v1/")) throw new Error("Gateway path is outside the agent API namespace");
    const response = await this.fetcher(new URL(path, this.baseUrl), {
      ...init,
      signal: AbortSignal.timeout(10_000),
      headers: { "Content-Type": "application/json", "X-ProcureResolve-Gateway-Key": this.serviceKey, ...(init.headers ?? {}) },
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = typeof body?.detail === "string" ? body.detail : body?.error?.message;
      throw new GatewayError(response.status, detail || "ProcureResolve request failed safely");
    }
    return body;
  }
}
