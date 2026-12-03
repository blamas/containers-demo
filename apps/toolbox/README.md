# toolbox

Demo workspace image that bundles downloaded command line tools, one per upstream checksum style. Its tag follows the
GitHub CLI: the pins are in [`docker-bake.hcl`](docker-bake.hcl), the base image in the [`Dockerfile`](Dockerfile). How
the build pins inputs: [`docs/security.md`](../../docs/security.md).

## Contents

| Path                                           | Notes                                                                     |
| ---------------------------------------------- | ------------------------------------------------------------------------- |
| `/usr/local/bin/{gh,kubectl,yq,just,mise,bun}` | Release binaries, each checked in the build against its upstream checksum |
| `/usr/local/bin/bats`                          | bats-core built from its git tag, checked against the pinned commit       |
| `bash`, `git`, `jq`, `less`, `tini`            | Debian packages                                                           |
| [`scripts/`](scripts/)                         | `fetch-tools.sh`, the download and verification step of the build         |

The checks differ per tool: a checksum list, a per-file checksum, a column of a multi-hash list, and GitHub's asset
digest for the tool whose release ships no list. The digest is read through the API, with a BuildKit secret
`github_token` when one is given and anonymously otherwise.

The image runs as `1000:1000` (`toolbox`) with home `/home/toolbox`, has no setuid or setgid binaries, and its
entrypoint is `tini`, which reaps children and forwards signals; the default command is `bash`. Update checks and
telemetry are turned off where a tool has a switch.

## Processes

No daemon: the container runs whatever command it is given.

## Updates

Nothing updates itself. Renovate bumps each pinned version in `docker-bake.hcl` and the base image digest, gated by the
container tests; `VERSION` tracks the GitHub CLI. bats-core is pinned as tag plus commit and its updates wait for a
review.

## Runtime requirements

What the image cannot set for itself:

- Environment: no credential is baked. Pass `GH_TOKEN` and a kubeconfig at run time, from a secret.
- Security context: `runAsNonRoot` and all capabilities dropped work. With `readOnlyRootFilesystem`, mount a writable
  volume on `/home/toolbox` and `/tmp`, which the tools and bats write to.
