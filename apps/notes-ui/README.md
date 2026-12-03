# notes-ui

Demo notes app: a stdlib Python backend that keeps notes in a JSON file and serves the Svelte frontend it ships with.
First-party: the source lives here, in [`backend/`](backend) and [`frontend/`](frontend).

## Contents

| Path            | Notes                                                                                                            |
| --------------- | ---------------------------------------------------------------------------------------------------------------- |
| `/app/backend`  | Python backend, bytecode precompiled at build, root-owned and read-only to the runtime user. No dependencies     |
| `/app/frontend` | Static assets built from `frontend/` with the committed lockfile (`npm ci --ignore-scripts`); no Node at runtime |
| `/data`         | The notes, in `notes.json` (`NOTES_DIR`), see [Runtime requirements](#runtime-requirements)                      |
| `python`        | Python from the pinned base image, `pip` removed                                                                 |

The image runs as `65534:65534` (`nobody`), has no setuid or setgid binaries, listens on port 8080, and its entrypoint is
`python /app/backend/server.py` (it handles `SIGTERM` itself, so no init is needed).

## Routes

One process, port 8080 (`PORT`).

| Path                     | Serves                                                                                    |
| ------------------------ | ----------------------------------------------------------------------------------------- |
| `/`, other static paths  | The built frontend; paths with a `.` or `..` segment, a NUL or a backslash get `400`      |
| `GET /api/notes`         | Every note as JSON                                                                        |
| `POST /api/notes`        | `{title, body}` validated and trimmed: `201` with the note, `400`, `409` when full, `413` |
| `DELETE /api/notes/<id>` | `204`, or `404` for an unknown id                                                         |
| `GET /api/healthz`       | Probe                                                                                     |

Requests are limited to 8 KiB. The frontend calls relative URLs, so it works behind a path prefix.

## Build

The backend unit tests, the frontend type check and the frontend tests run during the build: the runtime stage copies from
the stages that ran them, so a failure fails the build. Run them locally with `python -m unittest discover -s tests` in
`backend/` and `npm ci && npm run check && npm test` in `frontend/`.

## Updates

Base images and npm dependencies are tracked by Renovate; the default minor, patch and digest auto-merge applies, since
the build tests the result and the frontend is bundled at build time. Majors wait for a review. `VERSION` in
[`docker-bake.hcl`](docker-bake.hcl) is the image's own semver, bumped by hand when the backend or frontend changes in a
way consumers should notice: there is no upstream to follow. A bump of a base image or dependency republishes the same
tag with a new digest, so pin `tag@sha256`.

## Runtime requirements

What the image cannot set for itself, so the pod that runs it must provide:

- Optional environment: `HOST` (bind address, default all interfaces), `PORT` (default 8080), `STATIC_DIR` (default
  `/app/frontend`) and `NOTES_DIR` (default `/data`). The server exits with status 2 when `PORT` is invalid.
- `/data`: a writable volume for the notes. Without one they live in the container and are lost on restart. The
  directory is owned by `65534:65534`; a volume mounted over it needs `fsGroup: 65534` (or matching ownership).
- Runs with `readOnlyRootFilesystem`, all capabilities dropped and `runAsNonRoot`; use `runAsUser` and `runAsGroup`
  `65534`. The server writes nothing outside `/data`, so no `/tmp` is needed.
- `GET /api/healthz` answers 200: use it as the liveness and readiness probe on port 8080.
- No authentication: keep it reachable only through a proxy that provides it.
