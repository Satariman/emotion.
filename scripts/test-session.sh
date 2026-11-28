#!/bin/sh
set -eu
docker build --target build -t campusdesk:ek3-sdk .
docker run --rm --network none -v "$PWD/tests/SessionExpiry:/checks:ro" campusdesk:ek3-sdk sh -ec '
  mkdir -p tests
  cp -R /checks tests/SessionExpiry
  dotnet run --project tests/SessionExpiry -p:NuGetAudit=false
'
