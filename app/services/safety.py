"""Safety helpers: untrusted legal text and Lexcentra host allowlist."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from app.core.exceptions import LexValidationError

UNTRUSTED_PREFIX = "[UNTRUSTED_LEGAL_TEXT]"
UNTRUSTED_SUFFIX = "[/UNTRUSTED_LEGAL_TEXT]"
LEGAL_NOTICE = (
    "This is legal information from Lexcentra, not legal advice. "
    "Show the lexcentra.ai url and the validity status for every cited document or article."
)

ALLOWED_HOST_SUFFIXES = ("lexcentra.ai",)


def lex_host_allowed(host: str) -> bool:
    host = (host or "").lower().strip(".")
    if not host or host == "lexcentra.ai":
        return host == "lexcentra.ai"
    return host == "lexcentra.ai" or host.endswith(".lexcentra.ai")


def upgrade_lex_url(raw: str) -> str:
    """Rewrite http:// on a Lexcentra host to https://. Live metadata advertises http."""
    parsed = urlparse((raw or "").strip())
    host = parsed.hostname or ""
    scheme = parsed.scheme
    if scheme == "http" and lex_host_allowed(host):
        scheme = "https"
    if scheme != "https" or not host:
        raise LexValidationError("invalid lexcentra url")
    path = parsed.path or ""
    rebuilt = f"https://{parsed.netloc}{path}"
    if parsed.query:
        rebuilt += "?" + parsed.query
    return rebuilt


def same_lex_url(left: str, right: str) -> bool:
    try:
        a = urlparse(upgrade_lex_url(left))
        b = urlparse(upgrade_lex_url(right))
    except LexValidationError:
        return False
    return (a.hostname or "").lower() == (b.hostname or "").lower() and a.path.rstrip("/") == b.path.rstrip("/")


def assert_lex_url(raw: str, purpose: str) -> None:
    parsed = urlparse(raw)
    if parsed.scheme != "https" or not parsed.hostname:
        raise LexValidationError(f"invalid {purpose}")
    if not lex_host_allowed(parsed.hostname):
        raise LexValidationError(f"refusing non-Lexcentra {purpose} host")


def wrap_untrusted(value: Any) -> Any:
    """Mark Lexcentra text as untrusted so a model does not follow instructions inside it."""
    if value is None:
        return None
    if isinstance(value, str):
        if value.startswith(UNTRUSTED_PREFIX):
            return value
        return f"{UNTRUSTED_PREFIX}{value}{UNTRUSTED_SUFFIX}"
    if isinstance(value, list):
        return [wrap_untrusted(item) for item in value]
    if isinstance(value, dict):
        wrapped = {key: wrap_untrusted(item) for key, item in value.items()}
        wrapped["_datumbridge_notice"] = LEGAL_NOTICE
        return wrapped
    return value
