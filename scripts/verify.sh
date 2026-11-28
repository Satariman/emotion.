#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
if [[ -n $(git status --porcelain --untracked-files=normal) ]]; then
  echo 'Commit the candidate or use a clean checkout before recording release evidence.' >&2
  exit 1
fi
mkdir -p artifacts
git rev-parse HEAD > artifacts/source-commit.txt
git rev-parse HEAD:src > artifacts/source-tree.txt
docker version --format '{{.Server.Version}}' > artifacts/docker-version.txt
docker build --progress plain -t campusdesk:ek3 . 2>&1 | tee artifacts/build.log
python3 tests/test_release.py 2>&1 | tee artifacts/tests.log
scripts/test-session.sh 2>&1 | tee artifacts/session.log
scripts/scan.sh artifacts 2>&1 | tee artifacts/scans.log
python3 tests/dast.py artifacts
python3 scripts/check-reports.py artifacts | tee artifacts/checks.log
