# make gates: G0 to G2 (what AGENTS.md calls "done").
# [untested] Adjust paths to your repository.
.PHONY: gates g0 g1 g2
gates: g0 g1 g2

g0:
	cargo build --all-targets
	cargo clippy --all-targets -- -D warnings
	cargo test --lib

g1:
	sh gates/g1_spec_intact.sh

g2:
	lake build store-model
	MODEL=.lake/build/bin/store-model cargo test --test diff_model
