# containers-demo

> **Demo: the images are fakes, the pipeline is real.** This is the tooling and CI of a private container image
> repository, copied as it is. Every image was replaced by a small fake one that gives the pipeline something to build,
> test, release, update and scan.

Container images built on GitHub-hosted runners and published to `ghcr.io/blamas/containers-demo/<app>`.

## Overview

- One directory per image under `apps/`, built for `linux/amd64` and tested with testcontainers before it is published
- Every version pinned in the image's `docker-bake.hcl`, every download checked against its upstream checksum
- Pull requests build and test the images they touch; merges to `main` publish them as `<version>` and `rolling`
- Renovate keeps every pin current and auto-merges what passes CI; a weekly scan files fixable vulnerabilities as issues
- Images run as a non-root user and are meant to be pinned by digest:
  `ghcr.io/blamas/containers-demo/<app>:<version>@sha256:...`

## Architecture

```mermaid
flowchart LR
    renovate(["Renovate"]) -->|update PRs| pr["Pull request"]
    dev(["dev workstation"]) -->|PRs| pr
    pr -->|lint, build, test| runners["GitHub-hosted runners"]
    pr -->|merge| main["main"]
    main -->|release| runners
    runners -->|push| ghcr[("ghcr.io/blamas/containers-demo")]
    ghcr -->|weekly Grype scan| issues["vulnerability issues"]
```

Detail: [`docs/ci.md`](docs/ci.md) (builds and releases), [`docs/updates.md`](docs/updates.md) (Renovate),
[`docs/security.md`](docs/security.md) (supply chain and scanning).

## Where to look

| Flow                                         | Live                                                                                                                                                                                                          |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Pull request checks: lint, build, test       | [Pull Request runs](https://github.com/blamas/containers-demo/actions/workflows/pull-request.yaml)                                                                                                            |
| Renovate updates merged on green checks      | [Merged Renovate PRs](https://github.com/blamas/containers-demo/pulls?q=is%3Apr+author%3Aapp%2Fblamas-renovate+is%3Amerged)                                                                                   |
| Majors and never-auto-merge updates          | [Open Renovate PRs](https://github.com/blamas/containers-demo/pulls?q=is%3Apr+author%3Aapp%2Fblamas-renovate+is%3Aopen)                                                                                       |
| Every pin Renovate tracks                    | [Renovate Dashboard](https://github.com/blamas/containers-demo/issues?q=is%3Aissue+in%3Atitle+%22Renovate+Dashboard%22)                                                                                       |
| Releases to GHCR, and the retry of a failure | [Release runs](https://github.com/blamas/containers-demo/actions/workflows/release.yaml), [Retry Release runs](https://github.com/blamas/containers-demo/actions/workflows/retry-release.yaml)                |
| Weekly vulnerability scan                    | [Scan runs](https://github.com/blamas/containers-demo/actions/workflows/vulnerability-scan.yaml), [vulnerability issues](https://github.com/blamas/containers-demo/issues?q=is%3Aissue+label%3Avulnerability) |
| Published images                             | [Packages](https://github.com/blamas?tab=packages&repo_name=containers-demo)                                                                                                                                  |

## Images

| Image                                           | Purpose                                                        |
| ----------------------------------------------- | -------------------------------------------------------------- |
| [`archive-job`](apps/archive-job/README.md)     | One-shot job that packs a directory into an encrypted archive  |
| [`dice-exporter`](apps/dice-exporter/README.md) | Prometheus exporter for a JSON dice service                    |
| [`echo-api`](apps/echo-api/README.md)           | Small HTTP service that answers with what it was sent          |
| [`go-server`](apps/go-server/README.md)         | An upstream Go HTTP server compiled from source                |
| [`notes-ui`](apps/notes-ui/README.md)           | Notes app: a Svelte frontend and a Python backend in one image |
| [`toolbox`](apps/toolbox/README.md)             | Workspace image bundling pinned command-line tools             |

## Day to day

```sh
just local-build <app>    # build an app and run its tests locally
just --list               # everything else
```

## Structure

```text
apps/<name>/           # Dockerfile, docker-bake.hcl, container tests, README, files copied into the image
tests/helpers.go       # shared testcontainers-go helpers
.github/workflows/     # pull requests, releases, retries, vulnerability scan, labels, secret scanning
.github/actions/       # composite actions shared by the build workflows
.renovate/             # Renovate presets
docs/                  # explanation and how-to docs
```

## Documentation

Docs follow Diátaxis; the conventions are in [`CLAUDE.md`](CLAUDE.md#documentation).

Explanation (why it is built this way):

- [`docs/ci.md`](docs/ci.md): pull request checks, releases, retries, runners and tokens
- [`docs/updates.md`](docs/updates.md): Renovate, auto-merge policy, labels
- [`docs/security.md`](docs/security.md): pinning, checksums, image hardening, vulnerability scan

How-to (one task each):

- [`docs/how-to/add-image.md`](docs/how-to/add-image.md): add an image
- [`docs/how-to/build-locally.md`](docs/how-to/build-locally.md): build and test an image locally
- [`docs/how-to/release-image.md`](docs/how-to/release-image.md): release an image by hand

Reference (next to the code): each image's `README.md`, linked from the table above.

## License

MIT, see [`LICENSE`](LICENSE). Workflows, composite actions and `tests/helpers.go` are adapted from
[home-operations/containers](https://github.com/home-operations/containers) (Apache-2.0): see
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
