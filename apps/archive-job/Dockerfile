# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e

FROM docker.io/library/debian:trixie-slim@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2 AS tools
ARG AGE_VERSION
RUN \
    apt-get -qq update \
    && apt-get -qq install -y --no-install-recommends --no-install-suggests \
        ca-certificates \
        curl \
        jq
COPY scripts/fetch-tools.sh /fetch-tools.sh
RUN --mount=type=secret,id=github_token,required=false sh /fetch-tools.sh /out

FROM docker.io/library/alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf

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
