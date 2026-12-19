# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183

FROM docker.io/library/node:26.15.1-slim@sha256:93330489917cc57bb5e8a42bed374e39b892d93bb7b8389b61e2a139f434016c AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend/ ./
RUN npm run check && npm test && npm run build

FROM docker.io/library/python:3.15.3-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b AS backend
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY backend/ backend/
# The runtime stage copies from here, so a failing test fails the build
RUN python -m unittest discover -s backend/tests && rm -rf backend/tests

FROM docker.io/library/python:3.15.3-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    STATIC_DIR=/app/frontend \
    NOTES_DIR=/data

COPY --from=backend /app/backend/ /app/backend/
COPY --from=frontend /build/dist/ /app/frontend/

RUN \
    python -m pip uninstall -y pip \
    && python -m compileall -q --invalidation-mode unchecked-hash /app/backend \
    && install -d -m 0755 -o 65534 -g 65534 /data \
    && find / -xdev -type f -perm /6000 -exec chmod a-s {} +

USER 65534:65534
WORKDIR /app/backend
EXPOSE 8080

ENTRYPOINT ["python", "/app/backend/server.py"]
