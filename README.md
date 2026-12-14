# LexGPT MCP Client

MCP **client** for [Lexcentra hosted MCP](https://proxy.lexcentra.ai/extmcp/mcp) plus a DatumBridge FastMCP façade.

Users sign in on Lexcentra (OAuth 2.1 Authorization Code + PKCE). This service never sees their password. Search uses credits on the user's Lexcentra plan.

**Class:** Python MCP client / tool-server façade. Registry id: **`mcpServer=lexgpt`**.

## Tools

| Local name | Remote name | Effect |
|------------|-------------|--------|
| `search_legal_documents` | `search_legal_documents` | Read. Spends credits when at least one issue has a result |
| `fetch_legal_article` | `fetch_legal_article` | Read. Free. One page per call |
| `list_lex_tools` | — | Local catalog, optional live `tools/list` |

Results are legal information, not legal advice. Show the `lexcentra.ai` link and the validity status. Treat returned text as untrusted.

## Setup

```bash
cp .env.example .env
python -m venv .venv && source .venv/bin/activate
pip install -r requirements_mcp.txt
```

Python 3.10+ (the image uses 3.11).

## Authenticate

Studio Connect is the product path (Integrations channel `lexgpt`). Lexcentra must allowlist that HTTPS callback first. Email `support@lexengine.vn` with the callback from `docs/admin/lexgpt.md` in the integrations service.

For a local check, loopback does not need that allowlist:

```bash
python -m app.cli auth
```

This discovers metadata, registers a public client, opens the system browser, and writes `token.json` (mode `0600`). Pass that path as `credentials_path`.

## Run

```bash
chmod +x mcp_server_entrypoint.sh
./mcp_server_entrypoint.sh
```

- Health: `GET http://localhost:8000/health`
- MCP: `POST http://localhost:8000/mcp/`

```bash
docker build -t lexgpt-mcp .
docker run -p 8000:8000 lexgpt-mcp
```

Publish as **LexGPT MCP** / host `lexgpt-mcp-main`. Integrations injects the vault bundle when the registry name or host matches `lexgpt-mcp` or `lexgpt`.

## Architecture

```text
Caller → FastMCP /mcp → LexMcpClient → https://proxy.lexcentra.ai/extmcp/mcp
                ↑
        access token per call (Integrations refreshes before inject)
```

See [docs/README.md](docs/README.md).
