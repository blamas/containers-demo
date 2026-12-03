# Security

Images built this way run unattended next to credentials, so the build treats every input as something to pin and
verify, and the published images are scanned after the fact.

## Supply chain

- **Pinned inputs.** Base and builder images are pinned by digest, every downloaded tool by version in the image's
  `docker-bake.hcl`, every action by commit SHA. Nothing floats on `latest`.
- **Checksums.** Each download is checked against the checksum list or GitHub asset digest its upstream publishes, and
  the build stops on a mismatch or a missing checksum. The checksum comes from the same release as the binary, so it
  catches corruption and tampering in transit, not a compromised release.
- **HTTPS only.** Downloads refuse a redirect to plain HTTP.
- **No self-updaters.** Tools that update themselves are turned off, so an image only changes through a reviewed
  [update](updates.md).
- **No local patches.** Third-party code is built as its upstream ships it; fixes go upstream. A patch carried here
  would need re-reviewing on every bump.
- **Build isolation.** Pull request builds cannot write images or the build cache (see [CI](ci.md#pull-requests)).

## Image hardening

Images run as a numeric non-root user, which Kubernetes can enforce with `runAsNonRoot`, and carry no setuid or setgid
binaries. Container tests assert both, along with every tool the image claims to ship. What an image still needs from
its runtime (read-only config, secrets, separate homes) is listed in its own `README.md`.

## Vulnerability scan

[`vulnerability-scan.yaml`](../.github/workflows/vulnerability-scan.yaml) runs Grype weekly against each published
`rolling` image and keeps one `vulnerability` issue per app listing the fixable High and Critical findings, one row per
binary. The issue is commented when its findings change and closed when they are gone. Findings go to an issue rather than code
scanning because the pipeline was built for a private repository on the free plan, where code scanning is not
available.

An app whose `rolling` tag does not exist yet is skipped with a notice; one the workflow token cannot read is skipped
with a warning. The scan job only reads packages and the report job only writes issues, so the third-party scanner
never holds a token that can write anything.

Gitleaks scans every pull request that does not come from Renovate.
