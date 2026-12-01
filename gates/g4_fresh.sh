#!/usr/bin/env bash
# gates/g4_fresh.sh -- G4: are the proofs about the Rust we are shipping?
#
# Usage: bash gates/g4_fresh.sh [--regen | --hash-only]
#   --regen      (default, and what CI's g4 job runs) re-run the pinned Charon
#                and Aeneas on the current Rust and require byte-identical output
#   --hash-only  no tools needed: only check that the locked Rust sources are
#                unchanged. A convenience for laptops. It is NOT a G4 pass,
#                because a lock edited by hand would fool it; the record says so.
#
# Env: CHARON, AENEAS  paths to the pinned tools (required for --regen)
#      G4_RECORD       where to write the verification record (default g4-record.json)
#
# Run from a trusted checkout (see gates/run_trusted.sh). Steps:
#   1. the locked Rust sources are unchanged          (stale translation)
#   2. the tools are present and at the pinned commits (missing/incompatible tool)
#   3. Charon + Aeneas regenerate the Lean; it must equal verified/Generated/Store.lean
#   4. the generated file matches the lock's hash
#   5. the proofs build against it                     (lake build in verified/)
#   6. agent-owned proofs do not change the language   (lint)
#   7. the proofs prove the golden statements          (RustAudit/Golden.lean)
#   8. only allowed axioms                             (fails closed)
#   9. leanchecker replays the proof modules in a fresh process
#  10. write the verification record tying all of this to the commit
set -euo pipefail
mode=${1:---regen}
here=$(cd "$(dirname "$0")" && pwd)       # the trusted gates/ directory
record=${G4_RECORD:-g4-record.json}
results=()
step() { results+=("$1=$2"); }
fail() { step "$1" fail; python3 "$here/g4_record.py" "$record" "$mode" "${results[@]}" || true
         echo "G4 FAILED at $1: $2"; exit 1; }

# 1. Stale-source check (no tools needed).
python3 "$here/g4_translation.py" check-sources || fail sources "Rust changed after the translation was approved"
step sources ok

if [ "$mode" = "--regen" ]; then
  : "${CHARON:?G4: set CHARON to the pinned charon binary (missing tool fails closed)}"
  : "${AENEAS:?G4: set AENEAS to the pinned aeneas binary (missing tool fails closed)}"
  # 2. Tools present and pinned.
  python3 "$here/g4_translation.py" check-tools "$CHARON" "$AENEAS" || fail tools "missing or incompatible Charon/Aeneas"
  step tools ok
  # 3. Regenerate on a copy of the crate and compare bytes.
  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT
  mkdir -p "$work/store" "$work/out"
  cp -R store/Cargo.toml store/Cargo.lock store/src "$work/store/"
  starts=$(python3 -c 'import json;print(" ".join("--start-from "+s for s in json.load(open("verified/translation.lock.json"))["start_from"]))')
  (cd "$work/store" && "$CHARON" cargo --preset=aeneas $starts >"$work/charon.log" 2>&1) \
    || { cat "$work/charon.log"; fail regenerate "Charon failed on the current Rust"; }
  (cd "$work/store" && "$AENEAS" -backend lean -dest "$work/out" store.llbc >"$work/aeneas.log" 2>&1) \
    || { cat "$work/aeneas.log"; fail regenerate "Aeneas failed on the current Rust"; }
  if ! cmp -s "$work/out/Store.lean" verified/Generated/Store.lean; then
    diff -u verified/Generated/Store.lean "$work/out/Store.lean" | head -40 || true
    fail regenerate "the committed translation is not what the pinned tools produce from this Rust"
  fi
  step regenerate ok
else
  step tools skipped
  step regenerate skipped
  echo "G4 (hash-only): translation NOT regenerated; this is not a G4 pass."
fi

# 4. Generated file matches the lock.
python3 "$here/g4_translation.py" check-generated verified/Generated/Store.lean || fail generated_hash "generated Lean differs from the lock"
step generated_hash ok

# 5-9 run inside the verified/ package.
cd verified
lake build Generated RustSpec RustProofs || { cd ..; fail build "the proofs do not build against the translation"; }
step build ok
python3 "$here/lint_agent_lean.py" RustProofs || { cd ..; fail lint "agent-owned proofs change the language"; }
step lint ok
lake build RustAudit.Golden || { cd ..; fail golden "a key theorem no longer proves its approved statement"; }
step golden ok
lake env lean RustAudit/Axioms.lean > ../g4-axioms.txt
python3 "$here/axiom_allowlist.py" ../g4-axioms.txt RustAudit/Axioms.lean || { cd ..; fail axioms "unallowed axiom or missing report"; }
step axioms ok
# Mathlib-sized terms need a deeper stack than the default 8 MB.
ulimit -s 65520 2>/dev/null || true
rc=0; lake env leanchecker RustProofs.Ring RustProofs.Mid || rc=$?
# rc > 128 is a signal (139 = segfault, often the stack limit; 137 = killed,
# often memory). Either way it is a failure, never a pass.
[ "$rc" -eq 0 ] || { cd ..; fail replay "leanchecker exited with status $rc"; }
step replay ok
cd ..

python3 "$here/g4_record.py" "$record" "$mode" "${results[@]}"
if [ "$mode" = "--regen" ]; then echo "G4 OK"; else echo "G4 hash-only checks OK (not a G4 pass)"; fi
