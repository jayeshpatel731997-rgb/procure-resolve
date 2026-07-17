# ChatGPT app

ProcureResolve uses an interactive-decoupled React widget backed by a stateless TypeScript MCP server. The server calls FastAPI; the widget calls MCP tools and receives no service credential.

## Local private demo

Start FastAPI on port 48000, then run `pnpm install && pnpm build && pnpm start` in `apps/chatgpt-app`. Configure `PROCURE_RESOLVE_API_URL`, `PROCURE_RESOLVE_GATEWAY_KEY`, and matching backend `GATEWAY_SERVICE_KEY` outside production source control.

The private MCP endpoint also requires `Authorization: Bearer $MCP_DEMO_ACCESS_TOKEN`. Use it with MCP clients that support static headers or place an identity-aware proxy in front of the gateway. Direct ChatGPT Developer Mode requires a supported production authentication flow or trusted proxy that supplies this server-side credential; fake OAuth is intentionally excluded. Refresh the app after descriptor changes. Developer Mode and tunnel verification must be reported only when actually performed.

Production preparation requires a stable HTTPS origin, managed server secrets, streaming support, narrow CORS/CSP, health monitoring, and tenant-aware authorization. Roll back by deploying the prior gateway image; the agent facade is additive and does not require a database downgrade.

Official sources: [Quickstart](https://developers.openai.com/apps-sdk/quickstart), [MCP server](https://developers.openai.com/apps-sdk/build/mcp-server), [ChatGPT UI](https://developers.openai.com/apps-sdk/build/chatgpt-ui), [tool planning](https://developers.openai.com/apps-sdk/plan/tools), [reference](https://developers.openai.com/apps-sdk/reference), [deployment](https://developers.openai.com/apps-sdk/deploy), and [app guidelines](https://developers.openai.com/apps-sdk/app-submission-guidelines). Starting code patterns came from OpenAI's `openai-apps-sdk-examples` `mcp_app_basics_node` and `call-server-tool` examples.
