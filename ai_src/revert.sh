#!/usr/bin/env bash
# Removes all AI changes from src/ (reverse order). The patches stay in ai_src/.
set -uo pipefail
cd "$(dirname "$0")/.."

fail=0
for p in $(ls ai_src/[0-9][0-9]_*.diff | sort -r); do
  if git apply -R --check "$p" >/dev/null 2>&1; then
    git apply -R "$p" && echo "revert $p"
  else
    echo "skip   $p (not applied or modified since)"
  fi
done
# new files created by patches are removed by -R; make sure no empty leftovers
exit $fail
