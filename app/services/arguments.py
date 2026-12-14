"""Validate Lexcentra tool arguments before they are sent."""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.core.exceptions import LexValidationError

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ARTICLE = re.compile(r"^art:[0-9]+$")
_MAX_ISSUES = 5
_MIN_QUERY = 5
_MAX_QUERY = 1000
_MAX_PAGE = 1000
_MAX_BODY = 32 * 1024


def _date(value: Optional[str], field: str) -> Optional[str]:
    if value is None or not str(value).strip():
        return None
    text = str(value).strip()
    if not _DATE.match(text):
        raise LexValidationError(f"{field} must be YYYY-MM-DD")
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError as exc:
        raise LexValidationError(f"{field} is not a calendar date") from exc
    return text


def _issue(raw: Any, index: int) -> Dict[str, str]:
    if not isinstance(raw, dict):
        raise LexValidationError(f"issues[{index}] must be an object")
    query = str(raw.get("query") or "").strip()
    if len(query) < _MIN_QUERY or len(query) > _MAX_QUERY:
        raise LexValidationError(
            f"issues[{index}].query must be a Vietnamese sentence of {_MIN_QUERY}–{_MAX_QUERY} characters"
        )
    item: Dict[str, str] = {"query": query}
    as_of = _date(raw.get("as_of_date"), f"issues[{index}].as_of_date")
    if as_of:
        item["as_of_date"] = as_of
    return item


def build_search_arguments(
    query: Optional[str] = None,
    as_of_date: Optional[str] = None,
    issues_json: Optional[str] = None,
    include_expired: bool = False,
) -> Dict[str, Any]:
    """Build search_legal_documents arguments. One of query or issues_json."""
    has_query = bool(query and str(query).strip())
    has_issues = bool(issues_json and str(issues_json).strip())
    if has_query == has_issues:
        raise LexValidationError("Pass query or issues_json, not both and not neither")
    issues: List[Dict[str, str]]
    if has_issues:
        if len(issues_json or "") > _MAX_BODY:
            raise LexValidationError("issues_json is too large")
        try:
            parsed = json.loads(issues_json or "")
        except json.JSONDecodeError as exc:
            raise LexValidationError("issues_json must be a JSON array") from exc
        if not isinstance(parsed, list):
            raise LexValidationError("issues_json must be a JSON array")
        issues = [_issue(item, i) for i, item in enumerate(parsed)]
    else:
        issues = [_issue({"query": query, "as_of_date": as_of_date}, 0)]
    if not 1 <= len(issues) <= _MAX_ISSUES:
        raise LexValidationError(f"issues must contain 1–{_MAX_ISSUES} items")
    arguments: Dict[str, Any] = {"issues": issues}
    if include_expired:
        arguments["include_expired"] = True
    return arguments


def build_fetch_arguments(
    article: str,
    as_of_date: Optional[str] = None,
    page: int = 1,
) -> Dict[str, Any]:
    text = (article or "").strip()
    if not _ARTICLE.match(text):
        raise LexValidationError("article must look like art:<digits> from a search result")
    if page < 1 or page > _MAX_PAGE:
        raise LexValidationError(f"page must be 1–{_MAX_PAGE}")
    arguments: Dict[str, Any] = {"article": text, "page": page}
    as_of = _date(as_of_date, "as_of_date")
    if as_of:
        arguments["as_of_date"] = as_of
    return arguments
