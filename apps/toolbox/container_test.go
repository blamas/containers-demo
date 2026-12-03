package main

import (
	"testing"

	helpers "github.com/blamas/containers-demo/tests"
)

func Test(t *testing.T) {
	image := helpers.GetTestImage("ghcr.io/blamas/containers-demo/toolbox:rolling")

	for _, check := range []struct{ name, script string }{
		{"gh", `gh --version`},
		{"kubectl", `kubectl version --client`},
		{"yq", `yq --version`},
		{"just", `just --version`},
		{"mise", `mise --version`},
		{"bun", `bun --version`},
		{"bats", `bats --version`},
		{"base-tools", `bash --version && git --version && jq --version && command -v less tini`},
		{"runs-as-toolbox", `test "$(id -u):$(id -g)" = 1000:1000 && test "$HOME" = /home/toolbox && test -w /home/toolbox`},
		{"no-setuid", `test -z "$(find / -xdev -type f -perm /6000 2>/dev/null)"`},
		{"tools-not-writable", `for f in gh kubectl yq just mise bun bats; do ! test -w "$(command -v $f)" || exit 1; done; ! test -w /usr/local/bin`},
		{"updates-and-telemetry-off", `test "$GH_NO_UPDATE_NOTIFIER" = 1 && test "$GH_TELEMETRY" = false && test "$DO_NOT_TRACK" = 1`},
		{"no-baked-token", `! env | grep -E '^(GH_TOKEN|GITHUB_TOKEN)='`},
		{"no-build-secret", `! test -e /run/secrets && ! test -e /run/secrets/github_token`},
		{"bats-runs-a-file", `printf '@test "adds" {\n  [ "$((1 + 1))" -eq 2 ]\n}\n' >/tmp/demo.bats && bats /tmp/demo.bats`},
	} {
		t.Run(check.name, func(t *testing.T) {
			helpers.RequireCommandSucceeds(t, image, nil, "sh", "-c", check.script)
		})
	}

	t.Run("hardened-tools", func(t *testing.T) {
		helpers.RequireCommandSucceeds(t, image, &helpers.ContainerConfig{Hardened: true}, "sh", "-c", `gh --version && yq --version && just --version`)
	})

	t.Run("hardened-bats", func(t *testing.T) {
		helpers.RequireCommandSucceeds(t, image, &helpers.ContainerConfig{Hardened: true, Tmpfs: map[string]string{"/tmp": "rw,mode=1777"}},
			"sh", "-c", `printf '@test "adds" {\n  [ "$((1 + 1))" -eq 2 ]\n}\n' >/tmp/demo.bats && bats /tmp/demo.bats`)
	})
}
