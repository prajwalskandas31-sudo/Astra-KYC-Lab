#!/usr/bin/env sh
# Starts Astra Voice (backend + frontend) on http://localhost:3000
cd "$(dirname "$0")" && exec node scripts/dev.mjs "$@"
