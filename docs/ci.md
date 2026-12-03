# CI and releases

Every image is built and tested on GitHub-hosted runners, both when a pull request touches it and when it reaches
`main`. The same reusable workflow builds both, so what a pull request tests is what a release publishes.

```mermaid
flowchart LR
    pr["pull request"] --> changed["changed apps"]
    changed --> lint["lint"]
    changed --> build["app-builder<br/>build + tests"]
    main["push to main<br/>or manual run"] --> rchanged["changed apps"] --> rbuild["app-builder<br/>build + push"]
    rbuild --> ghcr[("ghcr.io/blamas/containers-demo/&lt;app&gt;<br/>&lt;version&gt;, rolling")]
    rbuild -->|failed| retry["retry-release<br/>once"]
```

## Pull requests

[`pull-request.yaml`](../.github/workflows/pull-request.yaml) lints the repo and builds every app the pull request
changes, then runs that app's `container_test.go` against the result. A change to a shared input (workflows, composite
actions, `tests/`, `go.mod`, `go.sum`, the mise pins) rebuilds every app, since any of them could break. The image is
loaded into the runner's Docker daemon as `:sandbox` and never pushed.

Pull request builds get a token that can only read packages: they pull the build cache but cannot write images or the
cache, so code in a pull request cannot reach what a release publishes.

## Releases

[`release.yaml`](../.github/workflows/release.yaml) runs on every push to `main` that changes an app, apart from its
tests and Markdown, and builds the apps that push changed. It pushes each one as `<version>` (from the image's
`VERSION`) and `rolling`, and refreshes the registry build cache. `VERSION` follows the image's main upstream, so a
bump of any other tool republishes the same tag with a new digest: consumers pin `tag@sha256`.

Releases of the same app queue instead of cancelling a running one. When several wait, GitHub keeps only the newest
pending run, which builds the newest commit.

[`retry-release.yaml`](../.github/workflows/retry-release.yaml) re-runs the failed jobs of a push-triggered release once,
since most failures are a runner or network hiccup. It skips the retry when `main` has moved on, because the retry would
rebuild an older commit, and says which app to release by hand instead. Manual releases are not retried.

## Runners and tokens

Jobs run on GitHub-hosted `ubuntu-24.04` runners: a fresh virtual machine per job, so a pull request from a fork runs
nowhere but there. The repository holds no secrets; each job has only its own `GITHUB_TOKEN`, read-only for pull requests
from forks. The build passes that token to `toolbox`'s `fetch-tools.sh` as a BuildKit secret, only to authenticate
GitHub API lookups, so it never lands in an image layer.

Every workflow starts from read-only `contents` and grants each job only what it needs; values from events and inputs
reach shell steps through `env`, never inlined.
