#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
if [ "${1:-}" = "--setup" ]; then
  npm ci
  npm run setup
fi
exec npm run dev
