#!/usr/bin/env bash
# Applies every ai_src/*.diff on top of the current tree. Safe to re-run:
# patches that are already applied are skipped; stale ones fall back to a 3-way merge.
set -uo pipefail
cd "$(dirname "$0")/.."

fail=0
for p in ai_src/[0-9][0-9]_*.diff; do
  if git apply -R --check "$p" >/dev/null 2>&1; then
    echo "skip   $p (already applied)"
  elif git apply --check "$p" >/dev/null 2>&1; then
    git apply "$p" && echo "apply  $p"
  elif git apply --3way "$p" >/dev/null 2>&1; then
    echo "3way   $p (check for conflict markers)"
  else
    echo "FAILED $p -> run ai_src/regen.sh on a tree where the patches are applied"
    fail=1
  fi
done
exit $fail
