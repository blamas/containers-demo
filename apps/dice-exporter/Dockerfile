# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183

FROM docker.io/library/python:3.15.2-slim-trixie@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.12@sha256:9a080616fc96583cc7014041433121eec66b0e00d255a25b4d9ba81397716fbb /uv /usr/local/bin/uv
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

FROM docker.io/library/python:3.15.2-slim-trixie@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e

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
