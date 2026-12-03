# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183

FROM docker.io/library/golang:1.27.4-alpine3.24@sha256:70bd7ddea8b6cbe5d6943cde279d6b67feb10cc924fb9100d1d8757c1575b280 AS builder
ARG WHOAMI_VERSION
# Modules come through the default proxy and checksum DB (GOSUMDB is left on); the toolchain never self-downloads
ENV CGO_ENABLED=0 \
    GOFLAGS=-trimpath \
    GOTOOLCHAIN=local
RUN go install github.com/traefik/whoami@v${WHOAMI_VERSION}

FROM docker.io/library/alpine:3.24.4@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf

ENV WHOAMI_PORT_NUMBER=8080

RUN \
    addgroup -g 65532 -S whoami \
    && adduser -u 65532 -G whoami -S -D -H -h /nonexistent -s /sbin/nologin whoami \
    && find / -xdev -type f -perm /6000 -exec chmod a-s {} +

COPY --from=builder /go/bin/whoami /usr/local/bin/whoami

USER 65532:65532
EXPOSE 8080

ENTRYPOINT ["whoami"]
