# make -f gates/Makefile gates   (run from the repository root)
# G0 to G3: what AGENTS.md calls "done". CI runs the same steps
# (.github/workflows/ci.yml).
# G1 needs APPROVED_SPEC_REF, the last human-approved spec tag
# (CI uses the tag spec-approved). G5 replays the proofs.
.PHONY: gates g0 g1 g2 g3 g4 g5 adversarial
gates: g0 g1 g2 g3 g5

g0:
	cd store && cargo build --all-targets && cargo test --lib
	cd engine && cargo build --release
	lake build

g1:
	sh gates/run_trusted.sh g1_spec_intact.sh

g5: g1
	sh gates/run_trusted.sh g5_replay.sh

g2: g0
	cd store && MODEL=../.lake/build/bin/store-model cargo test --test diff_model
	python3 gates/diff_gate.py .lake/build/bin/sort-model engine/target/release/agent_sort

g3: g0
	sh gates/g3_sort.sh engine/target/release/agent_sort

# G4 needs the pinned Charon and Aeneas: CHARON=... AENEAS=... make -f gates/Makefile g4
g4:
	bash gates/run_trusted.sh g4_fresh.sh --regen

# The gates' own regression tests (Chapter 14).
adversarial:
	bash gates/tests/adversarial.sh
