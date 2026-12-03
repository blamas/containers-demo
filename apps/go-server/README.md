# go-server

Upstream [traefik/whoami](https://github.com/traefik/whoami), a small Go HTTP server that reports what it receives,
compiled from source with `go install` and no change. The version it builds is `VERSION` in
[`docker-bake.hcl`](docker-bake.hcl), tracked by Renovate; the base images are pinned in the [`Dockerfile`](Dockerfile).
How the build pins inputs: [`docs/security.md`](../../docs/security.md).

## Contents

| Path                    | Notes                                                                     |
| ----------------------- | ------------------------------------------------------------------------- |
| `/usr/local/bin/whoami` | The server, statically linked, built with `CGO_ENABLED=0` and `-trimpath` |
| `alpine` base           | Official `alpine` image; no other tools are added                         |

The image runs as `65532:65532`, has no setuid or setgid binaries, and its entrypoint is `whoami`. It forks nothing and
writes no file: the root filesystem can be read-only. It sets no SIGTERM handler, so the Go runtime ends the process on
the signal with a non-zero status.

## Routes

One process, port 8080 (`WHOAMI_PORT_NUMBER`).

| Path            | Serves                                                           |
| --------------- | ---------------------------------------------------------------- |
| `/`             | The hostname, IPs and the request, as text                       |
| `/api`          | The same as JSON                                                 |
| `/health`       | `200` by default; a `POST` with a status code as body changes it |
| `/openapi.yaml` | The upstream OpenAPI description                                 |

Upstream also serves `/data`, `/bench`, `/echo` (WebSocket) and gRPC on the same port.

## Updates

Nothing updates itself. Renovate bumps `VERSION` and the base image digests under the default minor, patch and digest
auto-merge, gated by the container tests; majors wait for a review.

## Runtime requirements

What the image cannot set for itself:

- Environment:
  - `WHOAMI_PORT_NUMBER`: the listening port, set to `8080` in the image because upstream defaults to `80`, which a
    non-root user cannot bind.
  - `WHOAMI_NAME`: optional name echoed in responses.
- Security context: `runAsNonRoot`, `readOnlyRootFilesystem` and all capabilities dropped all work. No volume or `/tmp`
  is needed.
- Probe: `GET /health` answers `200`.
