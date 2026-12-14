"""Local loopback OAuth for Lexcentra. Web Connect lives in Integrations."""

from __future__ import annotations

import json
import logging
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from app.core.config import oauth_listen_host, oauth_listen_port, oauth_redirect_uri, project_root
from app.services import oauth
from app.services.token_store import apply_token_response, save_credentials

logger = logging.getLogger(__name__)


def _loopback_redirect() -> str:
    host = oauth_listen_host()
    if host not in {"127.0.0.1", "localhost"}:
        raise SystemExit("OAUTH_LISTEN_HOST must be 127.0.0.1 or localhost")
    port = oauth_listen_port()
    return f"http://{host}:{port}/callback"


def auth() -> None:
    """Register a public client, open the system browser, and write token.json."""
    redirect = oauth_redirect_uri() or _loopback_redirect()
    parsed = urlparse(redirect)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"} or parsed.path != "/callback":
        raise SystemExit("CLI redirect must be http://127.0.0.1:<port>/callback or http://localhost:<port>/callback")
    if parsed.query or parsed.fragment:
        raise SystemExit("redirect_uri must not include a query or fragment")

    metadata = oauth.discover_oauth_metadata()
    client_id = oauth.register_client(metadata, redirect)
    verifier = oauth.generate_code_verifier()
    state = oauth.generate_state()
    challenge = oauth.generate_code_challenge(verifier)
    auth_url = oauth.build_authorization_url(
        metadata["authorization_endpoint"],
        client_id,
        redirect,
        state,
        challenge,
        metadata["_resource"],
    )
    box: dict = {}
    done = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            query = parse_qs(urlparse(self.path).query)
            if urlparse(self.path).path != "/callback":
                self.send_response(404)
                self.end_headers()
                return
            box["query"] = {key: values[0] for key, values in query.items() if values}
            body = b"Lexcentra authorization received. You can close this tab."
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            done.set()

        def log_message(self, fmt, *args):
            return

    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or oauth_listen_port()
    server = HTTPServer((host, port), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(auth_url)
    webbrowser.open(auth_url)
    if not done.wait(timeout=600):
        server.shutdown()
        raise SystemExit("Timed out waiting for Lexcentra consent")
    server.shutdown()
    query = box.get("query") or {}
    if query.get("error"):
        raise SystemExit(f"Lexcentra authorization failed: {query.get('error')}")
    if query.get("state") != state:
        raise SystemExit("state mismatch")
    try:
        oauth.assert_issuer(query.get("iss", ""), metadata["_issuer"])
    except Exception as exc:
        raise SystemExit(str(exc)) from exc
    code = query.get("code") or ""
    if not code:
        raise SystemExit("callback missing code")
    tokens = oauth.exchange_code(
        metadata["token_endpoint"],
        code,
        redirect,
        client_id,
        verifier,
        metadata["_resource"],
    )
    creds = apply_token_response(
        {
            "client_id": client_id,
            "token_uri": metadata["token_endpoint"],
            "revocation_uri": metadata.get("revocation_endpoint") or "",
            "resource": metadata["_resource"],
        },
        tokens,
    )
    path = project_root() / "token.json"
    save_credentials(path, creds)
    print(f"Wrote {path} (mode 0600). Pass it as credentials_path. Do not commit it.")


def catalog() -> None:
    from app.schemas.catalog import catalog_as_dicts

    print(json.dumps(catalog_as_dicts(), ensure_ascii=False, indent=2))


def main() -> None:
    import argparse

    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="LexGPT MCP client")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("auth", help="Browser OAuth on 127.0.0.1 and write token.json")
    sub.add_parser("catalog", help="Print the local tool catalog")
    args = parser.parse_args()
    if args.cmd == "auth":
        auth()
    elif args.cmd == "catalog":
        catalog()


if __name__ == "__main__":
    main()
