# Database

`lexgpt-mcp` has no database.

OAuth tokens for Studio users are stored by `datumbridge-integrations` in the existing credential vault (`user_credentials`), encrypted with `CREDENTIAL_VAULT_KEY`. The Lexcentra bundle adds `resource` and `revocation_uri` on the same OAuth JSON document. No new collection or migration.

CLI `token.json` is a local file outside the platform database.
