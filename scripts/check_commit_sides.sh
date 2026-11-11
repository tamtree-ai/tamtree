#!/usr/bin/env bash
# A commit touches the application extension's folder or the rest of the
# repository, never both. A seam and its first use are two commits, so the
# folder can be extracted with its history and leave nothing behind.
#
# Usage: scripts/check_commit_sides.sh [base]     (default: origin/main)
# Checks every non-merge commit in base..HEAD. The two lockfiles are shared and
# may ride with either side.
set -euo pipefail

base="${1:-origin/main}"
folder="ee/"

if ! git rev-parse --verify --quiet "${base}^{commit}" >/dev/null; then
  echo "commit sides check skipped: no such base '${base}'."
  exit 0
fi

failed=0
checked=0
while read -r commit; do
  [ -n "$commit" ] || continue
  checked=$((checked + 1))
  inside=0
  outside=0
  while IFS= read -r path; do
    case "$path" in
      "") ;;
      uv.lock | pnpm-lock.yaml) ;;
      "$folder"*) inside=1 ;;
      *) outside=1 ;;
    esac
  done < <(git diff-tree --no-commit-id --name-only -r "$commit")
  if [ "$inside" -eq 1 ] && [ "$outside" -eq 1 ]; then
    echo "  $(git log -1 --format='%h %s' "$commit")"
    failed=1
  fi
done < <(git rev-list --no-merges "${base}..HEAD")

if [ "$failed" -ne 0 ]; then
  echo "commit sides check FAILED: the commits above touch both ${folder} and the rest."
  echo "Split each into two commits, one per side."
  exit 1
fi
echo "commit sides check passed (${checked} commits since ${base})."
