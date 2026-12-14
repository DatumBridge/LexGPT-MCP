# fetch_legal_article

Read one page of a legal article from an id returned by `search_legal_documents`.

## Arguments

- `article`: `art:<digits>` copied from a search hit. Do not guess.
- `as_of_date`: `YYYY-MM-DD`, usually the same date as the issue that found the article.
- `page`: 1–1000. One call returns one page (at most 30,000 characters).

## Result

Article text is in `content`. `structuredContent` includes the document, validity, `page`, `total_pages`, and `next_page`. When `next_page` is present, call this tool again with that page. This tool does not spend credits.

If the code is `APPENDIX_ARTICLE_NOT_SERVED`, send the user to the lexcentra.ai link instead of retrying. `ARTICLE_ID_UNKNOWN` means the id was not taken from search.

Show the url and the validity status. This is legal information, not legal advice.
