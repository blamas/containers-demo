# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183

FROM docker.io/library/python:3.15.3-alpine@sha256:f45f653bdb4fe612ace86462b88f185fbcd54d2a000bff80be87fc09e1605732 AS test
WORKDIR /src
COPY api/ api/
COPY tests/ tests/
# the runtime stage copies from here, so a failing test fails the build
RUN \
    python -B -m unittest discover -s tests \
    && python -m compileall -q -d /app api

FROM docker.io/library/python:3.15.3-alpine@sha256:f45f653bdb4fe612ace86462b88f185fbcd54d2a000bff80be87fc09e1605732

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
