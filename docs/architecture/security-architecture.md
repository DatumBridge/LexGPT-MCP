# Security

Lexcentra signs the user in. This service does not collect a Lexcentra password.

| Rule | How it is met |
|------|----------------|
| Tokens stay off the browser, URLs, and logs | Vault ciphertext; CLI file mode `0600`; errors omit token values |
| PKCE S256 and one-time `state` | Integrations pending record; CLI memory |
| `iss` must match the discovered issuer | Integrations callback rejects a mismatch |
| Token is bound to one user | Vault key is the Integrations subject |
| Access token goes only to the Lexcentra MCP URL | Host must be `lexcentra.ai` or a subdomain |
| TLS | `https` only; certificate verification stays on |
| Disconnect revokes the refresh token | Integrations calls `/oauth2/revoke`, then deletes the vault row |
| No bulk download | `fetch_legal_article` returns one page per call |
| Untrusted text | Tool text is wrapped as `[UNTRUSTED_LEGAL_TEXT]` |

Injected `credentials_json` is not refreshed inside this process. A refresh rotates the refresh token, and only Integrations can save the new one. The CLI path (`credentials_path`) refreshes under a per-token lock and writes the new refresh token before the next call.

DCR clients with no live connection for 7 days are deleted by Lexcentra. Integrations registers again on process start (in-memory client id). A pinned `LEXGPT_OAUTH_CLIENT_ID` skips registration.

Web Connect does not work until Lexcentra allowlists the HTTPS callback. Loopback `http://127.0.0.1:<port>/callback` is accepted without that step and is only for the CLI.
