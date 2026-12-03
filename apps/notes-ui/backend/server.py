"""notes-ui backend: the notes API and the built frontend, standard library only."""

import json
import mimetypes
import os
import re
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from store import Store, StoreFull, validate_draft

MAX_REQUEST = 8192
NOTE_ID = re.compile(r"^/api/notes/([0-9a-f]{32})$")


class ConfigError(Exception):
    pass


def load_config(env):
    raw_port = env.get("PORT", "8080")
    try:
        port = int(raw_port)
    except ValueError:
        raise ConfigError(f"PORT must be an integer, got {raw_port!r}") from None
    if not 1 <= port <= 65535:
        raise ConfigError(f"PORT must be between 1 and 65535, got {port}")
    return {
        "host": env.get("HOST", ""),
        "port": port,
        "static_dir": env.get("STATIC_DIR", "/app/frontend"),
        "notes_dir": env.get("NOTES_DIR", "/data"),
    }


def clean_path(raw):
    """Return the decoded request path, or None when it must be refused."""
    path = unquote(urlsplit(raw).path)
    if "\x00" in path or "\\" in path:
        return None
    if any(segment in (".", "..") for segment in path.split("/")):
        return None
    return path


def find_static(root, path):
    """Map a clean URL path to a file under root, or None."""
    target = (root / path.lstrip("/")) if path != "/" else root / "index.html"
    try:
        target = target.resolve()
    except OSError:
        return None
    if target.is_relative_to(root) and target.is_file():
        return target
    return None


def make_handler(store, static_dir):
    root = Path(static_dir).resolve()

    class Handler(BaseHTTPRequestHandler):
        server_version = "notes-ui"
        sys_version = ""

        def do_GET(self):
            path = clean_path(self.path)
            if path is None:
                self.send_json(400, {"error": "bad path"})
            elif path == "/api/healthz":
                self.send_json(200, {"status": "ok"})
            elif path == "/api/notes":
                self.send_json(200, store.list())
            elif path.startswith("/api/"):
                self.send_json(404, {"error": "not found"})
            else:
                self.serve_static(path)

        def do_POST(self):
            if clean_path(self.path) != "/api/notes":
                return self.send_json(404, {"error": "not found"})
            payload = self.read_json()
            if payload is None:
                return
            try:
                note = store.add(*validate_draft(payload))
            except ValueError as err:
                return self.send_json(400, {"error": str(err)})
            except StoreFull as err:
                return self.send_json(409, {"error": str(err)})
            self.send_json(201, note)

        def do_DELETE(self):
            match = NOTE_ID.match(clean_path(self.path) or "")
            if match and store.delete(match.group(1)):
                self.send_response(204)
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
            else:
                self.send_json(404, {"error": "not found"})

        def read_json(self):
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                self.send_json(411, {"error": "Content-Length is required"})
                return None
            if not 0 <= length <= MAX_REQUEST:
                self.send_json(413, {"error": f"request is limited to {MAX_REQUEST} bytes"})
                self.close_connection = True
                return None
            try:
                return json.loads(self.rfile.read(length))
            except ValueError:
                self.send_json(400, {"error": "body is not valid JSON"})
                return None

        def serve_static(self, path):
            target = find_static(root, path)
            if target is None:
                return self.send_json(404, {"error": "not found"})
            content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if content_type.startswith("text/") or content_type.endswith(("javascript", "json")):
                content_type += "; charset=utf-8"
            self.send_body(200, content_type, target.read_bytes())

        def send_json(self, status, payload):
            self.send_body(status, "application/json", json.dumps(payload).encode())

        def send_body(self, status, content_type, body):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            sys.stderr.write(f"{self.address_string()} {fmt % args}\n")

    return Handler


def main():
    try:
        config = load_config(os.environ)
    except ConfigError as err:
        print(f"notes-ui: {err}", file=sys.stderr)
        return 2
    store = Store(config["notes_dir"])
    server = ThreadingHTTPServer((config["host"], config["port"]), make_handler(store, config["static_dir"]))
    # PID 1 ignores SIGTERM unless it installs a handler.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    print(f"notes-ui: listening on {config['host'] or '*'}:{config['port']}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
