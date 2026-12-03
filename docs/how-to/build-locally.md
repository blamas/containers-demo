# Build an image locally

Build an app with the same bake file CI uses and run its container tests against the result.

## Prerequisites

- Tools from `.mise.toml` (`mise install`).
- A Docker daemon with `buildx` that can run `linux/amd64` images. On Apple silicon this goes through emulation: tools
  built on Bun can crash there, so `toolbox`'s Bun check only counts on an amd64 machine or in CI.

## Steps

```sh
just local-build <app>
```

The recipe copies `apps/<app>/` into `.cache/`, builds it without cache for `linux/amd64`, loads it into the local
daemon, and runs `go test` on the app's tests with `TEST_IMAGE` set to the built image.

## Verify

The recipe ends with `ok  github.com/blamas/containers-demo/apps/<app>`.

## Rollback

Nothing to roll back: the build only writes `.cache/` and a local image. Remove the image with `docker image rm` if
needed.
