package main

import (
	"testing"

	helpers "github.com/blamas/containers-demo/tests"
)

// The pod's volumes: a read-only root filesystem with only /data writable.
var pod = &helpers.ContainerConfig{
	Hardened: true,
	Tmpfs:    map[string]string{"/data": "uid=65534,gid=65534"},
}

func Test(t *testing.T) {
	image := helpers.GetTestImage("ghcr.io/blamas/containers-demo/notes-ui:rolling")

	t.Run("healthz", func(t *testing.T) {
		helpers.RequireHTTPEndpoint(t, image, helpers.HTTPTestConfig{Port: "8080", Path: "/api/healthz"}, pod)
	})

	app := helpers.RequireHTTPEndpoint(t, image, helpers.HTTPTestConfig{Port: "8080", Path: "/"}, pod)

	for _, check := range []struct{ name, script string }{
		{"healthz-body", `python -c 'import json, urllib.request as u; assert json.load(u.urlopen("http://127.0.0.1:8080/api/healthz")) == {"status": "ok"}'`},
		{"healthz-is-json", `python -c 'import urllib.request as u; assert u.urlopen("http://127.0.0.1:8080/api/healthz").headers.get_content_type() == "application/json"'`},
		{"serves-built-frontend", `python -c 'import urllib.request as u; assert b"<title>Notes</title>" in u.urlopen("http://127.0.0.1:8080/").read()'`},
		{"runs-as-nobody", `test "$(id -u):$(id -g)" = 65534:65534`},
		{"app-not-writable", `! touch /app/backend/x /app/frontend/x 2>/dev/null`},
		{"data-writable", `touch /data/x`},
		{"rootfs-read-only", `! touch /x 2>/dev/null`},
		{"bytecode-precompiled", `for m in server store; do ls /app/backend/__pycache__/$m.*.pyc >/dev/null || exit 1; done`},
	} {
		t.Run(check.name, func(t *testing.T) {
			helpers.RequireExecSucceeds(t, app, "sh", "-c", check.script)
		})
	}

	t.Run("notes-round-trip", func(t *testing.T) {
		helpers.RequireExecSucceeds(t, app, "python", "-c", notesRoundTrip)
		helpers.RequireExecSucceeds(t, app, "test", "-s", "/data/notes.json")
	})

	for _, check := range []struct{ name, script string }{
		{"static-assets-present", staticAssetsPresent},
		{"no-setuid", `test -z "$(find / -xdev -type f -perm /6000 2>/dev/null)"`},
		{"no-build-toolchain", `for c in node npm npx pip pip3 gcc cc; do ! command -v $c >/dev/null || exit 1; done; ! python -m pip --version 2>/dev/null`},
		{"no-tests-or-sources-shipped", `! test -e /app/backend/tests && ! test -e /app/frontend/src && ! test -e /app/frontend/package.json && test -z "$(find /app -name '*.ts' -o -name '*.svelte' | head -n 1)"`},
		{"rejects-bad-port", `PORT=http python /app/backend/server.py >/dev/null 2>&1; test $? -eq 2`},
	} {
		t.Run(check.name, func(t *testing.T) {
			helpers.RequireCommandSucceeds(t, image, pod, "sh", "-c", check.script)
		})
	}
}

// staticAssetsPresent checks the built page and every script and stylesheet it
// references, not only that the server answers.
const staticAssetsPresent = `
set -e
cd /app/frontend
test -s index.html
files=$(grep -oE '\./[A-Za-z0-9_.-]+\.(js|css)' index.html)
test -n "$files"
for f in $files; do test -s "$f"; done
ls ./*.js >/dev/null
`

const notesRoundTrip = `
import json, urllib.request

base = "http://127.0.0.1:8080/api/notes"

def call(method, url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req)

created = call("POST", base, {"title": "  Demo  ", "body": "hello"})
assert created.status == 201
note = json.load(created)
assert note["title"] == "Demo" and note["body"] == "hello" and note["id"] and note["created"]
assert note in json.load(call("GET", base))
assert call("DELETE", f"{base}/{note['id']}").status == 204
assert note not in json.load(call("GET", base))
`
