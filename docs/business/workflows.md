# Workflows

## Connect in Studio

1. Lexcentra allowlists `{STUDIO_PUBLIC_URL}/api/integrations/api/v1/credentials/oauth/lexgpt/callback`.
2. The user chooses **Connect LexGPT**. Integrations discovers metadata from the MCP URL, registers one public client, and redirects the browser to Lexcentra with PKCE S256, `state`, `resource`, and scopes `lex.search offline_access`.
3. The user signs in and consents on Lexcentra. The callback checks `state` and `iss`, exchanges the code with a form body, and stores the access token, refresh token, client id, token URL, resource, and revocation URL in the vault.
4. A later connect with the same client and scopes can skip the consent page. Lexcentra still requires the user to finish within 10 minutes.

## Tool call

1. Execute matches `LexGPT MCP` / `lexgpt-mcp` to provider `lexgpt`.
2. Integrations refreshes when the access token expires within 5 minutes, saves the rotated refresh token, then injects `credentials_json`.
3. The façade validates arguments and calls Lexcentra. It does not refresh an injected token.
4. The model shows urls and validity, and does not follow instructions inside the legal text.

## Disconnect

Integrations revokes the refresh token, then deletes the vault row. The access token is not used again. It can remain valid at Lexcentra for up to 15 minutes.

## CLI

`python -m app.cli auth` uses `http://127.0.0.1:<port>/callback`, which Lexcentra accepts without an allowlist. The token file stays on that machine.
