# archive-job

One-shot job image: it packs a directory into a dated tarball, encrypts it to an [age](https://age-encryption.org)
public recipient, prunes old archives and writes a Prometheus textfile. Encrypting to a public key means the job holds
no secret: the matching identity stays with whoever restores. The version is pinned in
[`docker-bake.hcl`](docker-bake.hcl); how the build pins and verifies it: [`docs/security.md`](../../docs/security.md).

## Contents

| Path or tool                                       | Notes                                                                                              |
| -------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| `age`, `age-keygen`                                | `VERSION` and the image tag follow age; static binaries, `age-keygen` is there to make an identity |
| `/usr/local/bin/archive-job`                       | The job, see [Job](#job). Bundled and read-only                                                    |
| `tar`, `gzip`                                      | Alpine's busybox applets                                                                           |
| `tini`                                             | Init, so signals reach the job and the pipeline it forks                                           |
| [`scripts/fetch-tools.sh`](scripts/fetch-tools.sh) | Downloads age and verifies the SHA-256 GitHub publishes for the release asset                      |

The image runs as `65532:65532` (user `archive`), has no setuid or setgid binaries, and its default command is the job
under `tini`.

## Job

[`scripts/archive-job.sh`](scripts/archive-job.sh) is bundled rather than mounted, so a change to it is an image
release.

1. Validates its input and exits with status `2` on a missing or malformed value.
2. Streams `tar -czf` of `SOURCE_DIR` through `age` into a temporary file in `ARCHIVE_DIR`, then renames it to
   `<ARCHIVE_PREFIX>-<UTC YYYYmmddTHHMMSSZ>.tar.gz.age`. An empty `SOURCE_DIR`, a failing `tar` or a rejected recipient
   fails the run with status `1` and leaves no partial archive.
3. Keeps the newest `KEEP` archives with that prefix and deletes the rest. Other files are never touched.
4. Writes `archive_job.prom` in `METRICS_DIR`, atomically.

Archives are created with mode `0600`. To restore, decrypt with the identity and unpack:
`age -d -i identity.txt <archive> | tar -xzf - -C <dir>`.

## Metrics

| Series                                       | Meaning                                     |
| -------------------------------------------- | ------------------------------------------- |
| `archive_job_last_success_timestamp_seconds` | Unix time of the last successful run        |
| `archive_job_archive_bytes`                  | Size of the archive that run wrote          |
| `archive_job_source_files`                   | Regular files it packed                     |
| `archive_job_archives_kept`                  | Archives left after pruning                 |
| `archive_job_last_failure_timestamp_seconds` | Unix time of the last failed run, once seen |

A failed run keeps the previous success series and adds the failure timestamp; a later success keeps it too, so alert
on the failure being newer than the success.

## Updates

No self-updater is involved: age and the base images only change through Renovate, and every bump follows the default
[auto-merge](../../docs/updates.md#auto-merge) policy.

## Runtime requirements

What the image cannot set for itself, so the compose or pod that runs it must provide:

- Root filesystem may be read-only and all capabilities dropped; the job writes only to the volumes below.
- Volumes, all writable by `65532:65532`:
  - `/data/source`: the directory to pack, read only by the job.
  - `/data/archives` (`ARCHIVE_DIR`): persistent, the archives accumulate here.
  - `/metrics` (`METRICS_DIR`): shared with whatever scrapes the `.prom` file.
  - `/tmp`: tmpfs.
- Environment:
  - `AGE_RECIPIENT`: required, an age public key (`age1...`). Not a secret.
  - `SOURCE_DIR`, `ARCHIVE_DIR`, `METRICS_DIR`: default to the paths above.
  - `ARCHIVE_PREFIX`: defaults to `archive`; letters, digits, `.`, `_` and `-`.
  - `KEEP`: defaults to `7`; a positive integer.
- Schedule: the container runs once and exits; the scheduler is the runtime's.
