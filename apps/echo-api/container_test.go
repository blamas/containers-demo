package main

import (
	"testing"

	helpers "github.com/blamas/containers-demo/tests"
)

// dummy values only: nothing here is a real credential
var env = map[string]string{
	"ECHO_USERNAME": "test-user",
	"ECHO_PASSWORD": "test-password",
}

func Test(t *testing.T) {
	image := helpers.GetTestImage("ghcr.io/blamas/containers-demo/echo-api:rolling")

	for _, check := range []struct{ name, script string }{
		{"python-runs", `python --version`},
		{"runs-as-nobody", `test "$(id -u):$(id -g)" = 65534:65534`},
		{"no-setuid", `test -z "$(find / -xdev -type f -perm /6000 2>/dev/null)"`},
		{"no-package-manager", `! command -v pip && ! test -e /usr/local/bin/pip3`},
		{"app-not-writable", `! test -w /app && ! test -w /app/server.py && ! test -w /app/index.html`},
		{"bytecode-precompiled", `ls /app/__pycache__/server.*.pyc`},
		{"no-baked-credentials", `! env | grep -E '^(ECHO_USERNAME|ECHO_PASSWORD)='`},
		{"requires-credentials", `python -m server >/dev/null 2>&1; test $? -eq 2`},
		{"rejects-bad-port", `ECHO_USERNAME=u ECHO_PASSWORD=p PORT=http python -m server >/dev/null 2>&1; test $? -eq 2`},
	} {
		t.Run(check.name, func(t *testing.T) {
			helpers.RequireCommandSucceeds(t, image, &helpers.ContainerConfig{Hardened: true}, "sh", "-c", check.script)
		})
	}

	for _, check := range []struct {
		name, path string
		status     int
	}{
		{"index", "/", 200},
		{"healthz", "/api/healthz", 200},
		{"echo", "/api/echo", 200},
		{"admin-needs-auth", "/api/admin", 401},
		{"unknown-path", "/nope", 404},
		{"dot-segment-refused", "/api/%2e%2e/admin", 400},
	} {
		t.Run(check.name, func(t *testing.T) {
			helpers.RequireHTTPEndpoint(t, image, helpers.HTTPTestConfig{Port: "8080", Path: check.path, StatusCode: check.status},
				&helpers.ContainerConfig{Env: env, Hardened: true})
		})
	}

	t.Run("admin-with-credentials", func(t *testing.T) {
		c := helpers.RequireHTTPEndpoint(t, image, helpers.HTTPTestConfig{Port: "8080", Path: "/api/healthz"},
			&helpers.ContainerConfig{Env: env, Hardened: true})
		helpers.RequireExecSucceeds(t, c, "python", "-c", adminWithCredentials)
	})
}

const adminWithCredentials = `
import base64, json, urllib.request
req = urllib.request.Request("http://127.0.0.1:8080/api/admin")
req.add_header("Authorization", "Basic " + base64.b64encode(b"test-user:test-password").decode())
assert json.load(urllib.request.urlopen(req)) == {"admin": True, "user": "test-user"}
`
