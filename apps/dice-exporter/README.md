# dice-exporter

Demo Prometheus exporter that polls a JSON dice service over HTTP with a bearer token and exposes the rolls on
`/metrics`. First-party code, built from this directory; how the build pins and verifies its inputs:
[`docs/security.md`](../../docs/security.md).

## Contents

| Path                               | Notes                                                                                                                 |
| ---------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| `/app/exporter.py`                 | The exporter, run by the image's `python`                                                                             |
| `/app/.venv`                       | Dependencies exactly as [`uv.lock`](uv.lock) pins them, installed with their recorded hashes, bytecode precompiled    |
| [`tests/`](tests/test_exporter.py) | Unit tests, run in a build stage the final image depends on: a failing test fails the build, and they are not shipped |

The final stage is the Python slim runtime with `pip` removed: no `uv`, compiler or shell tooling beyond what that base
ships. The image runs as `65532:65532` (user `exporter`, no home) and has no setuid or setgid binaries.

`VERSION` in [`docker-bake.hcl`](docker-bake.hcl) is the image's own semver, not an upstream's: bump it by hand together
with `version` in [`pyproject.toml`](pyproject.toml) when the exporter changes. The source is this repository.

## Processes

One process: `python /app/exporter.py` (the entrypoint), listening on `9108` (`LISTEN_PORT`). A background thread polls
`DICE_URL` every `SCRAPE_INTERVAL` seconds. The service must answer `{"dice": [...]}` with 1 to 100 integers from 1 to 6;
anything else counts as a failure. Redirects are not followed, so the token never leaves the configured host. A failed
collection is logged as `Collection failed: <reason>` and reported as `dice_collect_errors 1` instead of exiting; the
token is never logged. A `SIGTERM` handler stops the process at once as PID 1, with exit status 0.

| Metric                                | Type    | Meaning                                       |
| ------------------------------------- | ------- | --------------------------------------------- |
| `dice_last_roll{die="<index>"}`       | gauge   | Value of each die in the last successful roll |
| `dice_sum`                            | gauge   | Sum of the last successful roll               |
| `dice_rolls_total`                    | counter | Dice read from the service                    |
| `dice_collect_errors`                 | gauge   | `1` when the last collection failed, else `0` |
| `dice_up`                             | gauge   | `1` when the last collection succeeded        |
| `dice_last_success_timestamp_seconds` | gauge   | Unix time of the last successful collection   |

## Updates

Dependency pins live in `pyproject.toml` and `uv.lock`; Renovate bumps them and has to refresh the lock with `uv` (a
self-hosted Renovate needs `uv` available). Base image and `uv` digests are tracked in the [`Dockerfile`](Dockerfile).

## Runtime requirements

- Env:
  - `DICE_URL` (required): an `http://` or `https://` URL without credentials.
  - `DICE_TOKEN` (required): sent as `Authorization: Bearer`. Pass it from a secret; the image bakes none. It must not
    contain whitespace or control characters.
  - `SCRAPE_INTERVAL` (default `30`) and `REQUEST_TIMEOUT` (default `10`): seconds, integers of at least 1. A hung
    service fails the collection with a timeout instead of blocking the loop.
  - `LISTEN_PORT` (default `9108`): an integer from 1 to 65535.
  - A missing or invalid value stops the process with status 2.
- Network: egress to the dice service; ingress on `9108` for the scraper.
- Filesystem: writes nothing. Run with `readOnlyRootFilesystem` and all capabilities dropped; no volume or `/tmp` needed.
