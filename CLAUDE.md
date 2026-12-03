# CLAUDE.md

Priority: user instruction > this file > your defaults. Do not create nested `CLAUDE.md` files.

## What You're Working In

Demo of a container image pipeline. Each fake image lives in `apps/<name>/`, is built on GitHub-hosted runners and
published to `ghcr.io/blamas/containers-demo/<name>`, `linux/amd64` only. Use `just` for every command.

## Hard Rules

- Touch only task-relevant files.
- Never `git commit`, `git push` or open a PR unless asked.
- Never invent names or versions, and never leave `TODO`/`...` placeholders.
- Always run validation on changed files, or explicitly state why you couldn't.
- Pin everything: base images by digest, release downloads by version with the upstream checksum verified in the build,
  actions by commit SHA with the version as a comment, tools in `.mise.toml`.
- No self-updating tools inside images.
- Third-party code is built unmodified: no local patches. Fixes go upstream.
- Never commit credentials, tokens or private keys; images never contain secrets.

## Repo Map

```text
apps/<name>/Dockerfile           # image build
apps/<name>/docker-bake.hcl      # APP, VERSION, SOURCE and every pinned version, each with a // renovate: annotation
apps/<name>/container_test.go    # testcontainers tests run against the built image
apps/<name>/README.md            # image reference: contents, runtime requirements
apps/<name>/{defaults,scripts}/  # files copied into the image
tests/helpers.go                 # shared testcontainers-go helpers
.github/workflows/               # pull-request, release, app-builder, retry-release, vulnerability-scan, labels, gitleaks
.github/actions/                 # app-options, app-versions, app-tests composite actions
.renovate/*.json5                # Renovate presets, extended by .renovaterc.json5
.justfile                        # command runner: `just --list`
.lefthook.yaml                   # format and lint jobs: git hook, `just fmt`, `just lint`
.mise.toml / mise.lock           # tool pins
docs/                            # explanation docs; docs/how-to/ for tasks
```

**Edit carefully** (control files): `.github/workflows/app-builder.yaml`, `.github/workflows/release.yaml`,
`.github/actions/**`, `.renovaterc.json5`.

## Conventions

### Images

- One image per `apps/<name>/`; it runs as a numeric non-root user and carries no setuid or setgid binaries.
- Every download in a build is pinned in `docker-bake.hcl` and checked against the checksum its upstream publishes; the
  build fails on a mismatch.
- `VERSION` tracks the image's main upstream; other tools bump the image without changing its tag, so consumers pin
  `tag@sha256`.
- An image whose runtime needs something it cannot set itself (volumes, read-only config, secrets) lists it in its
  `README.md`.

### Tests

- Tests use `testify/require`, take `t *testing.T` first, and only assert against the image under test. `TEST_IMAGE`
  overrides the image.
- Add a capability to `tests/helpers.go` instead of hand-rolling container lifecycle code in an app test.

### Labels

Every app needs an `app/<name>` label in `.github/labels.yaml` and `.github/labeler.yaml`; label-sync deletes labels
missing from `labels.yaml`.

### Renovate

- Annotations: `// renovate: datasource=<ds> depName=<name> [versioning=<v>]` on the line before the variable in
  `docker-bake.hcl`.
- Presets live in `.renovate/`, one concern per file; rule order matters (later rules win), so keep the `extends` order.
- Dependencies that must never auto-merge are listed in `.renovate/autoMerge.json5` with the reason; keep the reason
  when adding one.

### GitHub Actions

Pin `uses:` to immutable SHAs, least-privilege `permissions`, every `${{ }}` passed to `run:` through `env`. Jobs run
on GitHub-hosted `ubuntu-24.04` runners, never on self-hosted ones: pull requests from forks run here.

## Commands

| Task                                   | Command                   |
| -------------------------------------- | ------------------------- |
| Format and lint (whole repo)           | `just fmt`                |
| Lint, fail on formatter changes        | `just lint`               |
| Build an app and run its tests locally | `just local-build <app>`  |
| Release an app from `main` through CI  | `just remote-build <app>` |
| Every recipe                           | `just --list`             |

## Validation

Run these locally on every change. If a command can't run (missing binary, auth, Docker), say so explicitly.

```sh
just fmt
CGO_ENABLED=0 go test -run='^$' ./...
go vet ./...
```

`just fmt` runs the `pre-commit` jobs of `.lefthook.yaml` on the whole repo: gofmt, oxfmt (YAML, Markdown, JSON,
JSON5), `just --fmt`, `mise fmt`, then shellcheck, droast, actionlint, zizmor and gitleaks (staged changes only). The
same jobs run on staged files as a git hook (installed by `mise install`).

| Change type        | Extra checks                                                                    |
| ------------------ | ------------------------------------------------------------------------------- |
| Image              | `just local-build <app>`; CI builds and tests it on amd64                       |
| Workflow or action | `actionlint`, `zizmor --offline .github`                                        |
| Renovate preset    | `npx --yes --package renovate@latest renovate-config-validator --strict <file>` |

## Documentation

Docs follow Diátaxis. One type per file; the root `README.md` is the only exception (landing page and index).

| Type        | Location                | Contains                                                                                 |
| ----------- | ----------------------- | ---------------------------------------------------------------------------------------- |
| Explanation | `docs/<domain>.md`      | Why it's built this way, how the pieces fit, tradeoffs. No step-by-step commands.        |
| Reference   | `apps/<name>/README.md` | What the image contains, what its runtime must provide, quirks. Lives next to the image. |
| How-to      | `docs/how-to/<task>.md` | One steady-state task: prerequisites, steps, how to verify, rollback.                    |
| Tutorial    | none                    | Ruled out by the no-from-scratch rule.                                                   |

Rules:

1. Don't hard-code versions in prose; link to the `docker-bake.hcl` or `.mise.toml` that pins them.
2. Each fact has one source; other docs link to it. Rules in this file aren't repeated in `docs/`: the explanation doc
   gives the why and links here.
3. Links are relative, diagrams are Mermaid. Local-only paths (`.claude/`) are exempt.
4. The root `README.md` describes the repository, never one image's contents: those go in `apps/<name>/README.md`.

## Response Format

Non-trivial tasks: **Summary**, **Files Changed**, **Risks**, **Validation Run** (commands + outcomes), **Not Run**
(skipped + why), **Assumptions**, **Rollback**, **Next Steps** (only if useful).

Trivial tasks: concise, flag only relevant risks or validation gaps.
