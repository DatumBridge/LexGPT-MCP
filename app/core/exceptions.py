"""Typed errors for the Lexcentra MCP client. Messages must not contain tokens."""

from __future__ import annotations

from typing import Any, Optional


class LexMcpError(Exception):
    def __init__(
        self,
        message: str,
        *,
        error_code: str = "LEX_MCP_ERROR",
        retryable: bool = False,
        status_code: Optional[int] = None,
        original_error: Any = None,
    ):
        super().__init__(message)
        self.error_code = error_code
        self.retryable = retryable
        self.status_code = status_code
        self.original_error = original_error

    def to_dict(self) -> dict:
        original = None
        if self.original_error is not None:
            original = str(self.original_error)[:300]
        return {
            "error_code": self.error_code,
            "error_message": str(self),
            "retryable": self.retryable,
            "original_provider_error": original,
        }


class LexAuthError(LexMcpError):
    def __init__(self, message: str, **kwargs: Any):
        kwargs.setdefault("error_code", "REAUTH_REQUIRED")
        kwargs.setdefault("retryable", False)
        super().__init__(message, **kwargs)


class LexReauthRequired(LexAuthError):
    def __init__(self, message: str = "Lexcentra connection must be authorized again", **kwargs: Any):
        super().__init__(message, **kwargs)


class LexValidationError(LexMcpError):
    def __init__(self, message: str, **kwargs: Any):
        kwargs.setdefault("error_code", "INVALID_INPUT")
        kwargs.setdefault("retryable", False)
        super().__init__(message, **kwargs)


def normalize_provider_error(exc: Exception) -> LexMcpError:
    if isinstance(exc, LexMcpError):
        return exc
    return LexMcpError(
        "Lexcentra request failed",
        error_code="SYSTEM_ERROR",
        retryable=True,
        original_error=exc,
    )
