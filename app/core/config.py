"""Environment configuration for the LexGPT MCP client."""

from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

CLIENT_NAME = "datumbridge-lexgpt-mcp"
CLIENT_VERSION = "1.0.0"
USER_AGENT = f"{CLIENT_NAME}/{CLIENT_VERSION}"

DEFAULT_MCP_URL = "https://proxy.lexcentra.ai/extmcp/mcp"
DEFAULT_PROTOCOL_VERSION = "2025-11-25"
DEFAULT_REDIRECT_URI = "http://127.0.0.1:8765/callback"
DEFAULT_OAUTH_HOST = "127.0.0.1"
DEFAULT_OAUTH_PORT = 8765
DEFAULT_TIMEOUT_SEC = 35
DEFAULT_REFRESH_SKEW_SEC = 300
SCOPES = ("lex.search", "offline_access")


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def mcp_url() -> str:
    return os.environ.get("LEXGPT_MCP_URL", DEFAULT_MCP_URL).rstrip("/")


def protocol_version() -> str:
    return os.environ.get("LEXGPT_MCP_PROTOCOL_VERSION", DEFAULT_PROTOCOL_VERSION)


def oauth_redirect_uri() -> str:
    return os.environ.get("OAUTH_REDIRECT_URI", DEFAULT_REDIRECT_URI)


def oauth_listen_host() -> str:
    return os.environ.get("OAUTH_LISTEN_HOST", DEFAULT_OAUTH_HOST)


def oauth_listen_port() -> int:
    raw = os.environ.get("OAUTH_LISTEN_PORT", str(DEFAULT_OAUTH_PORT))
    try:
        return max(1, int(raw))
    except ValueError:
        return DEFAULT_OAUTH_PORT


def oauth_client_name() -> str:
    return os.environ.get("LEXGPT_OAUTH_CLIENT_NAME", "DatumBridge LexGPT")


def oauth_client_id_override() -> str:
    return os.environ.get("LEXGPT_OAUTH_CLIENT_ID", "").strip()


def http_timeout_sec() -> int:
    raw = os.environ.get("LEXGPT_HTTP_TIMEOUT_SEC", str(DEFAULT_TIMEOUT_SEC))
    try:
        return max(30, int(raw))
    except ValueError:
        return DEFAULT_TIMEOUT_SEC


def token_refresh_skew_sec() -> int:
    raw = os.environ.get("LEXGPT_TOKEN_REFRESH_SKEW_SEC", str(DEFAULT_REFRESH_SKEW_SEC))
    try:
        return max(0, int(raw))
    except ValueError:
        return DEFAULT_REFRESH_SKEW_SEC


def credentials_dir() -> Path:
    raw = os.environ.get("LEXGPT_CREDENTIALS_DIR", "").strip()
    if raw:
        return Path(raw).resolve()
    return project_root()
