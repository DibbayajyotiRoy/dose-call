#!/usr/bin/env bash
# Build the app if needed and serve it on http://localhost:${PORT:-8000}
set -euo pipefail
cd "$(dirname "$0")"

for tool in uv npm; do
  command -v "$tool" >/dev/null || { echo "Dose Call needs '$tool' on your PATH. Please install it." >&2; exit 1; }
done

uv sync
built=web/dist/index.html
if [[ ! -f $built || -n $(find web/src web/public web/index.html web/package.json -newer "$built" -print -quit) ]]; then
  (cd web && { [[ -d node_modules ]] || npm ci; } && npm run build)
fi
exec uv run uvicorn app.main:app --port "${PORT:-8000}"
