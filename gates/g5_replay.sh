#!/usr/bin/env sh
# gates/g5_replay.sh -- G5: check the result, not the build.
# Run from a trusted checkout, after G1. The build of agent-owned Lean
# runs elaborators, tactics and macros the agent wrote, so do it in a
# sandbox (no network, no secrets); see Appendix I. Everything after the
# build re-checks the .olean files in fresh processes that run none of
# that code.
set -e
here=$(cd "$(dirname "$0")" && pwd)
# 1. Build the agent's proofs (in the sandbox).
lake build Proofs
# 2. Replay every declaration with the kernel in a fresh process.
#    leanchecker ships with the Lean toolchain (formerly lean4checker).
#    --fresh re-checks the imports as well, starting from nothing.
lake env leanchecker --fresh Proofs
# 3. Replay again with nanoda, an independently written kernel in Rust
#    (also shipped with the toolchain), fed by the exporter. Different
#    lineage, so one kernel bug is unlikely to fool both.
lake env leanexport Proofs > proofs.export
lake env nanoda_bin "$here/nanoda.json" < proofs.export > nanoda.log 2>&1 || true
grep -q "with no typechecker errors" nanoda.log || { cat nanoda.log; echo "G5: nanoda rejected the export"; exit 1; }
# 4. Agent-owned Lean still does not change the language.
python3 "$here/lint_agent_lean.py" Impl Proofs
lake env lean Audit/EnvAudit.lean
# 5. The statements the proofs establish are still the golden ones.
lake build Audit.Golden
# 6. The key theorems use only the allowed axioms (fails closed).
lake env lean Audit/Axioms.lean > axioms.txt
python3 "$here/axiom_allowlist.py" axioms.txt Audit/Axioms.lean
echo "G5 OK"
