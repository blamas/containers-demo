#!/bin/sh
# Downloads age into $1/bin. The archive is checked against the SHA-256 GitHub
# publishes as the digest of that release asset (the release ships no checksum
# list), and the build stops on a mismatch or a missing digest.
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

log "age ${AGE_VERSION}"
asset=age-v${AGE_VERSION}-linux-amd64.tar.gz
github_api "repos/FiloSottile/age/releases/tags/v${AGE_VERSION}" age.json
get "$(release FiloSottile/age "v$AGE_VERSION" "$asset")" "$asset"
verify "$asset" "$(jq -r --arg n "$asset" '.assets[] | select(.name == $n) | .digest // empty | sub("^sha256:"; "")' age.json)"
tar -xzf "$asset" age/age age/age-keygen
install -m 0755 age/age age/age-keygen "$out/"
