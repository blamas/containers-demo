# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183

FROM docker.io/library/golang:1.27.5-alpine3.24@sha256:73ccbb50bd7aee45389a12248d61e76f144a841429551fd6208201b535b09868 AS builder
ARG WHOAMI_VERSION
# Modules come through the default proxy and checksum DB (GOSUMDB is left on); the toolchain never self-downloads
ENV CGO_ENABLED=0 \
    GOFLAGS=-trimpath \
    GOTOOLCHAIN=local
RUN go install github.com/traefik/whoami@v${WHOAMI_VERSION}

FROM docker.io/library/alpine:3.25.1@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e

ENV WHOAMI_PORT_NUMBER=8080

RUN \
    addgroup -g 65532 -S whoami \
    && adduser -u 65532 -G whoami -S -D -H -h /nonexistent -s /sbin/nologin whoami \
    && find / -xdev -type f -perm /6000 -exec chmod a-s {} +

COPY --from=builder /go/bin/whoami /usr/local/bin/whoami

USER 65532:65532
EXPOSE 8080

ENTRYPOINT ["whoami"]
