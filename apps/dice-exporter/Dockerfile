# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183

FROM docker.io/library/python:3.15.3-slim-trixie@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 /uv /usr/local/bin/uv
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

FROM docker.io/library/python:3.15.3-slim-trixie@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d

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
