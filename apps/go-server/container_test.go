package main

import (
	"testing"

	helpers "github.com/blamas/containers-demo/tests"
)

func Test(t *testing.T) {
	image := helpers.GetTestImage("ghcr.io/blamas/containers-demo/go-server:rolling")

	for _, check := range []struct{ name, script string }{
		{"binary-runs", `whoami --help`},
		{"runs-as-65532", `test "$(id -u):$(id -g)" = 65532:65532`},
		{"no-setuid", `test -z "$(find / -xdev -type f -perm /6000 2>/dev/null)"`},
		{"binary-not-writable", `test -x /usr/local/bin/whoami && ! test -w /usr/local/bin/whoami`},
		{"statically-linked", `! ldd /usr/local/bin/whoami 2>&1 | grep '=>'`},
		{"no-baked-secrets", `! env | grep -E -i '(PASSWORD|SECRET|TOKEN|KEY)='`},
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
		{"api", "/api", 200},
		{"health", "/health", 200},
		{"openapi", "/openapi.yaml", 200},
	} {
		t.Run(check.name, func(t *testing.T) {
			helpers.RequireHTTPEndpoint(t, image, helpers.HTTPTestConfig{Port: "8080", Path: check.path, StatusCode: check.status},
				&helpers.ContainerConfig{Hardened: true})
		})
	}

	t.Run("responses-from-inside", func(t *testing.T) {
		c := helpers.RequireHTTPEndpoint(t, image, helpers.HTTPTestConfig{Port: "8080", Path: "/health"},
			&helpers.ContainerConfig{Hardened: true})
		helpers.RequireExecSucceeds(t, c, "sh", "-c", `
			host="$(hostname)"
			wget -qO- http://127.0.0.1:8080/ | grep -qx "Hostname: $host" \
			&& wget -qO- http://127.0.0.1:8080/api | grep -q "\"hostname\":\"$host\"" \
			&& wget -qO- http://127.0.0.1:8080/api | grep -q '"method":"GET"'`)
	})
}
