#!/usr/bin/env sh
# gates/g1_spec_intact.sh -- G1: is the yardstick intact?
# Run from a trusted checkout, never from the agent's branch.
set -e
: "${APPROVED_SPEC_REF:?set to the last human-approved spec tag}"
# 1. Human-owned files are unchanged since approval.
git diff --exit-code "$APPROVED_SPEC_REF" -- Spec/ gates/ Audit/
# 2. Spec imports nothing agent-owned.
if grep -rqE '^import (Impl|Proofs)' Spec/; then
  echo "G1: Spec/ imports agent-owned code"; exit 1
fi
# 3. Agent-owned Lean does not change the language.
python3 gates/lint_agent_lean.py Impl Proofs
# 4. The spec builds; golden statements match (Audit/Golden.lean).
lake build Spec Audit.Golden
# 5. Every key theorem uses only allowed axioms (fails closed).
lake env lean Audit/Axioms.lean > axioms.txt
python3 gates/axiom_allowlist.py axioms.txt Audit/Axioms.lean
echo "G1 OK"
