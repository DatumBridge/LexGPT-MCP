# Use cases

- Find which Vietnamese legal instrument and article address one or more issues on a given date.
- Read the article text that applies on that date, one page at a time.
- Tell the user the instrument is in force, expired, or not served (appendix), and link to Lexcentra.

Do not use this server to draft or review a filing. Lexcentra advertises `lex.draft` and `lex.review`, and this connector does not request those scopes.

Do not use it to download a corpus. Fetch is one page per call, from an id the search just returned.
