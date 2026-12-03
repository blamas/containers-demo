# Release an image by hand

Rebuild and push an app from `main` without a code change, for example after a failed release that was not retried or
to pick up base image security fixes before Renovate does.

## Prerequisites

`gh` signed in with write access to `blamas/containers-demo`.

## Steps

```sh
just remote-build <app>
```

This dispatches the `Release` workflow on `main` for that one app. To rebuild every layer, dispatch it directly:
`gh workflow run release.yaml -f app=<app> -f no-cache=true`.

## Verify

```sh
gh run list --workflow release.yaml --limit 1
```

The run succeeds and its `Build <app>` job logs the pushed `ghcr.io/blamas/containers-demo/<app>` digest.

## Rollback

A release only moves `<version>` and `rolling`; consumers pinned by digest keep the previous image. To move the tags
back, revert the change on `main` and release again.
