#!/bin/sh
# Downloads every pinned CLI into $1/bin. Each file is checked against the
# SHA-256 its upstream publishes for that release (a checksum list, a per-file
# checksum, or GitHub's asset digest when the release ships no list), and the
# build stops on the first mismatch.
set -eu

out=$1/bin
mkdir -p "$out"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"

readonly GITHUB_TOKEN_FILE=/run/secrets/github_token

log() { printf 'fetch-tools: %s\n' "$*" >&2; }
get() { curl -fsSL --proto '=https' --proto-redir '=https' --retry 3 -o "$2" "$1"; }
# The API is rate limited per IP for anonymous calls; a build secret lifts that.
github_api() {
    if [ -s "$GITHUB_TOKEN_FILE" ]; then
        log "GitHub API: authenticated"
        printf 'Authorization: Bearer %s\n' "$(cat "$GITHUB_TOKEN_FILE")" |
            curl -fsSL --proto '=https' --proto-redir '=https' --retry 3 -H @- -o "$2" "https://api.github.com/$1"
    else
        log "GitHub API: anonymous"
        get "https://api.github.com/$1" "$2"
    fi
}
release() { printf 'https://github.com/%s/releases/download/%s/%s' "$1" "$2" "$3"; }
verify() {
    [ -n "$2" ] || { log "no checksum published for $1"; exit 1; }
    printf '%s  %s\n' "$2" "$1" | sha256sum -c --quiet -
}
listed() { awk -v n="$2" '{ f = $2; sub(/^[*.]\//, "", f); sub(/^\*/, "", f) } f == n { print $1; exit }' "$1"; }

log "gh ${GH_VERSION}"
asset=gh_${GH_VERSION}_linux_amd64.tar.gz
get "$(release cli/cli "v$GH_VERSION" "gh_${GH_VERSION}_checksums.txt")" gh.sums
get "$(release cli/cli "v$GH_VERSION" "$asset")" "$asset"
verify "$asset" "$(listed gh.sums "$asset")"
tar -xzf "$asset" --strip-components=2 "gh_${GH_VERSION}_linux_amd64/bin/gh"
install -m 0755 gh "$out/gh"

log "kubectl ${KUBECTL_VERSION}"
get "https://dl.k8s.io/release/v$KUBECTL_VERSION/bin/linux/amd64/kubectl" kubectl
get "https://dl.k8s.io/release/v$KUBECTL_VERSION/bin/linux/amd64/kubectl.sha256" kubectl.sha256
verify kubectl "$(cat kubectl.sha256)"
install -m 0755 kubectl "$out/kubectl"

log "yq ${YQ_VERSION}"
get "$(release mikefarah/yq "v$YQ_VERSION" checksums_hashes_order)" yq.order
get "$(release mikefarah/yq "v$YQ_VERSION" checksums)" yq.sums
get "$(release mikefarah/yq "v$YQ_VERSION" yq_linux_amd64)" yq_linux_amd64
column=$(($(grep -nx 'SHA-256' yq.order | cut -d: -f1) + 1))
verify yq_linux_amd64 "$(awk -v c="$column" '$1 == "yq_linux_amd64" { print $c; exit }' yq.sums)"
install -m 0755 yq_linux_amd64 "$out/yq"

log "just ${JUST_VERSION}"
asset=just-${JUST_VERSION}-x86_64-unknown-linux-musl.tar.gz
github_api "repos/casey/just/releases/tags/$JUST_VERSION" just.json
get "$(release casey/just "$JUST_VERSION" "$asset")" "$asset"
verify "$asset" "$(jq -r --arg n "$asset" '.assets[] | select(.name == $n) | .digest // empty | sub("^sha256:"; "")' just.json)"
tar -xzf "$asset" just
install -m 0755 just "$out/just"

log "mise ${MISE_VERSION}"
asset=mise-v${MISE_VERSION}-linux-x64-musl.tar.gz
get "$(release jdx/mise "v$MISE_VERSION" SHASUMS256.txt)" mise.sums
get "$(release jdx/mise "v$MISE_VERSION" "$asset")" "$asset"
verify "$asset" "$(listed mise.sums "$asset")"
tar -xzf "$asset" mise/bin/mise
install -m 0755 mise/bin/mise "$out/mise"

log "bun ${BUN_VERSION}"
asset=bun-linux-x64.zip
get "$(release oven-sh/bun "bun-v$BUN_VERSION" SHASUMS256.txt)" bun.sums
get "$(release oven-sh/bun "bun-v$BUN_VERSION" "$asset")" "$asset"
verify "$asset" "$(listed bun.sums "$asset")"
unzip -q "$asset" bun-linux-x64/bun
install -m 0755 bun-linux-x64/bun "$out/bun"
