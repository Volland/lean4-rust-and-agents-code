#!/usr/bin/env sh
# gates/g1_spec_intact.sh -- G1: is the yardstick intact?
# Run the copy of this script from the APPROVED revision against the
# candidate tree (gates/run_trusted.sh does that); never trust the
# candidate's own gates/.
set -e
: "${APPROVED_SPEC_REF:?set to the last human-approved spec tag}"
here=$(cd "$(dirname "$0")" && pwd)
# 1. Human-owned files (gates/protected_paths.txt) are unchanged since
#    approval: the spec, the audit, the gates, CI, and the Lake files that
#    decide which dependencies and toolchain the build uses.
paths=$(grep -v '^#' "$here/protected_paths.txt")
# shellcheck disable=SC2086
git diff --exit-code "$APPROVED_SPEC_REF" -- $paths
# 2. Spec imports nothing agent-owned.
if grep -rqE '^import (Impl|Proofs)' Spec/; then
  echo "G1: Spec/ imports agent-owned code"; exit 1
fi
# 3. Agent-owned Lean does not change the language: a cheap text lint ...
python3 "$here/lint_agent_lean.py" Impl Proofs
# 4. The spec and ALL agent-owned Lean build (not only what the golden
#    file imports: the audit below must not read stale .olean files);
#    golden statements match (Audit/Golden.lean).
lake build Spec Proofs Audit.Golden
# 5. ... and the semantic check: what the compiled agent modules declare.
lake env lean Audit/EnvAudit.lean
# 6. Every key theorem uses only allowed axioms (fails closed).
lake env lean Audit/Axioms.lean > axioms.txt
python3 "$here/axiom_allowlist.py" axioms.txt Audit/Axioms.lean
echo "G1 OK"
