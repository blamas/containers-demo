#!/usr/bin/env -S just --justfile

set quiet
set shell := ['bash', '-euo', 'pipefail', '-c']

[doc('Format and lint the whole repo')]
fmt:
    lefthook run pre-commit --all-files --no-stage-fixed

[doc('Lint the whole repo and fail if any formatter changes a file')]
lint:
    lefthook run pre-commit --all-files --no-stage-fixed --fail-on-changes

[doc('Build an app and run its tests locally')]
local-build app:
    mkdir -p "{{ justfile_dir() }}/.cache"
    rsync -aqIP --delete "{{ justfile_dir() }}/apps/{{ app }}/" "{{ justfile_dir() }}/.cache/"
    cd "{{ justfile_dir() }}/.cache" && docker buildx bake --no-cache --metadata-file docker-bake.json --set='*.output=type=docker' --set='*.platform=linux/amd64' --load
    TEST_IMAGE="$(jq -r '."image-local"."image.name" | sub("^docker.io/library/"; "")' "{{ justfile_dir() }}/.cache/docker-bake.json")" go test -count=1 -v "{{ justfile_dir() }}/apps/{{ app }}/..."

[doc('Release an app from main through CI')]
remote-build app:
    gh workflow run release.yaml -f app="{{ app }}"

[private]
default:
    just --list
