# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183

FROM docker.io/library/python:3.15.2-alpine@sha256:0f9552bb28711333da16915ec146f5e6bb44a7fdac9ced15dc17c2e0206346dd AS test
WORKDIR /src
COPY api/ api/
COPY tests/ tests/
# the runtime stage copies from here, so a failing test fails the build
RUN \
    python -B -m unittest discover -s tests \
    && python -m compileall -q -d /app api

FROM docker.io/library/python:3.15.2-alpine@sha256:0f9552bb28711333da16915ec146f5e6bb44a7fdac9ced15dc17c2e0206346dd

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

RUN \
    rm -rf /usr/local/bin/pip* /usr/local/lib/python3*/site-packages/pip* \
    && find / -xdev -type f -perm /6000 -exec chmod a-s {} +

COPY --from=test /src/api/ /app/

WORKDIR /app
USER 65534:65534
EXPOSE 8080

ENTRYPOINT ["python", "-m", "server"]
