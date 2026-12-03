# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183

FROM docker.io/library/debian:trixie-slim@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2 AS tools
ARG BUN_VERSION
ARG GH_VERSION
ARG JUST_VERSION
ARG KUBECTL_VERSION
ARG MISE_VERSION
ARG YQ_VERSION
RUN \
    apt-get -qq update \
    && apt-get -qq install -y --no-install-recommends --no-install-suggests \
        ca-certificates \
        curl \
        jq \
        unzip
COPY scripts/fetch-tools.sh /fetch-tools.sh
RUN --mount=type=secret,id=github_token,required=false sh /fetch-tools.sh /out

FROM docker.io/library/debian:trixie-slim@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2 AS bats
ARG BATS_VERSION
RUN \
    apt-get -qq update \
    && apt-get -qq install -y --no-install-recommends --no-install-suggests \
        ca-certificates \
        git
# bats-core publishes no checksum for its tag: stop if the tag no longer names the pinned commit
RUN \
    tag="${BATS_VERSION%@*}" \
    && commit="${BATS_VERSION#*@}" \
    && git clone -q --depth 1 --branch "$tag" https://github.com/bats-core/bats-core /src \
    && test "$(git -C /src rev-parse HEAD)" = "$commit" \
    && /src/install.sh /out

FROM docker.io/library/debian:trixie-slim@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2

ENV HOME=/home/toolbox \
    GH_NO_UPDATE_NOTIFIER=1 \
    GH_TELEMETRY=false \
    DO_NOT_TRACK=1 \
    MISE_DISABLE_UPDATE_WARNING=1

RUN \
    apt-get -qq update \
    && apt-get -qq install -y --no-install-recommends --no-install-suggests \
        bash \
        ca-certificates \
        git \
        jq \
        less \
        tini \
    && rm -rf /var/lib/apt/lists/* \
    && find / -xdev -type f -perm /6000 -exec chmod a-s {} + \
    && groupadd --gid 1000 toolbox \
    && useradd --uid 1000 --gid 1000 --create-home --home-dir /home/toolbox --shell /bin/bash toolbox

COPY --from=tools /out/bin/ /usr/local/bin/
COPY --from=bats /out/ /usr/local/

USER 1000:1000
WORKDIR /home/toolbox

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["bash"]
