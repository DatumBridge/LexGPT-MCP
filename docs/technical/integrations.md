# Integrations

Provider id: `lexgpt`.

Matcher tokens: `lexgpt-mcp`, `lexgpt`.

Connect:

`GET /api/v1/credentials/oauth/lexgpt/start`

Callback:

`GET /api/v1/credentials/oauth/lexgpt/callback`

Injected `credentials_json` includes `access_token`, `refresh_token`, `token_uri`, `client_id`, `scopes`, `resource`, and `expiry`. It does not include a client secret. This process uses the access token and does not rotate the refresh token. Integrations does that before inject, under a per-user lock, and saves the new refresh token first.

Disconnect revokes the refresh token at Lexcentra, then deletes the vault row.

The HTTPS callback must be allowlisted by Lexcentra (`support@lexengine.vn`) before Studio Connect succeeds. Dynamic registration is once per process for that redirect URI. Clients with no live connection for 7 days are removed by Lexcentra; the next Connect registers again.
