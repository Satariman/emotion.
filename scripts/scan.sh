#!/usr/bin/env bash
# Run from the repository root against a clean committed source tree.
set -euo pipefail
out="${1:-artifacts}"
mkdir -p "$out"
out=$(cd "$out" && pwd)
scratch=$(mktemp -d "$out/.scan.XXXXXX")
trap 'rm -rf "$scratch"' EXIT
mkdir "$scratch/source"
git archive HEAD -- . ':!evidence' | tar -xf - -C "$scratch/source"
semgrep=semgrep/semgrep@sha256:b94b53d02fd4a022f9eac4e2af1380f5c3c4c21400e79d3336bdff1d1db5e796
leaks=ghcr.io/gitleaks/gitleaks@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f
trivy=aquasec/trivy@sha256:62b1e65e8869bc4b4c6aa4fa2b21595256c7c2f6018a9d9ad61caf87187c1969
docker run --rm --network none -v "$scratch/source:/src:ro" "$semgrep" semgrep scan \
  --metrics=off --disable-version-check --config /src/security/semgrep.yml --json /src/src > "$out/sast.json"
docker run --rm --network none --user "$(id -u):$(id -g)" -v "$scratch/source:/src:ro" -v "$out:/reports" "$leaks" dir /src --config /src/security/gitleaks.toml \
  --redact=100 --exit-code 0 --report-format json --report-path /reports/secrets.json
# Git history is intentionally a separate scope from candidate contents.
docker run --rm --network none --user "$(id -u):$(id -g)" -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/repo \
  -v "$PWD:/repo:ro" -v "$out:/reports" "$leaks" git /repo --log-opts=HEAD --config /repo/security/gitleaks.toml \
  --redact=100 --exit-code 0 --report-format json --report-path /reports/secrets-history.json
# Keep commit IDs and detector fingerprints, omit contributor personal metadata.
python3 - "$out/secrets-history.json" <<'PYTHON'
import json
import sys
from pathlib import Path
p = Path(sys.argv[1])
rows = json.loads(p.read_bytes())
for row in rows:
    for key in ("Author", "Email", "Message"):
        row.pop(key, None)
p.write_text(json.dumps(rows, indent=2) + "\n")
PYTHON
docker build --target build -t campusdesk:ek3-sdk .
docker run --rm campusdesk:ek3-sdk dotnet list src/Helpdesk.Api package --vulnerable --include-transitive \
  --format json > "$out/sca.json"
docker image save campusdesk:ek3 -o "$scratch/image.tar"
scan_image() {
  docker run --rm -v "$scratch/image.tar:/image.tar:ro" -v campusdesk-trivy:/root/.cache/trivy "$trivy" \
    image --no-progress --input /image.tar "$@"
}
scan_image --scanners vuln --format json > "$out/image.json"
scan_image --format cyclonedx > "$out/sbom.cdx.json"
docker run --rm -v campusdesk-trivy:/root/.cache/trivy "$trivy" version --format json > "$out/trivy-version.json"
docker image inspect campusdesk:ek3 --format '{{.Id}} {{.Os}}/{{.Architecture}} user={{.Config.User}}' > "$out/image-id.txt"
