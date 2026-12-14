"""Stateless JSON-RPC client for the Lexcentra MCP server."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import CLIENT_NAME, CLIENT_VERSION, USER_AGENT, http_timeout_sec, mcp_url, protocol_version
from app.core.exceptions import LexAuthError, LexMcpError, LexReauthRequired, LexValidationError, normalize_provider_error
from app.services import oauth
from app.services.safety import assert_lex_url, upgrade_lex_url
from app.services.token_store import apply_token_response, load_credentials_dict, persist_if_path, token_needs_refresh

logger = logging.getLogger(__name__)

JSONRPC_VERSION = "2.0"


def mcp_headers(access_token: str, protocol: str) -> Dict[str, str]:
    """Bearer token in the header only. No Origin (server-side calls)."""
    return {
        "Authorization": f"Bearer {access_token}",
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
        "MCP-Protocol-Version": protocol,
    }


def decode_mcp_response(response: httpx.Response) -> Optional[Dict[str, Any]]:
    if not response.content:
        return None
    content_type = response.headers.get("content-type", "")
    if "json" not in content_type and "text/event-stream" not in content_type:
        return {}
    if "text/event-stream" in content_type:
        payload = None
        for line in response.text.splitlines():
            if line.startswith("data:"):
                raw = line[5:].strip()
                if not raw or raw == "[DONE]":
                    continue
                try:
                    import json

                    payload = json.loads(raw)
                except json.JSONDecodeError:
                    continue
        return payload if isinstance(payload, dict) else None
    try:
        body = response.json()
    except Exception as exc:
        raise LexMcpError(
            "Lexcentra MCP returned a non-JSON body",
            error_code="SYSTEM_ERROR",
            retryable=True,
            status_code=response.status_code,
            original_error=exc,
        ) from exc
    return body if isinstance(body, dict) else None


class LexMcpClient:
    """One client instance is one user token. Do not share it across users."""

    def __init__(
        self,
        credentials_path: Optional[str] = None,
        credentials_json: Optional[str] = None,
        creds: Optional[Dict[str, Any]] = None,
    ):
        if creds is not None:
            self._creds = dict(creds)
        else:
            self._creds = load_credentials_dict(credentials_path, credentials_json)
        self._credentials_path = credentials_path
        self._request_id = 0
        self._initialized = False
        self._protocol = protocol_version()

    def _next_id(self) -> int:
        self._request_id += 1
        return self._request_id

    def _resource(self) -> str:
        raw = str((self._creds or {}).get("resource") or mcp_url())
        try:
            return upgrade_lex_url(raw).rstrip("/")
        except LexValidationError:
            return mcp_url()

    def _ensure_fresh_token(self) -> None:
        # Vault-injected JSON is refreshed by Integrations before inject.
        # Refreshing here would rotate the refresh token without saving it back.
        if not self._credentials_path:
            return
        if not token_needs_refresh(self._creds):
            return
        self._refresh()

    def _refresh(self) -> None:
        refresh = self._creds.get("refresh_token")
        client_id = self._creds.get("client_id")
        token_endpoint = self._creds.get("token_uri") or self._creds.get("token_endpoint")
        if not refresh or not client_id or not token_endpoint:
            raise LexAuthError("Access token expired and refresh is not configured")
        resource = self._creds.get("resource") or self._resource()
        try:
            tokens = oauth.refresh_access_token(token_endpoint, refresh, client_id, resource)
        except LexReauthRequired:
            self._creds["access_token"] = ""
            self._creds["refresh_token"] = ""
            self._creds["revoked"] = True
            persist_if_path(self._credentials_path, self._creds)
            raise
        self._creds = apply_token_response(self._creds, tokens)
        persist_if_path(self._credentials_path, self._creds)
        logger.info("Refreshed Lexcentra access token")

    def _post(self, message: Dict[str, Any], allow_refresh: bool) -> Dict[str, Any]:
        self._ensure_fresh_token()
        token = self._creds.get("access_token")
        if not token:
            raise LexAuthError("Missing access_token")
        url = self._resource()
        assert_lex_url(url, "mcp_resource")
        timeout = httpx.Timeout(http_timeout_sec(), read=http_timeout_sec())
        try:
            with httpx.Client(timeout=timeout, follow_redirects=False) as client:
                response = client.post(url, headers=mcp_headers(token, self._protocol), json=message)
        except LexMcpError:
            raise
        except Exception as exc:
            raise normalize_provider_error(exc) from exc
        if response.status_code == 401 and allow_refresh and self._credentials_path:
            self._refresh()
            return self._post(message, allow_refresh=False)
        if response.status_code == 401:
            raise LexReauthRequired("Lexcentra rejected the access token")
        if response.status_code == 403:
            raise LexAuthError("Lexcentra refused the token scope or origin", status_code=403)
        if response.status_code == 413:
            raise LexMcpError("Lexcentra rejected the request body", error_code="INVALID_INPUT", status_code=413)
        if response.status_code >= 500:
            raise LexMcpError(
                "Lexcentra MCP is unavailable",
                error_code="SYSTEM_ERROR",
                retryable=True,
                status_code=response.status_code,
            )
        if response.status_code >= 300:
            raise LexMcpError(
                f"Lexcentra MCP HTTP {response.status_code}",
                error_code="SYSTEM_ERROR",
                retryable=response.status_code >= 500,
                status_code=response.status_code,
            )
        decoded = decode_mcp_response(response) or {}
        if decoded.get("error"):
            raise LexMcpError(
                "Lexcentra MCP rejected the request",
                error_code="SYSTEM_ERROR",
                retryable=False,
                original_error=str(decoded.get("error"))[:300],
            )
        return decoded

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        decoded = self._post(
            {
                "jsonrpc": JSONRPC_VERSION,
                "id": self._next_id(),
                "method": "initialize",
                "params": {
                    "protocolVersion": self._protocol,
                    "capabilities": {},
                    "clientInfo": {"name": CLIENT_NAME, "version": CLIENT_VERSION},
                },
            },
            allow_refresh=True,
        )
        result = decoded.get("result") if isinstance(decoded.get("result"), dict) else {}
        negotiated = result.get("protocolVersion")
        if isinstance(negotiated, str) and negotiated:
            self._protocol = negotiated
        self._post(
            {"jsonrpc": JSONRPC_VERSION, "method": "notifications/initialized"},
            allow_refresh=False,
        )
        self._initialized = True

    def list_tools(self) -> List[Dict[str, Any]]:
        self._ensure_initialized()
        decoded = self._post(
            {"jsonrpc": JSONRPC_VERSION, "id": self._next_id(), "method": "tools/list"},
            allow_refresh=True,
        )
        result = decoded.get("result") if isinstance(decoded.get("result"), dict) else {}
        tools = result.get("tools") or []
        return tools if isinstance(tools, list) else []

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        self._ensure_initialized()
        decoded = self._post(
            {
                "jsonrpc": JSONRPC_VERSION,
                "id": self._next_id(),
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            },
            allow_refresh=True,
        )
        result = decoded.get("result") if isinstance(decoded.get("result"), dict) else {}
        return {
            "tool": name,
            "content": result.get("content"),
            "parsed": result.get("structuredContent"),
            "is_error": bool(result.get("isError")),
        }
