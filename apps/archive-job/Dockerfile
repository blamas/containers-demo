# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183

FROM docker.io/library/debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS tools
ARG AGE_VERSION
RUN \
    apt-get -qq update \
    && apt-get -qq install -y --no-install-recommends --no-install-suggests \
        ca-certificates \
        curl \
        jq
COPY scripts/fetch-tools.sh /fetch-tools.sh
RUN --mount=type=secret,id=github_token,required=false sh /fetch-tools.sh /out

FROM docker.io/library/alpine:3.25@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e

RUN \
    apk add --no-cache tini \
    && find / -xdev -type f -perm /6000 -exec chmod a-s {} + \
    && addgroup -g 65532 -S archive \
    && adduser -u 65532 -G archive -S -H -D -s /sbin/nologin archive \
    && install -d -o 65532 -g 65532 -m 0755 /data/source /data/archives /metrics

COPY --from=tools /out/bin/ /usr/local/bin/
COPY --chmod=0555 scripts/archive-job.sh /usr/local/bin/archive-job

USER 65532:65532
WORKDIR /tmp

ENTRYPOINT ["/sbin/tini", "--"]
CMD ["/usr/local/bin/archive-job"]
