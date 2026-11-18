#!/usr/bin/env bash
# Community build check: the product builds, boots and passes its tests with no
# application extension present.
#
# It exports the *committed* tree at HEAD into a temporary directory, removes the
# extension folder, and builds and tests what is left. Uncommitted changes are
# not checked: commit first.
#
#   scripts/community_check.sh            import rules, both JS builds, the
#                                         kernel smoke, the kernel suite and the
#                                         role matrix
#   COMMUNITY_FULL=1 scripts/community_check.sh
#                                         the whole Python and JS suites instead
set -euo pipefail

root="$(git rev-parse --show-toplevel)"
head="$(git -C "$root" rev-parse --short HEAD)"
work="$(mktemp -d "${TMPDIR:-/tmp}/tamtree-community.XXXXXX")"
trap 'rm -rf "$work"' EXIT

echo "== community check: committed tree at ${head}, extension folder removed"
if [ -n "$(git -C "$root" status --porcelain)" ]; then
  echo "   note: the working tree has uncommitted changes; they are NOT part of this check."
fi

git -C "$root" archive HEAD | tar -x -C "$work"
rm -rf "$work/ee"
cd "$work"
unset VIRTUAL_ENV

# The lockfiles name every workspace member, including the one just removed, so
# neither install can be a frozen one here.
echo "== python: install"
UV_PROJECT_ENVIRONMENT="$work/.venv" uv sync --quiet
run() { UV_PROJECT_ENVIRONMENT="$work/.venv" uv run --no-sync "$@"; }

echo "== python: import rules"
run lint-imports

echo "== edition boundary"
python3 scripts/check_edition_boundary.py

echo "== js: install and build"
pnpm install --no-frozen-lockfile --silent
pnpm --filter @tamtree/frontend build
pnpm --filter @tamtree/widget build

echo "== kernel smoke"
UV_PROJECT_ENVIRONMENT="$work/.venv-kernel" uv sync --quiet --package tamtree-server
UV_PROJECT_ENVIRONMENT="$work/.venv-kernel" uv run --no-sync python scripts/kernel_smoke.py

if [ "${COMMUNITY_FULL:-0}" = "1" ]; then
  echo "== full suites"
  run pytest
  pnpm test
else
  echo "== kernel suite and role matrix (COMMUNITY_FULL=1 runs everything)"
  run pytest -q packages/kernel packages/server/tests/test_authz_matrix.py
fi

echo "== community check passed at ${head}."
