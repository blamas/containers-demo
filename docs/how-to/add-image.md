# Add an image

Add a new image under `apps/` so pull requests test it and `main` publishes it.

## Prerequisites

Tools from `.mise.toml` (`mise install`) and a local Docker with `buildx`.

## Steps

1. Create `apps/<name>/` with:
   - a `Dockerfile` that pins its base image by digest and runs as a numeric non-root user;
   - a `docker-bake.hcl` declaring `APP`, `VERSION` and `SOURCE`, with every version on a variable preceded by a
     `// renovate: datasource=... depName=...` annotation (copy the layout of an existing app);
   - a `container_test.go` using the helpers in [`tests/helpers.go`](../../tests/helpers.go);
   - a `.dockerignore` that excludes everything but what the `Dockerfile` copies;
   - a `README.md` listing what the image contains and what its runtime must provide.
2. Add an `app/<name>` label to [`.github/labels.yaml`](../../.github/labels.yaml) and a matching entry to
   [`.github/labeler.yaml`](../../.github/labeler.yaml).
3. Add the image to the table in the root [`README.md`](../../README.md) with one generic line.
4. Build and test it locally: [build an image locally](build-locally.md).
5. Open a pull request.

## Verify

The pull request's `Build <name>` check passes. After the merge, the `Release` run on `main` pushes
`ghcr.io/blamas/containers-demo/<name>:<version>` and `:rolling`.

## Rollback

Revert the merge commit. The published tags stay in GHCR; delete the package versions by hand if they must go.
