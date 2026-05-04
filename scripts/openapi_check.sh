#!/usr/bin/env bash
# Run openapi_sync then fail if committed artifacts drift (requires git).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
"$ROOT/scripts/openapi_sync.sh"
cd "$ROOT"
if command -v git >/dev/null 2>&1 && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git diff --exit-code contracts/openapi.json frontend/src/lib/openapi/schema.ts
else
  echo "openapi_check: not a git repo — skipping git diff (sync already ran)."
fi
