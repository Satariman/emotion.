#!/bin/sh
set -eu
umask 077
# noclobber also protects existing credentials when setup is retried.
set -C
{
  for account in ALICE BOB OPERATOR; do
    value=$(openssl rand -hex 24)
    printf 'CAMPUS_%s_PASSWORD=%s\n' "$account" "$value"
  done
} > .env
