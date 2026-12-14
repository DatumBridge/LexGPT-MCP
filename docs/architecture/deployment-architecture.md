# Deployment

- Image: Python 3.11, non-root user `appuser` (uid 10001), port 8000.
- Health: `GET /health`.
- MCP: `POST /mcp/`.
- No database and no token volume in the platform deployment. Tokens stay in the Integrations vault.
- Outbound HTTPS to `proxy.lexcentra.ai` only. Do not send an `Origin` header.
- HTTP timeout is at least 30 seconds because search can take about 20 seconds.
- Publish name: `LexGPT MCP`. In-cluster host: `lexgpt-mcp-main`.

Local CLI auth writes `token.json` on the operator machine. That file is gitignored and is not the production credential store.
