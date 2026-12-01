#!/usr/bin/env bash
# gates/g4_regen.sh -- write a fresh translation into verified/Generated/.
# Usage: CHARON=... AENEAS=... bash gates/g4_regen.sh
# This does NOT approve anything. After it runs:
#   1. re-prove (cd verified && lake build RustProofs RustAudit.Golden);
#   2. a human reviews the diff of verified/Generated/Store.lean;
#   3. the human runs `python3 gates/g4_translation.py lock "$CHARON" "$AENEAS"`
#      and commits the lock with the change (a Class D change: it moves
#      what the proofs are about);
#   4. G4 (gates/g4_fresh.sh --regen) must then pass from a trusted checkout.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
: "${CHARON:?set CHARON}"; : "${AENEAS:?set AENEAS}"
python3 "$here/g4_translation.py" check-tools "$CHARON" "$AENEAS"
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
mkdir -p "$work/store" "$work/out"
cp -R store/Cargo.toml store/Cargo.lock store/src "$work/store/"
starts=$(python3 -c 'import json;print(" ".join("--start-from "+s for s in json.load(open("verified/translation.lock.json"))["start_from"]))')
(cd "$work/store" && "$CHARON" cargo --preset=aeneas $starts >/dev/null 2>&1)
(cd "$work/store" && "$AENEAS" -backend lean -dest "$work/out" store.llbc >/dev/null 2>&1)
cp "$work/out/Store.lean" verified/Generated/Store.lean
git --no-pager diff --stat -- verified/Generated/Store.lean || true
echo "g4_regen: wrote verified/Generated/Store.lean (not approved; see the steps above)"
