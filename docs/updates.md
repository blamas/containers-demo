# Updates

Renovate is the only way a version changes: it opens a pull request for every pin, and CI decides whether it is safe.

## What Renovate updates

- Every variable in an image's `docker-bake.hcl` annotated with `// renovate: datasource=... depName=...`: upstream
  releases, npm packages, base and builder images.
- Base and builder image digests in Dockerfiles.
- GitHub Actions, pinned to commit SHAs.
- Go modules of the test helpers.
- mise tools in `.mise.toml` and their `mise.lock` entries. A self-hosted Renovate needs `mise` in its global
  `allowedUnsafeExecutions` to refresh the lock.

The rules live in [`.renovate/`](../.renovate), one concern per file, extended by
[`.renovaterc.json5`](../.renovaterc.json5) in a fixed order: later rules win.

## Auto-merge

Minor, patch and digest updates auto-merge once CI passes and the release is at least three days old, which keeps a
pulled release from reaching an image. Docker updates without a release date (image digests, or Docker Hub tag lists
that hide dates from anonymous requests) skip the wait instead of waiting forever. Majors wait for a review, and so do
the dependencies listed in [`.renovate/autoMerge.json5`](../.renovate/autoMerge.json5) with the reason they are
excluded.

Renovate merges itself (`platformAutomerge: false`): the repository has no branch protection, so Renovate checks the
pull request's status before merging. A merged app update then goes through the normal [release](ci.md#releases).

A merge rebases no other branch (`rebaseWhen: "conflicted"`). Each merge starts a new Renovate run, which merges the next
pull request whose checks are green. Rebasing every branch left behind `main` would restart its CI, and nothing calls
Renovate back when CI ends, so the queue would drain one pull request per scheduled run. The tradeoff: a pull request
merges on checks that ran against an older `main`, and the release build on `main` is the first to test the combination.

## Labels and commits

Update pull requests carry a `type/*` label (major, minor, patch, digest), a `renovate/*` label for the kind of
dependency, and an `app/<name>` label when they touch an image. Commit messages follow the same scheme: `feat` for
minor and major, `fix` for patch, `chore` for digests, `ci` for actions, scoped by app, `github-action`, `go` or `mise`.
The Dockerfile syntax image (`docker/dockerfile`) is the same in every app, so its updates share one pull request scoped
`apps`.

Labels are declared in [`.github/labels.yaml`](../.github/labels.yaml) and synced on merge; label-sync deletes any label
missing there. `hold` is informational: nothing reads it, so it does not stop an auto-merge.
