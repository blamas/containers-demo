# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e

FROM docker.io/library/python:3.15.2-slim-trixie@sha256:65a65fc7b30b06cb6df4930fd4650697cb23f4c2698ab81fc87e4b031bc36928 AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.9@sha256:d3b601f0c7b118bc1753febf7c41cc80981df678445e0254284eecf84db79a7d /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON_PREFERENCE=only-system
WORKDIR /app
COPY pyproject.toml uv.lock ./
# Installs only what uv.lock pins, checking every file against the hashes recorded there; fails if the lock is stale
RUN uv sync --locked --no-dev
COPY exporter.py ./

FROM build AS test
COPY tests/ tests/
RUN \
    PYTHONPATH=/app .venv/bin/python -m unittest discover -s tests -v \
    && mkdir /passed

FROM docker.io/library/python:3.15.2-slim-trixie@sha256:65a65fc7b30b06cb6df4930fd4650697cb23f4c2698ab81fc87e4b031bc36928

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/app/.venv/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

# The bind mount makes this stage depend on the unit tests, so a failing test fails the image build
RUN --mount=type=bind,from=test,source=/passed,target=/passed \
    python -m pip uninstall --yes pip \
    && find / -xdev -type f -perm /6000 -exec chmod a-s {} + \
    && groupadd --gid 65532 exporter \
    && useradd --uid 65532 --gid 65532 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin exporter

COPY --from=build /app /app

USER 65532:65532
WORKDIR /app
EXPOSE 9108

ENTRYPOINT ["python", "/app/exporter.py"]
