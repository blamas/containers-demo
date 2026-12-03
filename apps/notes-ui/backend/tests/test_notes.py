import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from server import ConfigError, clean_path, load_config, make_handler
from store import MAX_BODY, MAX_NOTES, MAX_TITLE, Store, StoreFull, validate_draft


class ValidateDraftTest(unittest.TestCase):
    def test_trims(self):
        self.assertEqual(validate_draft({"title": "  Hi ", "body": " there\n"}), ("Hi", "there"))

    def test_body_optional(self):
        self.assertEqual(validate_draft({"title": "Hi"}), ("Hi", ""))

    def test_refused(self):
        for payload in (
            [],
            {},
            {"title": "   "},
            {"title": 3},
            {"title": "a", "body": None},
            {"title": "x" * (MAX_TITLE + 1)},
            {"title": "a", "body": "x" * (MAX_BODY + 1)},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                validate_draft(payload)


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_add_persists_across_instances(self):
        note = Store(self.tmp.name).add("t", "b")
        self.assertEqual(Store(self.tmp.name).list(), [note])
        self.assertEqual(len(note["id"]), 32)
        self.assertTrue(note["created"].endswith("Z"))

    def test_delete(self):
        store = Store(self.tmp.name)
        note = store.add("t", "b")
        self.assertFalse(store.delete("0" * 32))
        self.assertTrue(store.delete(note["id"]))
        self.assertEqual(Store(self.tmp.name).list(), [])

    def test_write_leaves_no_temp_files(self):
        store = Store(self.tmp.name)
        store.add("t", "b")
        self.assertEqual(os.listdir(self.tmp.name), ["notes.json"])

    def test_failed_write_keeps_previous_state(self):
        store = Store(self.tmp.name)
        store.add("kept", "")
        os.chmod(self.tmp.name, 0o500)
        self.addCleanup(os.chmod, self.tmp.name, 0o700)
        if os.access(self.tmp.name, os.W_OK):
            self.skipTest("directory permissions are not enforced")
        with self.assertRaises(OSError):
            store.add("lost", "")
        self.assertEqual([n["title"] for n in store.list()], ["kept"])

    def test_full(self):
        store = Store(self.tmp.name)
        store.notes = [{"id": str(i)} for i in range(MAX_NOTES)]
        with self.assertRaises(StoreFull):
            store.add("t", "b")


class ConfigTest(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(
            load_config({}),
            {"host": "", "port": 8080, "static_dir": "/app/frontend", "notes_dir": "/data"},
        )

    def test_bad_port(self):
        for port in ("http", "0", "65536"):
            with self.subTest(port=port), self.assertRaises(ConfigError):
                load_config({"PORT": port})


class CleanPathTest(unittest.TestCase):
    def test_refused(self):
        for raw in ("/../x", "/%2e%2e/x", "/a/./b", "/a%00", "/a\\b", "/%5cx"):
            with self.subTest(raw=raw):
                self.assertIsNone(clean_path(raw))

    def test_plain(self):
        self.assertEqual(clean_path("/assets/a.js?v=1"), "/assets/a.js")


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        (base / "static" / "assets").mkdir(parents=True)
        (base / "static" / "index.html").write_text("<h1>notes</h1>")
        (base / "static" / "assets" / "app.js").write_text("export {}")
        (base / "secret.txt").write_text("outside")
        (base / "static" / "escape").symlink_to(base / "secret.txt")
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(Store(str(base / "data")), str(base / "static")))
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.tmp.cleanup()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.httpd.server_address[1], timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, response.getheader("Content-Type"), response.read()
        finally:
            conn.close()

    def post(self, payload):
        return self.request("POST", "/api/notes", json.dumps(payload), {"Content-Type": "application/json"})

    def test_healthz(self):
        status, _, body = self.request("GET", "/api/healthz")
        self.assertEqual((status, json.loads(body)), (200, {"status": "ok"}))

    def test_static_files_and_types(self):
        status, ctype, body = self.request("GET", "/")
        self.assertEqual((status, ctype, body), (200, "text/html; charset=utf-8", b"<h1>notes</h1>"))
        status, ctype, _ = self.request("GET", "/assets/app.js")
        self.assertEqual(status, 200)
        self.assertTrue(ctype.startswith("text/javascript"))

    def test_static_refuses_traversal_and_symlinks(self):
        self.assertEqual(self.request("GET", "/%2e%2e/secret.txt")[0], 400)
        self.assertEqual(self.request("GET", "/escape")[0], 404)
        self.assertEqual(self.request("GET", "/missing.js")[0], 404)

    def test_note_round_trip(self):
        status, _, body = self.post({"title": " First ", "body": "hello"})
        note = json.loads(body)
        self.assertEqual((status, note["title"]), (201, "First"))
        self.assertIn(note, json.loads(self.request("GET", "/api/notes")[2]))
        self.assertEqual(self.request("DELETE", f"/api/notes/{note['id']}")[0], 204)
        self.assertNotIn(note, json.loads(self.request("GET", "/api/notes")[2]))
        self.assertEqual(self.request("DELETE", f"/api/notes/{note['id']}")[0], 404)

    def test_post_rejections(self):
        self.assertEqual(self.post({"title": ""})[0], 400)
        self.assertEqual(self.request("POST", "/api/notes", "not json", {})[0], 400)
        self.assertEqual(self.post({"title": "a", "body": "x" * 9000})[0], 413)

    def test_unknown_api_path(self):
        self.assertEqual(self.request("GET", "/api/nope")[0], 404)
        self.assertEqual(self.request("DELETE", "/api/notes/not-an-id")[0], 404)


if __name__ == "__main__":
    unittest.main()
