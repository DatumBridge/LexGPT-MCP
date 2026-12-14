"""Unit tests for LexGPT argument checks, OAuth helpers, and token rotation."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from app.services.arguments import build_fetch_arguments, build_search_arguments
from app.services.lex_mcp_client import mcp_headers
from app.services.oauth import (
    assert_issuer,
    authorization_code_form,
    authorization_server_metadata_url,
    build_authorization_url,
    generate_code_challenge,
    generate_code_verifier,
    parse_resource_metadata,
    protected_resource_metadata_url,
    refresh_form,
)
from app.services.safety import assert_lex_url, wrap_untrusted
from app.services.token_store import apply_token_response, save_credentials
from app.core.exceptions import LexAuthError, LexValidationError


class MetadataTests(unittest.TestCase):
    def test_protected_resource_url_matches_live_gateway(self):
        got = protected_resource_metadata_url("https://proxy.lexcentra.ai/extmcp/mcp")
        self.assertEqual(
            got,
            "https://proxy.lexcentra.ai/.well-known/oauth-protected-resource/extmcp/mcp",
        )

    def test_authorization_server_url_keeps_issuer_path(self):
        got = authorization_server_metadata_url("https://proxy.lexcentra.ai/auth")
        self.assertEqual(
            got,
            "https://proxy.lexcentra.ai/.well-known/oauth-authorization-server/auth",
        )

    def test_www_authenticate_resource_metadata(self):
        header = (
            'Bearer resource_metadata="https://proxy.lexcentra.ai/extmcp/.well-known/'
            'oauth-protected-resource/mcp", scope="lex.search"'
        )
        self.assertTrue(parse_resource_metadata(header).endswith("/oauth-protected-resource/mcp"))

    def test_reject_non_lex_host(self):
        with self.assertRaises(LexValidationError):
            assert_lex_url("https://evil.example/mcp", "mcp_resource")


class OAuthFormTests(unittest.TestCase):
    def test_pkce_s256_has_no_padding(self):
        verifier = generate_code_verifier()
        challenge = generate_code_challenge(verifier)
        self.assertNotIn("=", challenge)
        digest = hashlib.sha256(verifier.encode("ascii")).digest()
        import base64

        self.assertEqual(base64.urlsafe_b64encode(digest).rstrip(b"=").decode(), challenge)

    def test_authorize_url_has_resource_scope_and_s256(self):
        url = build_authorization_url(
            "https://proxy.lexcentra.ai/auth/oauth2/authorize",
            "client",
            "https://studio.example/callback",
            "state",
            "challenge",
            "https://proxy.lexcentra.ai/extmcp/mcp",
        )
        query = parse_qs(urlparse(url).query)
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertEqual(query["scope"], ["lex.search offline_access"])
        self.assertEqual(query["resource"], ["https://proxy.lexcentra.ai/extmcp/mcp"])
        self.assertNotIn("prompt", query)

    def test_token_form_is_public_client_fields(self):
        form = authorization_code_form("code", "https://cb", "cid", "ver", "https://proxy.lexcentra.ai/extmcp/mcp")
        self.assertEqual(form["grant_type"], "authorization_code")
        self.assertNotIn("client_secret", form)
        refreshed = refresh_form("rt", "cid", "https://proxy.lexcentra.ai/extmcp/mcp")
        self.assertEqual(refreshed["grant_type"], "refresh_token")
        self.assertNotIn("client_secret", refreshed)

    def test_issuer_mismatch(self):
        with self.assertRaises(LexAuthError):
            assert_issuer("https://evil.example", "https://proxy.lexcentra.ai/auth")
        assert_issuer("https://proxy.lexcentra.ai/auth", "https://proxy.lexcentra.ai/auth")


class ArgumentTests(unittest.TestCase):
    def test_single_query(self):
        args = build_search_arguments(query="Thời hạn báo trước khi đơn phương chấm dứt hợp đồng lao động")
        self.assertEqual(len(args["issues"]), 1)
        self.assertNotIn("include_expired", args)

    def test_rejects_short_query_and_too_many_issues(self):
        with self.assertRaises(LexValidationError):
            build_search_arguments(query="ngắn")
        payload = json.dumps(
            [{"query": "Thời hạn báo trước khi đơn phương chấm dứt hợp đồng lao động"} for _ in range(6)]
        )
        with self.assertRaises(LexValidationError):
            build_search_arguments(issues_json=payload)

    def test_fetch_article_shape(self):
        args = build_fetch_arguments("art:123", "2026-11-01", 2)
        self.assertEqual(args["article"], "art:123")
        self.assertEqual(args["page"], 2)
        with self.assertRaises(LexValidationError):
            build_fetch_arguments("36", None, 1)
        with self.assertRaises(LexValidationError):
            build_fetch_arguments("art:1", "01-11-2026", 1)


class TokenAndHeaderTests(unittest.TestCase):
    def test_refresh_replaces_refresh_token(self):
        updated = apply_token_response(
            {"refresh_token": "old", "access_token": "a"},
            {"access_token": "new", "refresh_token": "rotated", "expires_in": 900, "grant_type": "refresh_token"},
            now=1_000,
        )
        self.assertEqual(updated["refresh_token"], "rotated")
        self.assertEqual(updated["expires_at"], 1_900)

    def test_headers_have_bearer_and_no_origin(self):
        headers = mcp_headers("token-value", "2025-11-25")
        self.assertEqual(headers["Authorization"], "Bearer token-value")
        self.assertNotIn("Origin", headers)
        self.assertEqual(headers["MCP-Protocol-Version"], "2025-11-25")

    def test_wrap_marks_legal_text(self):
        wrapped = wrap_untrusted({"title": "Bộ luật Lao động"})
        self.assertIn("UNTRUSTED_LEGAL_TEXT", wrapped["title"])
        self.assertIn("not legal advice", wrapped["_datumbridge_notice"])

    def test_save_credentials_mode_0600(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "token.json"
            save_credentials(path, {"access_token": "secret"})
            self.assertEqual(oct(os.stat(path).st_mode & 0o777), "0o600")


if __name__ == "__main__":
    unittest.main()
