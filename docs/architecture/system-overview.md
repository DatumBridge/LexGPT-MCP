# System overview

`lexgpt-mcp` is a tool-server façade. Lexcentra hosts the MCP server at `https://proxy.lexcentra.ai/extmcp/mcp`. This process forwards two read-only tools with the connected user's access token.

The server is stateless: Lexcentra does not issue `Mcp-Session-Id`. Each tool call sends `initialize`, `notifications/initialized`, then `tools/call`.

Search can spend the user's Lexcentra credits. Fetch does not. Answers are legal information, not legal advice.

## What changed

The façade exists so Studio and the execution engine call Lexcentra through the same MCP registry path as other connectors, without reimplementing legal search.
