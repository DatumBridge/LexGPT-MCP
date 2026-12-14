# Components

```text
FastMCP tools
  list_lex_tools
  search_legal_documents
  fetch_legal_article
        │
        ▼
LexMcpClient ──Bearer──► Lexcentra MCP (proxy.lexcentra.ai)
        │
        ▼
OAuth helper (CLI loopback only)

Integrations vault ──credentials_json──► tool arguments
        │
        └─ refresh + persist rotated refresh token before inject
```

Argument checks run in this process before the upstream call. Lexcentra remains the authority for credit, validity, and article text.
