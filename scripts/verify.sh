#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
if [[ -n $(git status --porcelain --untracked-files=normal) ]]; then
  echo 'Commit the candidate or use a clean checkout before recording release evidence.' >&2
  exit 1
fi
mkdir -p artifacts
out=$(mktemp -d artifacts/run.XXXXXX)
echo "Release evidence: $out"
git rev-parse HEAD > "$out"/source-commit.txt
git rev-parse HEAD:src > "$out"/source-tree.txt
docker version --format '{{.Server.Version}}' > "$out"/docker-version.txt
docker build --progress plain -t campusdesk:ek3 . 2>&1 | tee "$out"/build.log
python3 tests/test_release.py 2>&1 | tee "$out"/tests.log
scripts/test-crash.sh 2>&1 | tee "$out"/crash.log
scripts/test-session.sh 2>&1 | tee "$out"/session.log
scripts/scan.sh "$out" 2>&1 | tee "$out"/scans.log
python3 tests/dast.py "$out"
python3 scripts/check-reports.py "$out" | tee "$out"/checks.log
