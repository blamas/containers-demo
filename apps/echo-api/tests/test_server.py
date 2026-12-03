import base64
import http.client
import json
import os
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))

import server
from server import ConfigError, authorized, clean_path, echo, load_config, make_handler

USER, PASS = "demo-user", "demo-password"


def basic(user, password):
    return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()


class LoadConfigTest(unittest.TestCase):
    def test_defaults(self):
        config = load_config({"ECHO_USERNAME": USER, "ECHO_PASSWORD": PASS})
        self.assertEqual(config, {"host": "", "port": 8080, "user": USER, "password": PASS})

    def test_credentials_required(self):
        for env in ({}, {"ECHO_USERNAME": USER}, {"ECHO_PASSWORD": PASS}, {"ECHO_USERNAME": "", "ECHO_PASSWORD": PASS}):
            with self.subTest(env=env), self.assertRaises(ConfigError):
                load_config(env)

    def test_bad_port(self):
        for port in ("http", "0", "65536", "-1"):
            with self.subTest(port=port), self.assertRaises(ConfigError):
                load_config({"ECHO_USERNAME": USER, "ECHO_PASSWORD": PASS, "PORT": port})


class CleanPathTest(unittest.TestCase):
    def test_plain_paths(self):
        self.assertEqual(clean_path("/api/echo?msg=a"), "/api/echo")
        self.assertEqual(clean_path("/"), "/")

    def test_refused(self):
        for raw in ("/api/../admin", "/api/%2e%2e/admin", "/./api", "/api/%00", "/api\\admin", "/api/%5cadmin"):
            with self.subTest(raw=raw):
                self.assertIsNone(clean_path(raw))


class AuthorizedTest(unittest.TestCase):
    def test_good_credentials(self):
        self.assertTrue(authorized(basic(USER, PASS), USER, PASS))

    def test_bad_credentials(self):
        for header in (
            None,
            "",
            "Bearer x",
            basic(USER, "wrong"),
            basic("wrong", PASS),
            "Basic !!!",
            "Basic " + base64.b64encode(b"no-colon").decode(),
            "Basic " + base64.b64encode("é:é".encode()).decode(),
        ):
            with self.subTest(header=header):
                self.assertFalse(authorized(header, USER, PASS))


class EchoTest(unittest.TestCase):
    def test_echo(self):
        self.assertEqual(echo({"msg": ["hi"]}), (200, {"echo": "hi", "length": 2, "upper": "HI"}))

    def test_empty(self):
        self.assertEqual(echo({}), (200, {"echo": "", "length": 0, "upper": ""}))

    def test_too_long(self):
        status, body = echo({"msg": ["x" * (server.MAX_MESSAGE + 1)]})
        self.assertEqual(status, 400)
        self.assertIn("error", body)


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config = {"host": "127.0.0.1", "port": 0, "user": USER, "password": PASS}
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(config))
        cls.httpd.daemon_threads = True
        threading.Thread(target=cls.httpd.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def get(self, path, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.httpd.server_address[1], timeout=5)
        try:
            conn.request("GET", path, headers=headers or {})
            response = conn.getresponse()
            return response.status, response.getheaders(), response.read()
        finally:
            conn.close()

    def test_routes(self):
        for path, status in (
            ("/", 200),
            ("/api/healthz", 200),
            ("/api/echo?msg=hello", 200),
            ("/api/admin", 401),
            ("/nope", 404),
            ("/api/%2e%2e/admin", 400),
        ):
            with self.subTest(path=path):
                self.assertEqual(self.get(path)[0], status)

    def test_echo_body(self):
        _, _, body = self.get("/api/echo?msg=hello%20there")
        self.assertEqual(json.loads(body), {"echo": "hello there", "length": 11, "upper": "HELLO THERE"})

    def test_admin_with_credentials(self):
        status, _, body = self.get("/api/admin", {"Authorization": basic(USER, PASS)})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"admin": True, "user": USER})

    def test_admin_challenge(self):
        status, headers, _ = self.get("/api/admin", {"Authorization": basic(USER, "wrong")})
        self.assertEqual(status, 401)
        self.assertIn(("WWW-Authenticate", 'Basic realm="echo-api"'), headers)

    def test_nosniff(self):
        _, headers, _ = self.get("/api/healthz")
        self.assertIn(("X-Content-Type-Options", "nosniff"), headers)


if __name__ == "__main__":
    unittest.main()
