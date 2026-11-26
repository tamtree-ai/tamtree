#!/usr/bin/env bash
# Generate the typed client SDKs (DP-A/R9) from the committed `/v1` OpenAPI
# schema into `clients/`. Deterministic and committed: `make clients` followed
# by `git diff --exit-code clients/` is a CI gate (see .github/workflows/ci.yml).
#
# Tool versions are pinned so regeneration is byte-identical across machines:
#   - openapi-python-client (MIT) + its ruff formatter (MIT) — §18.3
#   - openapi-typescript (MIT) — §18.3
# Both emit MIT-compatible code, published by us under Apache-2.0 (§8); the generated packages are standalone (not
# Tamtree workspace members), so they carry their own pyproject/package.json.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCHEMA="$REPO_ROOT/packages/server/tests/data/openapi_v1.json"
OUT="$REPO_ROOT/clients"

PY_CLIENT_VERSION="0.25.0"
PY_RUFF_VERSION="0.11.13"   # pin the formatter openapi-python-client shells out to
TS_CLIENT_VERSION="7.4.4"

if [[ ! -f "$SCHEMA" ]]; then
  echo "gen_clients: OpenAPI schema not found at $SCHEMA" >&2
  echo "gen_clients: regenerate it with UPDATE_SNAPSHOTS=1 pytest packages/server/tests/test_api_v1.py::test_openapi_v1_snapshot_is_committed" >&2
  exit 1
fi

mkdir -p "$OUT"

echo "gen_clients: python client -> clients/python"
rm -rf "$OUT/python"
uvx --with "ruff==$PY_RUFF_VERSION" "openapi-python-client==$PY_CLIENT_VERSION" \
  generate --path "$SCHEMA" --output-path "$OUT/python" --overwrite --meta pdm >/dev/null
# The formatter leaves a machine-local cache that must not be committed.
rm -rf "$OUT/python/.ruff_cache"
# The clients are in the Apache-2.0 perimeter (architecture §8): the generator
# writes no license, so add the same LICENSE, NOTICE and SPDX field the other
# perimeter folders carry.
cp "$REPO_ROOT/packages/plugin-sdk/LICENSE" "$REPO_ROOT/packages/plugin-sdk/NOTICE" "$OUT/python/"
python3 - "$OUT/python/pyproject.toml" <<'PY'
import sys
path = sys.argv[1]
text = open(path).read()
line = 'description = "A client library for accessing Tamtree"\n'
assert line in text, "gen_clients: generated pyproject.toml changed shape"
open(path, "w").write(text.replace(line, line + 'license = "Apache-2.0"\n', 1))
PY

echo "gen_clients: typescript client -> clients/typescript/index.d.ts"
mkdir -p "$OUT/typescript"
pnpm --silent dlx "openapi-typescript@$TS_CLIENT_VERSION" "$SCHEMA" -o "$OUT/typescript/index.d.ts"

echo "gen_clients: done"
