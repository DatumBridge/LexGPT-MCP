"""Static catalog of the two Lexcentra read tools."""

from __future__ import annotations

from typing import Any, Dict, List

LEX_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "search_legal_documents",
        "description": "Find Vietnamese legal documents and articles for 1–5 issues, with validity on the asked date.",
        "side_effect": False,
        "credits": "charged when at least one issue has a result",
    },
    {
        "name": "fetch_legal_article",
        "description": "Read one article version that applies on a date. One page per call.",
        "side_effect": False,
        "credits": "free",
    },
]


def catalog_as_dicts() -> List[Dict[str, Any]]:
    return [dict(item) for item in LEX_TOOLS]
