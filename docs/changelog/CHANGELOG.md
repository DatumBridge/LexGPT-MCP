# Changelog

## 2026-12-10

### Added

- LexGPT MCP façade for Lexcentra `search_legal_documents` and `fetch_legal_article`.
- CLI loopback OAuth (`python -m app.cli auth`) and the Integrations `lexgpt` channel (PKCE, refresh rotation, revoke on disconnect).

### Changed

### Fixed

- The MCP resource stays `https://proxy.lexcentra.ai/extmcp/mcp`. Discovery uses `/.well-known/oauth-protected-resource/extmcp/mcp` and does not substitute `/mcp`.

### Removed
