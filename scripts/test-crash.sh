#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
tmp=$(mktemp -d)
container=''
cleanup() { if [[ -n "$container" ]]; then docker rm -f "$container" >/dev/null 2>&1 || true; fi; rm -rf "$tmp"; }
trap cleanup EXIT
docker build -t campusdesk:crash-probe tests/crash
container=$(docker create campusdesk:crash-probe)
docker cp "$container:/tmp/hook.so" "$tmp/hook.so"
chmod 755 "$tmp" "$tmp/hook.so"
CAMPUSDESK_CRASH_HOOK="$tmp/hook.so" python3 tests/test_crash.py
