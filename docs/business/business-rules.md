# Business rules

## BR-LEX-1 — Read only

`search_legal_documents` and `fetch_legal_article` do not create, edit, or delete legal documents.

## BR-LEX-2 — Credits

Search spends Lexcentra credits on the connected user's plan when at least one issue returns a result. No result, a tool error, and fetch do not spend credits. Related issues go in one search (maximum 5).

## BR-LEX-3 — Not legal advice

Every result must be presented as legal information. Show the lexcentra.ai `url` and the validity status at the asked date.

## BR-LEX-4 — Article ids

`article` must be `art:<digits>` taken from a search result. One fetch call reads one page (1–1000). A `next_page` value means another call, not a loop inside the tool.

## BR-LEX-5 — Query shape

Each issue `query` is one Vietnamese sentence of 5–1000 characters. `as_of_date` is `YYYY-MM-DD` when set.

## BR-LEX-6 — User account

The access token belongs to the user who connected LexGPT. Partners are not billed per search. A locked account, an ineligible pack, or `invalid_grant` on refresh requires Connect again.
