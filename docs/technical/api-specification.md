# API

## Health

`GET /health` → `{ "status": "ok", "service": "lexgpt-mcp", "upstream": "<mcp url>", "tools": 3 }`

## MCP

`POST /mcp/` JSON-RPC. Tools:

### search_legal_documents

| Field | Rule |
|-------|------|
| `query` | One issue. Vietnamese sentence, 5–1000 characters. Mutually exclusive with `issues_json` |
| `as_of_date` | Optional `YYYY-MM-DD` |
| `issues_json` | JSON array of 1–5 `{query, as_of_date?}` |
| `include_expired` | Optional. Sent only when true |
| `credentials_json` or `credentials_path` | Required |

Upstream name: `search_legal_documents`.

### fetch_legal_article

| Field | Rule |
|-------|------|
| `article` | `art:<digits>` |
| `as_of_date` | Optional `YYYY-MM-DD` |
| `page` | 1–1000, default 1 |
| credentials | Required |

Upstream name: `fetch_legal_article`.

### list_lex_tools

Returns the local catalog. `include_live=true` also calls upstream `tools/list` when credentials are present.

## Errors

Local validation uses `error_code` `INVALID_INPUT` or `CREDENTIALS_REQUIRED` and does not call Lexcentra.

Upstream tool failures stay `is_error: true` with Lexcentra's Vietnamese `message` (for example `INSUFFICIENT_CREDIT`, `NO_ELIGIBLE_PACK`, `ARTICLE_ID_UNKNOWN`, `RATE_LIMITED`, `SYSTEM_ERROR`). Show that message to the user.

HTTP 401 from Lexcentra on an injected token is `REAUTH_REQUIRED`. Connect again if refresh already failed in Integrations. CLI token files refresh once and retry once.

## OAuth (CLI and Integrations)

Discovery starts from `POST` MCP without a token, reads `resource_metadata` from `WWW-Authenticate`, then authorization-server metadata. Token requests are `application/x-www-form-urlencoded` and include `resource`. Public client (`token_endpoint_auth_method=none`). No client secret.
