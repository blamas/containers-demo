import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import exporter
from prometheus_client import CollectorRegistry

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# dummy value: nothing here is a real credential
TOKEN = "dummy-token-for-tests"


class FakeDice:
    def __init__(self, status=200, body=b'{"dice": [3, 5, 1]}', headers=None, delay=0.0):
        self.status, self.body, self.headers, self.delay = status, body, headers or {}, delay
        self.auth = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                outer.auth.append(self.headers.get("Authorization"))
                time.sleep(outer.delay)
                self.send_response(outer.status)
                for k, v in outer.headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(outer.body)))
                self.end_headers()
                self.wfile.write(outer.body)

            def log_message(self, *args):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.handle_error = lambda *args: None
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ConfigTest(unittest.TestCase):
    base = {"DICE_URL": "https://dice.example.invalid/roll", "DICE_TOKEN": TOKEN}

    def load(self, **extra):
        return exporter.load_config({**self.base, **extra})

    def fails(self, message, env):
        with self.assertRaises(exporter.ConfigError) as ctx:
            exporter.load_config(env)
        self.assertEqual(str(ctx.exception), message)

    def test_defaults(self):
        cfg = self.load()
        self.assertEqual((cfg.scrape_interval, cfg.request_timeout, cfg.listen_port), (30, 10, 9108))

    def test_overrides(self):
        cfg = self.load(SCRAPE_INTERVAL="5", REQUEST_TIMEOUT="2", LISTEN_PORT="9200")
        self.assertEqual((cfg.scrape_interval, cfg.request_timeout, cfg.listen_port), (5, 2, 9200))

    def test_empty_value_uses_default(self):
        self.assertEqual(self.load(SCRAPE_INTERVAL="").scrape_interval, 30)

    def test_missing_url(self):
        self.fails("Missing required env var: DICE_URL", {"DICE_TOKEN": TOKEN})

    def test_missing_token(self):
        self.fails("Missing required env var: DICE_TOKEN", {"DICE_URL": self.base["DICE_URL"]})

    def test_blank_token(self):
        self.fails("Missing required env var: DICE_TOKEN", {**self.base, "DICE_TOKEN": "  "})

    def test_url_scheme_must_be_http(self):
        for url in ("ftp://dice.example.invalid/", "ws://dice.example.invalid/", "dice.example.invalid", "http://"):
            with self.subTest(url=url):
                self.fails("DICE_URL must be a valid http or https URL", {**self.base, "DICE_URL": url})

    def test_url_bad_port(self):
        self.fails("DICE_URL must be a valid http or https URL", {**self.base, "DICE_URL": "http://dice.example.invalid:x/"})

    def test_url_credentials_refused_without_echo(self):
        with self.assertRaises(exporter.ConfigError) as ctx:
            exporter.load_config({**self.base, "DICE_URL": "https://user:hunter2@dice.example.invalid/"})
        self.assertNotIn("hunter2", str(ctx.exception))

    def test_token_with_control_characters_refused_without_echo(self):
        for token in ("bad\ntoken-value", "bad token", "bad\x00token"):
            with self.subTest(token=token):
                with self.assertRaises(exporter.ConfigError) as ctx:
                    exporter.load_config({**self.base, "DICE_TOKEN": token})
                self.assertEqual(str(ctx.exception), "DICE_TOKEN must not contain whitespace or control characters")

    def test_numbers_must_be_at_least_one(self):
        for key in ("SCRAPE_INTERVAL", "REQUEST_TIMEOUT", "LISTEN_PORT"):
            with self.subTest(key=key):
                self.fails(f"{key} must be >= 1", {**self.base, key: "0"})

    def test_numbers_must_be_integers(self):
        self.fails("SCRAPE_INTERVAL must be an integer", {**self.base, "SCRAPE_INTERVAL": "soon"})

    def test_port_upper_bound(self):
        self.fails("LISTEN_PORT must be <= 65535", {**self.base, "LISTEN_PORT": "70000"})


class ParseDiceTest(unittest.TestCase):
    def rejects(self, body):
        with self.assertRaises(exporter.PayloadError):
            exporter.parse_dice(body)

    def test_valid(self):
        self.assertEqual(exporter.parse_dice(b'{"dice": [1, 6, 4]}'), [1, 6, 4])

    def test_not_json(self):
        self.rejects(b"<html>")

    def test_not_an_object(self):
        self.rejects(b"[1, 2]")

    def test_missing_key(self):
        self.rejects(b'{"roll": [1]}')

    def test_not_a_list(self):
        self.rejects(b'{"dice": 3}')

    def test_empty_list(self):
        self.rejects(b'{"dice": []}')

    def test_too_many(self):
        self.rejects(json.dumps({"dice": [1] * (exporter.MAX_DICE + 1)}).encode())

    def test_out_of_range(self):
        for value in (0, 7, -1):
            with self.subTest(value=value):
                self.rejects(json.dumps({"dice": [3, value]}).encode())

    def test_wrong_types(self):
        for value in ("3", 3.0, True, None):
            with self.subTest(value=value):
                self.rejects(json.dumps({"dice": [value]}).encode())


class CollectTest(unittest.TestCase):
    def setUp(self):
        self.registry = CollectorRegistry()
        self.metrics = exporter.Metrics(self.registry)

    def serve(self, **kwargs):
        server = FakeDice(**kwargs)
        self.addCleanup(server.close)
        return server

    def cfg(self, url, **kwargs):
        env = {"DICE_URL": url, "DICE_TOKEN": TOKEN, "REQUEST_TIMEOUT": "2", **kwargs}
        return exporter.load_config(env)

    def sample(self, name, **labels):
        return self.registry.get_sample_value(name, labels)

    def collect(self, cfg):
        with self.assertLogs("dice-exporter", level="INFO") as logs:
            exporter.collect(cfg, self.metrics)
        return "\n".join(logs.output)

    def assert_failed(self, output):
        self.assertIn("Collection failed", output)
        self.assertEqual(self.sample("dice_collect_errors"), 1.0)
        self.assertEqual(self.sample("dice_up"), 0.0)
        self.assertNotIn(TOKEN, output)

    def test_initial_state(self):
        self.assertEqual((self.sample("dice_up"), self.sample("dice_collect_errors")), (0.0, 0.0))

    def test_success_sets_metrics(self):
        server = self.serve()
        self.collect(self.cfg(server.url))
        self.assertEqual([self.sample("dice_last_roll", die=str(i)) for i in range(3)], [3.0, 5.0, 1.0])
        self.assertEqual(self.sample("dice_sum"), 9.0)
        self.assertEqual(self.sample("dice_rolls_total"), 3.0)
        self.assertEqual((self.sample("dice_up"), self.sample("dice_collect_errors")), (1.0, 0.0))
        self.assertAlmostEqual(self.sample("dice_last_success_timestamp_seconds"), time.time(), delta=30)

    def test_sends_bearer_token(self):
        server = self.serve()
        self.collect(self.cfg(server.url))
        self.assertEqual(server.auth, [f"Bearer {TOKEN}"])

    def test_counter_accumulates(self):
        server = self.serve()
        cfg = self.cfg(server.url)
        self.collect(cfg)
        self.collect(cfg)
        self.assertEqual(self.sample("dice_rolls_total"), 6.0)

    def test_http_error_fails(self):
        server = self.serve(status=500)
        self.assert_failed(self.collect(self.cfg(server.url)))

    def test_unauthorized_fails(self):
        server = self.serve(status=401)
        self.assertIn("401", self.collect(self.cfg(server.url)))
        self.assertEqual(self.sample("dice_collect_errors"), 1.0)

    def test_invalid_payload_fails(self):
        server = self.serve(body=b'{"dice": [9]}')
        self.assert_failed(self.collect(self.cfg(server.url)))

    def test_oversized_response_fails(self):
        server = self.serve(body=b" " * (exporter.MAX_BODY + 1))
        self.assertIn("response too large", self.collect(self.cfg(server.url)))

    def test_unreachable_fails(self):
        self.assert_failed(self.collect(self.cfg(f"http://127.0.0.1:{free_port()}/")))

    def test_timeout_fails(self):
        server = self.serve(delay=3)
        self.assert_failed(self.collect(self.cfg(server.url, REQUEST_TIMEOUT="1")))

    def test_recovers_after_failure(self):
        server = self.serve(status=500)
        cfg = self.cfg(server.url)
        self.collect(cfg)
        server.status = 200
        self.collect(cfg)
        self.assertEqual((self.sample("dice_up"), self.sample("dice_collect_errors")), (1.0, 0.0))

    def test_failure_keeps_last_roll(self):
        server = self.serve()
        cfg = self.cfg(server.url)
        self.collect(cfg)
        server.status = 500
        self.collect(cfg)
        self.assertEqual(self.sample("dice_sum"), 9.0)

    def test_fewer_dice_drops_stale_labels(self):
        server = self.serve()
        cfg = self.cfg(server.url)
        self.collect(cfg)
        server.body = b'{"dice": [2]}'
        self.collect(cfg)
        self.assertEqual(self.sample("dice_last_roll", die="0"), 2.0)
        self.assertIsNone(self.sample("dice_last_roll", die="1"))
        self.assertIsNone(self.sample("dice_last_roll", die="2"))

    def test_redirect_is_not_followed(self):
        target = self.serve()
        server = self.serve(status=302, headers={"Location": target.url})
        self.assert_failed(self.collect(self.cfg(server.url)))
        self.assertEqual(target.auth, [])

    def test_token_never_logged_on_http_error(self):
        server = self.serve(status=500, body=TOKEN.encode())
        self.assertNotIn(TOKEN, self.collect(self.cfg(server.url)))


class ProcessTest(unittest.TestCase):
    def env(self, **extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("DICE_", "SCRAPE_", "REQUEST_", "LISTEN_"))}
        env.update(extra)
        return env

    def run_exporter(self, **env):
        return subprocess.run(
            [sys.executable, os.path.join(APP_DIR, "exporter.py")],
            env=self.env(**env), capture_output=True, text=True, timeout=60,
        )

    def test_missing_url_exits_non_zero(self):
        result = self.run_exporter(DICE_TOKEN=TOKEN)
        self.assertEqual(result.returncode, 2)
        self.assertIn("Missing required env var: DICE_URL", result.stderr)

    def test_bad_interval_exits_non_zero(self):
        result = self.run_exporter(DICE_URL="http://dice.example.invalid/", SCRAPE_INTERVAL="0", DICE_TOKEN=TOKEN)
        self.assertEqual(result.returncode, 2)
        self.assertIn("SCRAPE_INTERVAL must be >= 1", result.stderr)

    def test_serves_metrics_and_exits_zero_on_sigterm(self):
        server = FakeDice()
        self.addCleanup(server.close)
        port = free_port()
        proc = subprocess.Popen(
            [sys.executable, os.path.join(APP_DIR, "exporter.py")],
            env=self.env(DICE_URL=server.url, DICE_TOKEN=TOKEN, LISTEN_PORT=str(port)),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        self.addCleanup(proc.stdout.close)
        self.addCleanup(proc.kill)
        body = ""
        for _ in range(100):
            try:
                body = urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics", timeout=2).read().decode()
            except OSError:
                body = ""
            if "dice_up 1.0" in body:
                break
            time.sleep(0.1)
        self.assertIn("dice_up 1.0", body)
        self.assertIn("dice_sum 9.0", body)
        proc.send_signal(signal.SIGTERM)
        self.assertEqual(proc.wait(timeout=5), 0)
        self.assertNotIn(TOKEN, proc.stdout.read())


if __name__ == "__main__":
    unittest.main()
