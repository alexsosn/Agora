"""One local, short-lived confirmation page. No key ever enters an MCP request."""

import hmac
import os
import secrets
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

PROVIDERS = {"sefaria": "SEFARIA_API_KEY"}
_lock = threading.Lock()
_active = None


def backend():
    # Instantiate only OS-backed stores. Never accept a plaintext fallback.
    if sys.platform == "darwin":
        from keyring.backends.macOS import Keyring
    elif sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring as Keyring
    elif sys.platform.startswith("linux"):
        from keyring.backends.SecretService import Keyring
    else:
        raise RuntimeError("No supported credential store")
    return Keyring()


def credential(provider):
    if provider not in PROVIDERS:
        raise ValueError("Unsupported provider")
    override = os.getenv(PROVIDERS[provider])
    if override:
        return "environment", override
    try:
        value = backend().get_password("Agora", provider)
        return ("stored" if value else "missing"), value
    except Exception:
        return "unavailable", None


def status(provider):
    state, _ = credential(provider)
    return {"provider": provider, "status": state}


def snapshot(salt, value):
    """Compare the store at confirmation time without retaining the key."""
    return hmac.digest(salt, (value or "").encode(), "sha256")


class Page(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def reply(self, code, body):
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'; style-src 'unsafe-inline'",
        )
        self.send_header("Referrer-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(
            (
                "<!doctype html><meta charset=utf-8><title>Agora | Sefaria</title>"
                "<style>body{max-width:32rem;margin:10vh auto;font:18px/1.6 system-ui;padding:1rem}input,button{padding:.8rem;margin:.5rem 0;font:inherit}input{width:90%}button{cursor:pointer}</style>"
                "<h1>Agora · Sefaria</h1>" + body
            ).encode()
        )

    def valid(self):
        return (
            self.headers.get_all("Host") == [self.server.host]
            and self.path == self.server.path
            and time.monotonic() < self.server.deadline
            and not self.server.done
        )

    def do_GET(self):
        if not self.valid():
            return self.reply(403, "Invalid session")
        action = self.server.action
        body = "<p>Remove your Sefaria key from this computer?</p>"
        if action != "remove":
            body = (
                '<p><a target="_blank" rel="noopener noreferrer" href="https://www.sefaria.org/settings/developer">Open Developer Settings</a>. Create a project and a key with website restrictions off for local AI tools.</p>'
                '<label>Personal API key<input name="key" type="password" maxlength="512" autocomplete="off"></label>'
                "<p>Save to the operating system credential store. The assistant receives only your connection status. Saving does not verify the key.</p>"
            )
        self.reply(
            200,
            f'<form method="post"><input type="hidden" name="csrf" value="{self.server.csrf}">{body}<button name="action" value="{action}">{action.title()} key</button> <button name="action" value="cancel">Cancel</button></form>',
        )

    def do_POST(self):
        if (
            self.headers.get_content_type() != "application/x-www-form-urlencoded"
            or self.headers.get("Transfer-Encoding")
            or len(self.headers.get_all("Content-Length", [])) != 1
        ):
            return self.reply(403, "Invalid session")
        try:
            n = int(self.headers["Content-Length"])
            if not 0 < n <= 4096:
                raise ValueError
            # Drain the bounded body before refusing an origin so TCP close
            # cannot reset the response while the browser is still sending.
            body = self.rfile.read(n)
            if (
                len(body) != n
                or not self.valid()
                or self.headers.get_all("Origin") != ["http://" + self.server.host]
            ):
                return self.reply(403, "Invalid session")
            fields = parse_qs(body.decode(), max_num_fields=3, keep_blank_values=True)
        except ValueError:
            return self.reply(400, "Invalid form")
        if not self.valid() or fields.get("csrf") != [self.server.csrf]:
            return self.reply(403, "Invalid session")
        if fields.get("action") == ["cancel"]:
            self.server.done = True
            return self.reply(200, "Cancelled. Close this tab.")
        if fields.get("action") != [self.server.action]:
            return self.reply(400, "Invalid action")
        value = fields.get("key", [""])[0]
        if self.server.action != "remove" and not (
            8 <= len(value) <= 512
            and value.isascii()
            and value.isprintable()
            and " " not in value
        ):
            return self.reply(400, "Invalid key format. Go back to try again.")
        self.server.done = True
        try:
            store = backend()
            current = store.get_password("Agora", self.server.provider)
            if not hmac.compare_digest(
                self.server.initial, snapshot(self.server.salt, current)
            ):
                return self.reply(
                    409, "The stored key changed. Close this tab and start again."
                )
            if self.server.action == "remove":
                store.delete_password("Agora", self.server.provider)
            else:
                store.set_password("Agora", self.server.provider, value)
        except Exception:
            return self.reply(
                503, "Credential store unavailable. Check your system settings."
            )
        self.reply(200, "Done. Close this tab and check your connection status.")


def start(provider, remove=False, *, ttl=300, launch=True):
    global _active
    source, initial = credential(provider)
    state = {"provider": provider, "status": source}
    if state["status"] in ("environment", "unavailable") or (
        remove and state["status"] == "missing"
    ):
        return state
    with _lock:
        if _active and not _active.done and time.monotonic() < _active.deadline:
            if _active.provider != provider or (_active.action == "remove") != remove:
                return {"status": "another action pending"}
            return {"status": "pending", "url": _active.link}
        srv = HTTPServer(("127.0.0.1", 0), Page)
        srv.host = "127.0.0.1:" + str(srv.server_port)
        srv.path = "/" + secrets.token_urlsafe(32)
        srv.link = "http://" + srv.host + srv.path
        srv.provider = provider
        srv.salt = secrets.token_bytes(32)
        srv.initial = snapshot(srv.salt, initial)
        srv.action = (
            "remove" if remove else "replace" if state["status"] == "stored" else "save"
        )
        srv.csrf = secrets.token_urlsafe(32)
        srv.deadline = time.monotonic() + ttl
        srv.done = False
        srv.timeout = 0.25
        _active = srv

    def serve():
        with srv:
            while not srv.done and time.monotonic() < srv.deadline:
                srv.handle_request()

    threading.Thread(target=serve, daemon=True).start()
    if launch:
        threading.Thread(target=webbrowser.open, args=(srv.link,), daemon=True).start()
    return {"status": "pending", "url": srv.link}
