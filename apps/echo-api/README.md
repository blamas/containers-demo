# echo-api

Demo HTTP service that answers with what it was sent, plus one route behind basic auth. Standard library Python only, so
there is no dependency install. Its version is its own semver, bumped by hand in [`docker-bake.hcl`](docker-bake.hcl);
the base image is pinned in the [`Dockerfile`](Dockerfile). How the build pins inputs:
[`docs/security.md`](../../docs/security.md).

## Contents

| Path               | Notes                                                                                                  |
| ------------------ | ------------------------------------------------------------------------------------------------------ |
| `/app/server.py`   | The service, run as `python -m server` from `/app`; bytecode is precompiled at build                   |
| `/app/index.html`  | The landing page, served at `/`                                                                        |
| `python`           | Official `python:alpine` base, pip removed; no other tools are added                                   |
| [`tests/`](tests/) | Unit tests, run in a build stage that the runtime stage copies from, so a failing test fails the build |
| [`api/`](api/)     | Source of `/app`                                                                                       |

The image runs as `65534:65534` (`nobody`), has no setuid or setgid binaries, and its entrypoint is
`python -m server`. It forks nothing and handles SIGTERM itself, so it needs no init. It writes no file: the root
filesystem can be read-only.

## Routes

One process, port 8080 (`PORT`).

| Path           | Serves                                                                     |
| -------------- | -------------------------------------------------------------------------- |
| `/`            | Landing page                                                               |
| `/api/echo`    | `?msg=` back as JSON with its length, up to 280 characters, else `400`     |
| `/api/admin`   | `200` with basic auth matching `ECHO_USERNAME`/`ECHO_PASSWORD`, else `401` |
| `/api/healthz` | Probe                                                                      |

Paths are percent-decoded once and refused with `400` when they contain a `.` or `..` segment, a NUL or a backslash.
Every response carries `X-Content-Type-Options: nosniff`.

## Updates

Nothing updates itself. Renovate bumps the base image digest and tag under the default minor, patch and digest
auto-merge, gated by the unit tests and the container tests running on the new base; majors wait for a review. The
image has no Renovate-tracked `VERSION`: bump it by hand when the code in `api/` changes.

## Runtime requirements

What the image cannot set for itself:

- Environment:
  - `ECHO_USERNAME`, `ECHO_PASSWORD`: required, the credentials of `/api/admin`. Inject them from a secret, never bake
    them. The process exits with status 2 when either is missing or `PORT` is invalid.
  - `HOST`: the address to bind; unset, it binds every interface.
  - `PORT`: defaults to `8080`.
- Security context: `runAsNonRoot`, `readOnlyRootFilesystem` and all capabilities dropped all work. No volume or `/tmp`
  is needed.
- Probe: `GET /api/healthz` answers `200`.
