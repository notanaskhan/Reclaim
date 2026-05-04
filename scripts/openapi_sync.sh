#!/usr/bin/env bash
# Regenerate contracts/openapi.json and frontend/src/lib/openapi/schema.ts
# Prefers a running API (curl); falls back to Python export (requires Python 3.12 + pip install -e ".[dev]").
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OPENAPI_URL="${OPENAPI_URL:-http://localhost:8000/api/openapi.json}"
mkdir -p "$ROOT/contracts"

if curl -sf "$OPENAPI_URL" | python3 -c "import json,sys; d=json.load(sys.stdin); sys.stdout.write(json.dumps(d,indent=2,sort_keys=True)+chr(10))" > "$ROOT/contracts/openapi.json"; then
  :
else
  echo "curl failed (${OPENAPI_URL}); trying scripts/export_openapi.py" >&2
  python3 "$ROOT/scripts/export_openapi.py"
fi

cd "$ROOT/frontend"
if [[ -f "./node_modules/.bin/openapi-typescript" ]]; then
  ./node_modules/.bin/openapi-typescript "../contracts/openapi.json" -o "src/lib/openapi/schema.ts"
else
  npx --yes openapi-typescript@7.6.1 "../contracts/openapi.json" -o "src/lib/openapi/schema.ts"
fi
echo "OpenAPI sync complete."
