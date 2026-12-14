"""OAuth 2.1 + PKCE for Lexcentra hosted MCP (RFC 9728, 8414, 7591, 7636, 8707, 9207)."""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import secrets
import threading
import time
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

from app.core.config import (
    SCOPES,
    USER_AGENT,
    http_timeout_sec,
    mcp_url,
    oauth_client_id_override,
    oauth_client_name,
)
from app.core.exceptions import LexAuthError, LexMcpError, LexReauthRequired, normalize_provider_error
from app.services.safety import assert_lex_url, same_lex_url, upgrade_lex_url

logger = logging.getLogger(__name__)

_METADATA_LOCK = threading.Lock()
_METADATA_CACHE: Dict[str, Any] = {}
_METADATA_AT = 0.0
_METADATA_TTL = 3600
_REFRESH_LOCKS: Dict[str, threading.Lock] = {}
_REFRESH_LOCKS_GUARD = threading.Lock()


def _timeout() -> float:
    return float(http_timeout_sec())


def _headers() -> Dict[str, str]:
    return {"Accept": "application/json", "User-Agent": USER_AGENT}


def base64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def generate_code_verifier() -> str:
    return base64url_encode(secrets.token_bytes(32))


def generate_code_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64url_encode(digest)


def generate_state() -> str:
    return secrets.token_hex(32)


def protected_resource_metadata_url(resource: str) -> str:
    """RFC 9728: /.well-known/oauth-protected-resource is inserted after the host."""
    parsed = urlparse(resource)
    path = parsed.path.rstrip("/")
    if not path:
        meta_path = "/.well-known/oauth-protected-resource"
    else:
        meta_path = "/.well-known/oauth-protected-resource" + path
    return f"{parsed.scheme}://{parsed.netloc}{meta_path}"


def discovery_candidates(resource: str) -> list:
    """The MCP resource is the configured URL. Do not substitute another path."""
    return [resource.rstrip("/")]


def authorization_server_metadata_url(issuer: str) -> str:
    parsed = urlparse(upgrade_lex_url(issuer if "://" in issuer else f"https://{issuer}"))
    path = parsed.path.rstrip("/")
    if path and path != "/":
        return f"{parsed.scheme}://{parsed.netloc}/.well-known/oauth-authorization-server{path}"
    return f"{parsed.scheme}://{parsed.netloc}/.well-known/oauth-authorization-server"


def parse_resource_metadata(www_authenticate: str) -> str:
    header = www_authenticate or ""
    marker = 'resource_metadata="'
    start = header.find(marker)
    if start < 0:
        return ""
    rest = header[start + len(marker) :]
    end = rest.find('"')
    if end < 0:
        return ""
    return rest[:end]


def assert_issuer(got: str, expected: str) -> None:
    if not expected or not same_lex_url(got, expected):
        raise LexAuthError("Authorization response iss does not match the Lexcentra issuer")


def authorization_code_form(
    code: str,
    redirect_uri: str,
    client_id: str,
    code_verifier: str,
    resource: str,
) -> Dict[str, str]:
    return {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "client_id": client_id,
        "code_verifier": code_verifier,
        "resource": resource,
    }


def refresh_form(refresh_token: str, client_id: str, resource: str) -> Dict[str, str]:
    return {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": client_id,
        "resource": resource,
    }


def revoke_form(refresh_token: str, client_id: str) -> Dict[str, str]:
    return {
        "token": refresh_token,
        "token_type_hint": "refresh_token",
        "client_id": client_id,
    }


def build_authorization_url(
    authorization_endpoint: str,
    client_id: str,
    redirect_uri: str,
    state: str,
    code_challenge: str,
    resource: str,
) -> str:
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": " ".join(SCOPES),
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "resource": resource,
    }
    return f"{authorization_endpoint}?{urlencode(params)}"


def _oauth_error(body: str) -> str:
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        parsed = parse_qs(body)
        values = parsed.get("error") or []
        return values[0] if values else ""
    if isinstance(payload, dict):
        return str(payload.get("error") or "")
    return ""


def _post_form(url: str, form: Dict[str, str]) -> httpx.Response:
    assert_lex_url(url, "token_endpoint")
    try:
        with httpx.Client(timeout=_timeout(), headers=_headers(), follow_redirects=False) as client:
            return client.post(url, data=form, headers={"Content-Type": "application/x-www-form-urlencoded", **_headers()})
    except Exception as exc:
        raise normalize_provider_error(exc) from exc


def _is_discovery_miss(exc: LexMcpError) -> bool:
    text = str(exc).lower()
    return exc.status_code == 404 or "not found" in text or "not an oauth" in text


def discover_oauth_metadata(resource_url: Optional[str] = None, force: bool = False) -> Dict[str, Any]:
    """401 discovery, then protected-resource metadata, then authorization-server metadata.

    Discovery uses the configured MCP URL, https://proxy.lexcentra.ai/extmcp/mcp.
    """
    global _METADATA_AT
    requested = (resource_url or mcp_url()).rstrip("/")
    assert_lex_url(requested, "mcp_resource")
    now = time.monotonic()
    with _METADATA_LOCK:
        cached = _METADATA_CACHE.get(requested)
        if cached and not force and (now - _METADATA_AT) < _METADATA_TTL:
            return dict(cached)
    last_error: Optional[Exception] = None
    for candidate in discovery_candidates(requested):
        try:
            metadata = _discover_one(candidate)
        except LexMcpError as exc:
            last_error = exc
            if _is_discovery_miss(exc):
                continue
            raise
        with _METADATA_LOCK:
            _METADATA_CACHE[requested] = dict(metadata)
            canonical = str(metadata.get("_resource") or requested)
            _METADATA_CACHE[canonical] = dict(metadata)
            _METADATA_AT = time.monotonic()
        return metadata
    if last_error is not None:
        raise last_error
    raise LexMcpError("OAuth discovery failed", error_code="OAUTH_DISCOVERY_FAILED", retryable=False)


def _discover_one(target: str) -> Dict[str, Any]:
    try:
        with httpx.Client(timeout=_timeout(), headers=_headers(), follow_redirects=False) as client:
            probe = client.post(
                target,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-11-25",
                        "capabilities": {},
                        "clientInfo": {"name": "datumbridge-lexgpt-mcp", "version": "1.0.0"},
                    },
                },
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream",
                    **_headers(),
                },
            )
            advertised = parse_resource_metadata(probe.headers.get("www-authenticate", ""))
            meta_url = upgrade_lex_url(advertised) if advertised else protected_resource_metadata_url(target)
            assert_lex_url(meta_url, "resource_metadata")
            protected_resp = client.get(meta_url)
            if not protected_resp.is_success:
                detail = protected_resp.text[:200]
                raise LexMcpError(
                    f"Failed to fetch protected resource metadata: {protected_resp.status_code} {detail}",
                    error_code="OAUTH_DISCOVERY_FAILED",
                    retryable=protected_resp.status_code >= 500,
                    status_code=protected_resp.status_code,
                )
            protected = protected_resp.json()
            if isinstance(protected, dict):
                detail = str(protected.get("detail") or "")
                lowered = detail.lower()
                if "not found" in lowered or "not an oauth" in lowered:
                    raise LexMcpError(
                        detail,
                        error_code="OAUTH_DISCOVERY_FAILED",
                        retryable=False,
                        status_code=protected_resp.status_code,
                    )
            resource = str(protected.get("resource") or "")
            if resource and not same_lex_url(resource, target):
                raise LexMcpError(
                    "Protected resource metadata does not match the MCP URL",
                    error_code="OAUTH_DISCOVERY_FAILED",
                    retryable=False,
                )
            auth_servers = protected.get("authorization_servers") or []
            if not isinstance(auth_servers, list) or not auth_servers:
                raise LexMcpError(
                    "No authorization servers in protected resource metadata",
                    error_code="OAUTH_DISCOVERY_FAILED",
                    retryable=False,
                )
            issuer = upgrade_lex_url(str(auth_servers[0])).rstrip("/")
            if resource:
                target = upgrade_lex_url(resource).rstrip("/")
            metadata_url = authorization_server_metadata_url(issuer)
            assert_lex_url(metadata_url, "authorization_server_metadata")
            metadata_resp = client.get(metadata_url)
            if not metadata_resp.is_success:
                raise LexMcpError(
                    f"Failed to fetch authorization server metadata: {metadata_resp.status_code}",
                    error_code="OAUTH_DISCOVERY_FAILED",
                    retryable=metadata_resp.status_code >= 500,
                    status_code=metadata_resp.status_code,
                )
            metadata = metadata_resp.json()
    except LexMcpError:
        raise
    except Exception as exc:
        raise normalize_provider_error(exc) from exc

    metadata["issuer"] = upgrade_lex_url(str(metadata.get("issuer") or "")).rstrip("/")
    if not same_lex_url(str(metadata.get("issuer") or ""), issuer):
        raise LexMcpError(
            "Authorization server issuer does not match protected resource metadata",
            error_code="OAUTH_DISCOVERY_FAILED",
            retryable=False,
        )
    for field in ("authorization_endpoint", "token_endpoint", "registration_endpoint", "revocation_endpoint"):
        if metadata.get(field):
            metadata[field] = upgrade_lex_url(str(metadata[field]))
    for field in ("authorization_endpoint", "token_endpoint"):
        if not metadata.get(field):
            raise LexMcpError(
                "Authorization server metadata missing required endpoints",
                error_code="OAUTH_DISCOVERY_FAILED",
                retryable=False,
            )
        assert_lex_url(metadata[field], field)
    if metadata.get("registration_endpoint"):
        assert_lex_url(metadata["registration_endpoint"], "registration_endpoint")
    if metadata.get("revocation_endpoint"):
        assert_lex_url(metadata["revocation_endpoint"], "revocation_endpoint")
    metadata["_issuer"] = issuer
    metadata["_resource"] = target
    return metadata


def register_client(metadata: Dict[str, Any], redirect_uri: str) -> str:
    pinned = oauth_client_id_override()
    if pinned:
        return pinned
    endpoint = metadata.get("registration_endpoint")
    if not endpoint:
        raise LexMcpError(
            "Lexcentra server does not support dynamic client registration",
            error_code="OAUTH_REGISTRATION_UNSUPPORTED",
            retryable=False,
        )
    body = {
        "client_name": oauth_client_name(),
        "redirect_uris": [redirect_uri],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
    }
    try:
        with httpx.Client(timeout=_timeout(), headers=_headers(), follow_redirects=False) as client:
            response = client.post(endpoint, json=body, headers={"Content-Type": "application/json", **_headers()})
    except Exception as exc:
        raise normalize_provider_error(exc) from exc
    if response.status_code == 429:
        raise LexMcpError(
            "Lexcentra client registration is rate limited",
            error_code="RATE_LIMITED",
            retryable=True,
            status_code=429,
        )
    if not response.is_success:
        detail = "redirect_uri is not allowlisted" if "invalid_redirect_uri" in response.text else response.status_code
        raise LexMcpError(
            f"Client registration failed: {detail}. Web callbacks must be sent to support@lexengine.vn before Connect works.",
            error_code="OAUTH_REGISTRATION_FAILED",
            retryable=response.status_code >= 500,
            status_code=response.status_code,
        )
    credentials = response.json()
    client_id = str(credentials.get("client_id") or "")
    if not client_id:
        raise LexMcpError(
            "Registration response missing client_id",
            error_code="OAUTH_REGISTRATION_FAILED",
            retryable=False,
        )
    return client_id


def exchange_code(
    token_endpoint: str,
    code: str,
    redirect_uri: str,
    client_id: str,
    code_verifier: str,
    resource: str,
) -> Dict[str, Any]:
    response = _post_form(
        token_endpoint,
        authorization_code_form(code, redirect_uri, client_id, code_verifier, resource),
    )
    return _parse_token_response(response, rotated=False)


def refresh_access_token(
    token_endpoint: str,
    refresh_token: str,
    client_id: str,
    resource: str,
) -> Dict[str, Any]:
    """Refresh under a lock keyed by the current refresh token. Caller must persist the new token immediately."""
    key = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
    with _REFRESH_LOCKS_GUARD:
        lock = _REFRESH_LOCKS.setdefault(key, threading.Lock())
    with lock:
        response = _post_form(token_endpoint, refresh_form(refresh_token, client_id, resource))
        parsed = _parse_token_response(response, rotated=True)
        parsed["grant_type"] = "refresh_token"
        return parsed


def revoke_refresh_token(revocation_endpoint: str, refresh_token: str, client_id: str) -> None:
    if not revocation_endpoint:
        return
    response = _post_form(revocation_endpoint, revoke_form(refresh_token, client_id))
    if response.status_code >= 300:
        raise LexMcpError(
            f"Token revocation failed: {response.status_code}",
            error_code="REVOKE_FAILED",
            retryable=response.status_code >= 500,
            status_code=response.status_code,
        )


def _parse_token_response(response: httpx.Response, rotated: bool) -> Dict[str, Any]:
    body = response.text[:500]
    if response.status_code == 429:
        raise LexMcpError("Lexcentra token endpoint is rate limited", error_code="RATE_LIMITED", retryable=True, status_code=429)
    if response.status_code == 503 or _oauth_error(body) == "temporarily_unavailable":
        raise LexMcpError(
            "Lexcentra cannot check the account right now",
            error_code="TEMPORARILY_UNAVAILABLE",
            retryable=True,
            status_code=response.status_code,
        )
    if response.status_code >= 300:
        code = _oauth_error(body)
        if code in {"invalid_grant", "invalid_client"}:
            raise LexReauthRequired("Lexcentra rejected the token. Connect again.")
        raise LexAuthError(
            f"Token request failed ({code or response.status_code})",
            status_code=response.status_code,
        )
    try:
        payload = response.json()
    except json.JSONDecodeError as exc:
        raise LexAuthError("Token endpoint did not return JSON") from exc
    if not payload.get("access_token"):
        raise LexAuthError("Token response missing access_token")
    if not payload.get("refresh_token"):
        raise LexAuthError("Token response missing refresh_token")
    _ = rotated
    scope = str(payload.get("scope") or "")
    if scope and "lex.search" not in scope.split():
        raise LexAuthError("Token is missing the lex.search scope")
    return payload
