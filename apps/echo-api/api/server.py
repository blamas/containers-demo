"""echo-api: a small HTTP service that answers with what it was sent."""

import base64
import hmac
import json
import os
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

INDEX = Path(__file__).with_name("index.html")
MAX_MESSAGE = 280


class ConfigError(Exception):
    pass


def load_config(env):
    user = env.get("ECHO_USERNAME", "")
    password = env.get("ECHO_PASSWORD", "")
    if not user or not password:
        raise ConfigError("ECHO_USERNAME and ECHO_PASSWORD are required")
    raw_port = env.get("PORT", "8080")
    try:
        port = int(raw_port)
    except ValueError:
        raise ConfigError(f"PORT must be an integer, got {raw_port!r}") from None
    if not 1 <= port <= 65535:
        raise ConfigError(f"PORT must be between 1 and 65535, got {port}")
    return {"host": env.get("HOST", ""), "port": port, "user": user, "password": password}


def clean_path(raw):
    """Return the decoded request path, or None when it must be refused."""
    path = unquote(urlsplit(raw).path)
    if "\x00" in path or "\\" in path:
        return None
    if any(segment in (".", "..") for segment in path.split("/")):
        return None
    return path


def authorized(header, user, password):
    if not header or not header.startswith("Basic "):
        return False
    try:
        given = base64.b64decode(header[len("Basic ") :], validate=True).decode()
    except (ValueError, UnicodeDecodeError):
        return False
    name, sep, secret = given.partition(":")
    # Both comparisons always run, so the time taken does not reveal which part was wrong.
    name_ok = hmac.compare_digest(name.encode(), user.encode())
    secret_ok = hmac.compare_digest(secret.encode(), password.encode())
    return bool(sep) and name_ok and secret_ok


def echo(query):
    message = query.get("msg", [""])[0]
    if len(message) > MAX_MESSAGE:
        return 400, {"error": f"msg is limited to {MAX_MESSAGE} characters"}
    return 200, {"echo": message, "length": len(message), "upper": message.upper()}


def make_handler(config):
    class Handler(BaseHTTPRequestHandler):
        server_version = "echo-api"
        sys_version = ""

        def do_GET(self):
            path = clean_path(self.path)
            if path is None:
                self.send_json(400, {"error": "bad path"})
            elif path == "/":
                self.send_body(200, "text/html; charset=utf-8", INDEX.read_bytes())
            elif path == "/api/healthz":
                self.send_json(200, {"status": "ok"})
            elif path == "/api/echo":
                self.send_json(*echo(parse_qs(urlsplit(self.path).query)))
            elif path == "/api/admin":
                if authorized(self.headers.get("Authorization"), config["user"], config["password"]):
                    self.send_json(200, {"admin": True, "user": config["user"]})
                else:
                    self.send_json(401, {"error": "unauthorized"}, [("WWW-Authenticate", 'Basic realm="echo-api"')])
            else:
                self.send_json(404, {"error": "not found"})

        def send_json(self, status, payload, headers=()):
            self.send_body(status, "application/json", json.dumps(payload).encode(), headers)

        def send_body(self, status, content_type, body, headers=()):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            for name, value in headers:
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            sys.stderr.write(f"{self.address_string()} {fmt % args}\n")

    return Handler


def main():
    try:
        config = load_config(os.environ)
    except ConfigError as err:
        print(f"echo-api: {err}", file=sys.stderr)
        return 2
    server = ThreadingHTTPServer((config["host"], config["port"]), make_handler(config))
    # PID 1 ignores SIGTERM unless it installs a handler.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    print(f"echo-api: listening on {config['host'] or '*'}:{config['port']}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
