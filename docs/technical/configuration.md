# Configuration

| Variable | Default | Purpose |
|----------|---------|---------|
| `PORT` | `8000` | HTTP listen port |
| `LEXGPT_MCP_URL` | `https://proxy.lexcentra.ai/extmcp/mcp` | Upstream MCP resource. Must be `https` on `*.lexcentra.ai` |
| `LEXGPT_MCP_PROTOCOL_VERSION` | `2025-11-25` | Protocol header after initialize |
| `LEXGPT_HTTP_TIMEOUT_SEC` | `35` | Minimum 30 |
| `LEXGPT_TOKEN_REFRESH_SKEW_SEC` | `300` | CLI refresh lead time |
| `LEXGPT_CREDENTIALS_DIR` | project directory | Jail for `credentials_path` |
| `OAUTH_REDIRECT_URI` | `http://127.0.0.1:8765/callback` | CLI only. Path must be `/callback` |
| `OAUTH_LISTEN_HOST` | `127.0.0.1` | `127.0.0.1` or `localhost` |
| `OAUTH_LISTEN_PORT` | `8765` | Loopback port |
| `LEXGPT_OAUTH_CLIENT_NAME` | `DatumBridge LexGPT` | Consent screen name |
| `LEXGPT_OAUTH_CLIENT_ID` | empty | When set, skip dynamic registration |

Platform Connect settings live on `datumbridge-integrations`, not in this image. See `docs/technical/integrations.md`.
