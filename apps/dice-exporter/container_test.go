package main

import (
	"io"
	"testing"
	"time"

	"github.com/stretchr/testify/require"

	helpers "github.com/blamas/containers-demo/tests"
)

// dummy value: nothing here is a real credential
const secretCanary = "canary-token-must-never-be-logged"

func Test(t *testing.T) {
	image := helpers.GetTestImage("ghcr.io/blamas/containers-demo/dice-exporter:rolling")

	for _, cmd := range [][]string{
		{"python", "--version"},
		{"python", "-c", "import prometheus_client, urllib.request, ssl, json"},
	} {
		t.Run(cmd[0], func(t *testing.T) {
			helpers.RequireCommandSucceeds(t, image, nil, cmd[0], cmd[1:]...)
		})
	}

	for _, check := range []struct{ name, script string }{
		{"runs-as-65532", `test "$(id -u):$(id -g)" = 65532:65532`},
		{"no-setuid", `test -z "$(find / -xdev -type f -perm /6000 2>/dev/null)"`},
		{"no-baked-secrets", `! env | grep -Eq '^(DICE_|.*(API_KEY|TOKEN|SECRET|PASSWORD)=)'`},
		{"no-package-manager", `! command -v uv && ! command -v pip && ! python -c 'import pip' 2>/dev/null`},
		{"dependencies-precompiled", `find /app/.venv -name '*.pyc' -path '*prometheus_client*' | grep -q .`},
		{"app-is-read-only", `! test -w /app && ! test -w /app/exporter.py`},
		{"missing-url-fails", `out=$(python /app/exporter.py 2>&1); test $? -ne 0 && echo "$out" | grep -q 'Missing required env var: DICE_URL'`},
		{"missing-token-fails", `out=$(DICE_URL=http://dice.example.invalid python /app/exporter.py 2>&1); test $? -ne 0 && echo "$out" | grep -q 'Missing required env var: DICE_TOKEN'`},
		{"non-http-url-fails", `out=$(DICE_URL=ftp://dice.example.invalid DICE_TOKEN=t python /app/exporter.py 2>&1); test $? -ne 0 && echo "$out" | grep -q 'DICE_URL must be a valid http or https URL'`},
		{"bad-interval-fails", `out=$(DICE_URL=http://dice.example.invalid DICE_TOKEN=t SCRAPE_INTERVAL=0 python /app/exporter.py 2>&1); test $? -ne 0 && echo "$out" | grep -q 'SCRAPE_INTERVAL must be >= 1'`},
		{"bad-request-timeout-fails", `out=$(DICE_URL=http://dice.example.invalid DICE_TOKEN=t REQUEST_TIMEOUT=0 python /app/exporter.py 2>&1); test $? -ne 0 && echo "$out" | grep -q 'REQUEST_TIMEOUT must be >= 1'`},
	} {
		t.Run(check.name, func(t *testing.T) {
			helpers.RequireCommandSucceeds(t, image, nil, "sh", "-c", check.script)
		})
	}

	t.Run("serves-metrics", func(t *testing.T) {
		c := helpers.RequireHTTPEndpoint(t, image, helpers.HTTPTestConfig{Port: "9108", Path: "/metrics"}, &helpers.ContainerConfig{
			Env: map[string]string{
				// Nothing listens on port 1: every collection fails, which the exporter must report instead of dying.
				"DICE_URL":        "http://127.0.0.1:1/",
				"DICE_TOKEN":      secretCanary,
				"REQUEST_TIMEOUT": "2",
			},
			Hardened: true,
		})

		helpers.RequireExecSucceeds(t, c, "python", "-c", waitForCollectErrors)

		logs, err := c.Logs(t.Context())
		require.NoError(t, err)
		out, err := io.ReadAll(logs)
		require.NoError(t, err)
		require.Contains(t, string(out), "Collection failed")
		require.NotContains(t, string(out), secretCanary)

		stopTimeout := 5 * time.Second
		require.NoError(t, c.Stop(t.Context(), &stopTimeout))
		state, err := c.State(t.Context())
		require.NoError(t, err)
		require.Equal(t, 0, state.ExitCode, "SIGTERM must stop PID 1 cleanly, not wait for SIGKILL")
	})
}

// waitForCollectErrors polls /metrics until the failed collection against the
// unreachable service shows up as dice_collect_errors 1, and checks that the
// documented series are registered.
const waitForCollectErrors = `
import sys, time, urllib.request
body = ""
for _ in range(60):
    body = urllib.request.urlopen("http://127.0.0.1:9108/metrics", timeout=5).read().decode()
    if "dice_collect_errors 1.0" in body:
        break
    time.sleep(1)
else:
    sys.exit("dice_collect_errors never reached 1:\n" + body)
for name, kind in (
    ("dice_last_roll", "gauge"),
    ("dice_sum", "gauge"),
    ("dice_collect_errors", "gauge"),
    ("dice_up", "gauge"),
    ("dice_last_success_timestamp_seconds", "gauge"),
    ("dice_rolls_total", "counter"),
):
    assert "# TYPE " + name + " " + kind in body, name
assert "dice_up 0.0" in body
`
