# lexgpt-mcp

**Class:** Python MCP client / tool-server façade (not a relay).

Lexcentra hosts the MCP server. This service forwards two read-only tools and does not wrap a separate REST API.

| Item | Value |
|------|--------|
| Registry id | `lexgpt` |
| Publish name | LexGPT MCP |
| Host | `lexgpt-mcp-main` |
| Upstream | `https://proxy.lexcentra.ai/extmcp/mcp` |
| Auth | OAuth 2.1 Authorization Code + PKCE S256, public client |
| Vault provider | `lexgpt` (Integrations refreshes and stores rotated refresh tokens) |

Tools: `search_legal_documents`, `fetch_legal_article`, `list_lex_tools`.

No WebSocket, pairing, or edge catalog.
