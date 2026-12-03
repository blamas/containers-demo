#!/bin/sh
# Packs SOURCE_DIR into a dated archive encrypted to an age recipient, keeps the
# newest KEEP archives and writes a Prometheus textfile. Exit 2: bad input;
# exit 1: the run failed, and the textfile records when.
set -eu
umask 077

log() { printf 'archive-job: %s\n' "$*" >&2; }
die() { log "$*"; exit 2; }

source_dir=${SOURCE_DIR:-/data/source}
archive_dir=${ARCHIVE_DIR:-/data/archives}
metrics_dir=${METRICS_DIR:-/metrics}
prefix=${ARCHIVE_PREFIX:-archive}
keep=${KEEP:-7}
recipient=${AGE_RECIPIENT:-}

[ -n "$recipient" ] || die "AGE_RECIPIENT is required"
case $recipient in
    age1*) ;;
    *) die "AGE_RECIPIENT must be an age public key (age1...)" ;;
esac
case $prefix in
    '' | *[!A-Za-z0-9._-]*) die "ARCHIVE_PREFIX may only hold letters, digits, '.', '_' and '-'" ;;
esac
case $keep in
    '' | *[!0-9]*) die "KEEP must be a positive integer, got '$keep'" ;;
esac
[ "$keep" -ge 1 ] || die "KEEP must be a positive integer, got '$keep'"
[ -d "$source_dir" ] || die "SOURCE_DIR $source_dir is not a directory"
[ -d "$archive_dir" ] && [ -w "$archive_dir" ] || die "ARCHIVE_DIR $archive_dir is not a writable directory"
[ -d "$metrics_dir" ] && [ -w "$metrics_dir" ] || die "METRICS_DIR $metrics_dir is not a writable directory"

metrics=$metrics_dir/archive_job.prom
tmp_metrics=$metrics_dir/.archive_job.prom.$$
tmp_archive=$archive_dir/.$prefix.tmp.$$
tar_failed=$archive_dir/.$prefix.tar-failed.$$

publish_metrics() {
    chmod 0644 "$tmp_metrics"
    mv "$tmp_metrics" "$metrics"
}

write_failure_metrics() {
    {
        [ -f "$metrics" ] && grep -v 'archive_job_last_failure' "$metrics" || true
        printf '# HELP archive_job_last_failure_timestamp_seconds Unix time of the last failed run.\n'
        printf '# TYPE archive_job_last_failure_timestamp_seconds gauge\n'
        printf 'archive_job_last_failure_timestamp_seconds %s\n' "$(date -u +%s)"
    } >"$tmp_metrics" && publish_metrics
}

write_success_metrics() {
    {
        printf '# HELP archive_job_last_success_timestamp_seconds Unix time of the last successful run.\n'
        printf '# TYPE archive_job_last_success_timestamp_seconds gauge\n'
        printf 'archive_job_last_success_timestamp_seconds %s\n' "$1"
        printf '# HELP archive_job_archive_bytes Size of the archive written by the last successful run.\n'
        printf '# TYPE archive_job_archive_bytes gauge\n'
        printf 'archive_job_archive_bytes %s\n' "$2"
        printf '# HELP archive_job_source_files Regular files packed by the last successful run.\n'
        printf '# TYPE archive_job_source_files gauge\n'
        printf 'archive_job_source_files %s\n' "$3"
        printf '# HELP archive_job_archives_kept Archives left in ARCHIVE_DIR after pruning.\n'
        printf '# TYPE archive_job_archives_kept gauge\n'
        printf 'archive_job_archives_kept %s\n' "$4"
        [ -f "$metrics" ] && grep 'archive_job_last_failure' "$metrics" || true
    } >"$tmp_metrics" && publish_metrics
}

finish() {
    code=$?
    trap - EXIT
    rm -f "$tmp_archive" "$tar_failed"
    if [ "$code" -ne 0 ]; then
        log "failed with exit code $code"
        write_failure_metrics || log "could not write $metrics"
    fi
    rm -f "$tmp_metrics"
    exit "$code"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

files=$(($(find "$source_dir" -type f | wc -l)))
[ "$files" -gt 0 ] || { log "SOURCE_DIR $source_dir holds no files"; exit 1; }

stamp=$(date -u +%Y%m%dT%H%M%SZ)
archive=$archive_dir/$prefix-$stamp.tar.gz.age
log "packing $files files into $archive"

# a pipeline only reports its last command, so tar leaves a marker when it fails
{ tar -C "$source_dir" -czf - . || : >"$tar_failed"; } | age -r "$recipient" -o "$tmp_archive"
[ ! -e "$tar_failed" ] || { log "tar failed"; exit 1; }
mv "$tmp_archive" "$archive"
bytes=$(($(wc -c <"$archive")))

count=0
for f in "$archive_dir/$prefix"-????????T??????Z.tar.gz.age; do
    [ -e "$f" ] && count=$((count + 1))
done
excess=$((count - keep))
for f in "$archive_dir/$prefix"-????????T??????Z.tar.gz.age; do
    [ "$excess" -gt 0 ] || break
    log "pruning $f"
    rm -f "$f"
    excess=$((excess - 1))
done
kept=$((count > keep ? keep : count))

write_success_metrics "$(date -u +%s)" "$bytes" "$files" "$kept"
log "done: $archive ($bytes bytes), $kept archives kept"
