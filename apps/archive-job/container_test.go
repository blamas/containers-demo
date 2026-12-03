package main

import (
	"testing"

	"github.com/moby/moby/api/types/container"
	"github.com/stretchr/testify/require"

	helpers "github.com/blamas/containers-demo/tests"
)

func Test(t *testing.T) {
	image := helpers.GetTestImage("ghcr.io/blamas/containers-demo/archive-job:rolling")

	for _, cmd := range [][]string{
		{"age", "--version"},
		{"age-keygen", "--version"},
		{"tini", "--version"},
		{"sh", "-n", "/usr/local/bin/archive-job"},
	} {
		t.Run(cmd[0], func(t *testing.T) {
			helpers.RequireCommandSucceeds(t, image, nil, cmd[0], cmd[1:]...)
		})
	}

	for _, check := range []struct{ name, script string }{
		{"runs-as-archive", `test "$(id -u):$(id -g)" = 65532:65532`},
		{"no-setuid", `test -z "$(find / -xdev -type f -perm /6000 2>/dev/null)"`},
		{"no-baked-secrets", `! env | grep -E '^AGE' && test -z "$(find /data /metrics /tmp /root /home -type f 2>/dev/null)"`},
		{"script-read-only", `! test -w /usr/local/bin/archive-job`},
		{"binaries-static", `! ldd /usr/local/bin/age /usr/local/bin/age-keygen 2>&1 | grep -q '=>'`},
		{"volumes-writable", `test -w /data/source && test -w /data/archives && test -w /metrics`},
	} {
		t.Run(check.name, func(t *testing.T) {
			helpers.RequireCommandSucceeds(t, image, nil, "sh", "-c", check.script)
		})
	}

	t.Run("script-needs-recipient", func(t *testing.T) {
		t.Parallel()
		require.Equal(t, 2, helpers.CommandExitCode(t, image, locked(nil), "/usr/local/bin/archive-job"))
	})

	for _, check := range []struct {
		name string
		env  map[string]string
	}{
		{"rejects-bad-recipient-prefix", map[string]string{"AGE_RECIPIENT": "not-a-key"}},
		{"rejects-zero-keep", map[string]string{"AGE_RECIPIENT": "age1dummy", "KEEP": "0"}},
		{"rejects-non-numeric-keep", map[string]string{"AGE_RECIPIENT": "age1dummy", "KEEP": "many"}},
		{"rejects-path-in-prefix", map[string]string{"AGE_RECIPIENT": "age1dummy", "ARCHIVE_PREFIX": "../x"}},
	} {
		t.Run(check.name, func(t *testing.T) {
			t.Parallel()
			require.Equal(t, 2, helpers.CommandExitCode(t, image, locked(check.env), "/usr/local/bin/archive-job"))
		})
	}

	t.Run("round-trip", func(t *testing.T) {
		t.Parallel()
		helpers.RequireCommandSucceeds(t, image, locked(nil), "sh", "-c", setup+roundTrip)
	})

	t.Run("prunes-to-keep", func(t *testing.T) {
		t.Parallel()
		helpers.RequireCommandSucceeds(t, image, locked(nil), "sh", "-c", setup+prune)
	})

	t.Run("writes-metrics", func(t *testing.T) {
		t.Parallel()
		helpers.RequireCommandSucceeds(t, image, locked(nil), "sh", "-c", setup+metrics)
	})

	t.Run("failure-is-recorded", func(t *testing.T) {
		t.Parallel()
		helpers.RequireCommandSucceeds(t, image, locked(nil), "sh", "-c", setup+failure)
	})
}

// Read-only root, no capabilities, writes only to the documented volumes and /tmp.
func locked(env map[string]string) *helpers.ContainerConfig {
	return &helpers.ContainerConfig{
		Env: env,
		HostConfig: func(hc *container.HostConfig) {
			hc.ReadonlyRootfs = true
			hc.CapDrop = []string{"ALL"}
			hc.SecurityOpt = []string{"no-new-privileges"}
			hc.Tmpfs = map[string]string{
				"/tmp":           "mode=1777",
				"/data/source":   "uid=65532,gid=65532",
				"/data/archives": "uid=65532,gid=65532",
				"/metrics":       "uid=65532,gid=65532",
			}
		},
	}
}

// setup makes a throwaway identity and a small source tree; the identity never leaves the container.
const setup = `
set -e
age-keygen -o /tmp/identity.txt 2>/dev/null
export AGE_RECIPIENT=$(age-keygen -y /tmp/identity.txt)
mkdir /data/source/sub
printf 'hello\n' >/data/source/a.txt
head -c 65536 /dev/urandom >/data/source/sub/b.bin
`

const roundTrip = `
archive-job
set -- /data/archives/archive-*.tar.gz.age
test "$#" -eq 1
mkdir /tmp/out
age -d -i /tmp/identity.txt "$1" | tar -xzf - -C /tmp/out
diff -r /data/source /tmp/out
test "$(stat -c %a "$1")" = 600
`

const prune = `
for d in 20200101 20200102 20200103 20200104; do : >"/data/archives/archive-${d}T000000Z.tar.gz.age"; done
: >/data/archives/other-20200101T000000Z.tar.gz.age
KEEP=2 archive-job
test "$(ls /data/archives/archive-*.tar.gz.age | wc -l)" -eq 2
test ! -e /data/archives/archive-20200101T000000Z.tar.gz.age
test ! -e /data/archives/archive-20200102T000000Z.tar.gz.age
test -e /data/archives/archive-20200104T000000Z.tar.gz.age
test -e /data/archives/other-20200101T000000Z.tar.gz.age
`

const metrics = `
ARCHIVE_PREFIX=nightly archive-job
f=/metrics/archive_job.prom
test -s "$f"
for s in archive_job_last_success_timestamp_seconds archive_job_archive_bytes archive_job_source_files archive_job_archives_kept; do
	grep -q "^$s [0-9]" "$f"
done
grep -q '^archive_job_source_files 2$' "$f"
grep -q '^archive_job_archives_kept 1$' "$f"
! grep -q archive_job_last_failure "$f"
`

const failure = `
archive-job
AGE_RECIPIENT=age1invalid-but-prefixed
export AGE_RECIPIENT
rc=0
archive-job || rc=$?
test "$rc" -eq 1
f=/metrics/archive_job.prom
grep -q '^archive_job_last_failure_timestamp_seconds [0-9]' "$f"
grep -q '^archive_job_last_success_timestamp_seconds [0-9]' "$f"
test "$(ls -A /data/archives | wc -l)" -eq 1
`
