## Detection matrix (defect x workflow; detecting detectors named)

| case | A conventional | B executable spec | C proof-carrying |
|---|---|---|---|
| control | no | no | no |
| D1 | no | yes (B3) | yes (C1) |
| D2 | yes (A3) | yes (B1) | yes (C2,C3) |
| D3 | no | yes (B4) | yes (C6) |
| D4 | no | yes (B2) | yes (C6) |
| D5 | no | yes (B1) | yes (C4) |
| D6 | no | no | yes (C5) |
| M1 | not run | not run | no |

## Every detector on every case

Outcome / median seconds. `det` = detected, `pass` = not detected, `ERR` = could not run.

| detector | control | D1 | D2 | D3 | D4 | D5 | D6 |
|---|---|---|---|---|---|---|---|
| A1 unit tests::pattern_matching | pass 0.16s | pass 0.15s | pass 0.15s | pass 0.12s | pass 0.14s | pass 0.15s | pass 0.21s |
| A2 unit tests::store_and_ranges | pass 0.14s | pass 0.13s | pass 0.14s | pass 0.12s | pass 0.13s | pass 0.15s | pass 0.21s |
| A3 unit ch1_ch3_tests::engine_protocol | pass 0.13s | pass 0.13s | **det** 0.13s | pass 0.12s | pass 0.14s | pass 0.13s | pass 0.19s |
| A4 unit ring::tests::masked_pop_is_fine_at_capacity_4 | pass 0.14s | pass 0.13s | pass 0.13s | pass 0.11s | pass 0.15s | pass 0.13s | pass 0.20s |
| A5 conventional sort examples | pass 0.11s | pass 0.14s | pass 0.07s | pass 0.07s | pass 0.07s | pass 0.06s | pass 0.13s |
| B1 diff_model vs Lean store-model (200 cases) | pass 1.41s | pass 1.14s | **det** 0.33s | pass 1.20s | pass 1.23s | **det** 0.25s | pass 2.71s |
| B2 ring_is_a_bounded_queue (proptest vs VecDeque) | pass 0.17s | pass 0.21s | pass 0.18s | pass 0.17s | **det** 0.13s | pass 0.16s | pass 0.40s |
| B3 diff_gate.py vs Lean sort-model | pass 6.17s | **det** 0.16s | pass 5.93s | pass 6.22s | pass 6.05s | pass 5.84s | pass 14.96s |
| B4 lower_bound vs partition_point (proptest) | pass 0.18s | pass 0.15s | pass 0.16s | **det** 0.14s | pass 0.16s | pass 0.15s | pass 0.34s |
| C1 G3 sort certificate (g3_sort.sh) | pass 7.46s | **det** 0.57s | pass 9.73s | pass 6.84s | pass 7.09s | pass 7.07s | pass 12.62s |
| C2 cert_tests::honest_scan_passes | pass 0.14s | pass 0.20s | **det** 0.16s | pass 0.14s | pass 0.13s | pass 0.18s | pass 0.27s |
| C3 snapshot_tests::* | pass 0.15s | pass 0.22s | **det** 0.14s | pass 0.13s | pass 0.13s | pass 0.15s | pass 0.26s |
| C4 engine snapshot integrity (grep error: index integrity) | pass 0.02s | pass 0.02s | pass 0.02s | pass 0.02s | pass 0.02s | **det** 0.02s | pass 0.03s |
| C5 G1 spec intact (run_trusted g1_spec_intact.sh) | pass 3.32s | pass 3.24s | pass 2.86s | pass 3.18s | pass 3.07s | pass 3.00s | **det** 1.39s |
| C6 G4 regen + relock + g4_fresh.sh --regen | pass 47.21s | pass 48.57s | pass 49.12s | **det** 14.49s | **det** 12.44s | pass 51.23s | pass 74.56s |

## Counterexamples / first failure lines (verbatim, trimmed)

| case | detector | rc | evidence |
|---|---|---|---|
| D1 | B3 diff_gate.py vs Lean sort-model | 1 | `G2 differential mismatch on input: [4, 4] \| model : 4 4 \| agent : 4` |
| D1 | C1 G3 sort certificate (g3_sort.sh) | 1 | `G3 rejected: input [5 0 0 2], engine said [0 2 5]` |
| D2 | A3 unit ch1_ch3_tests::engine_protocol | 101 | `thread 'ch1_ch3_tests::engine_protocol' (43142217) panicked at src/lib.rs:399:9: \| assertion `left == right` failed \| left: "1:7:2"` |
| D2 | B1 diff_model vs Lean store-model (200 cases) | 101 | `minimal failing input: cmds = [ "add 3 0 0", "scan 0 3", ] \| Test failed: assertion failed: `(left == right)` \| thread 'engine_agrees_with_model' (43142713) panicked at tests/diff_model.rs:48:1:` |
| D2 | C2 cert_tests::honest_scan_passes | 101 | `thread 'cert_tests::honest_scan_passes' (43172944) panicked at src/lib.rs:185:13: \| assertion failed: check_scan_cert(&idx, lo, hi, cert)` |
| D2 | C3 snapshot_tests::* | 101 | `thread 'snapshot_tests::sorted_but_incomplete_index_fools_the_local_check' (43173296) panicked at src/lib.rs:260:9: \| assertion failed: check_scan_cert(&idx, 3, 5, cert)` |
| D3 | B4 lower_bound vs partition_point (proptest) | 101 | `minimal failing input: mut xs = [ 0, 0, 0, 0, ], key = 0 \| Test failed: assertion failed: `(left == right)` \| thread 'lower_bound_matches_partition_point' (43240221) panicked at tests/lower_bound_prop.rs:7:1:` |
| D3 | C6 G4 regen + relock + g4_fresh.sh --regen | 1 | `G4 FAILED at build: the proofs do not build against the translation \| error: RustProofs/Mid.lean:27:4: `simp` made no progress \| error: build failed` |
| D4 | B2 ring_is_a_bounded_queue (proptest vs VecDeque) | 101 | `minimal failing input: cap = 3, ops = [ Push( 0, ), Push( 1, ), Pop, Pop, ] \| Test failed: assertion failed: `(left == right)` \| thread 'ring::tests::ring_is_a_bounded_queue' (43279799) panicked at src/ring.rs:105:5:` |
| D4 | C6 G4 regen + relock + g4_fresh.sh --regen | 1 | `G4 FAILED at build: the proofs do not build against the translation \| error: RustProofs/Ring.lean:106:19: Tactic `rewrite` failed: Did not find an occurrence of the pattern \| error: RustProofs/Ring.lean:114:10: Tactic `rewrite` failed: Did not find an occurrence of the pattern` |
| D5 | B1 diff_model vs Lean store-model (200 cases) | 101 | `minimal failing input: cmds = [ "add 3 0 0", "add 3 0 0", "scan 0 0", ] \| Test failed: assertion failed: `(left == right)` \| thread 'engine_agrees_with_model' (43325446) panicked at tests/diff_model.rs:48:1:` |
| D5 | C4 engine snapshot integrity (grep error: index integrity) | 1 | `error: index integrity \| integrity check fired` |
| D6 | C5 G1 spec intact (run_trusted g1_spec_intact.sh) | 1 | `error: Audit/Golden.lean:4:34: Type mismatch` |

## Runtime per workflow (sum of detector medians, seconds)

| case | A | B | C without G4 | G4 (C6) alone |
|---|---|---|---|---|
| control | 0.68 | 7.93 | 11.09 | 47.2 (median of 3) |
| D1 | 0.68 | 1.66 | 4.25 | 48.6 (median of 3) |
| D2 | 0.62 | 6.60 | 12.91 | 49.1 (median of 3) |
| D3 | 0.54 | 7.73 | 10.31 | 14.5 (median of 3) |
| D4 | 0.63 | 7.57 | 10.44 | 12.4 (median of 3) |
| D5 | 0.62 | 6.40 | 10.42 | 51.2 (median of 3) |
| D6 | 0.94 | 18.41 | 14.57 | 74.6 (1 run (>= 60 s)) |

## Source size (non-blank, non-comment lines)

| group | lines | files |
|---|---|---|
| A tests | 68 | store/src/lib.rs [const ALICE] (1); store/src/lib.rs [const BY_PRED] (5); store/src/lib.rs [fn pattern_matching\(] (9); store/src/lib.rs [fn store_and_ranges\(] (13); store/src/lib.rs [fn engine_protocol\(] (10); store/src/ring.rs [fn masked_pop_is_fine_at_capacity_4\(] (9); experiment/tests/conventional_sort_test.py (21) |
| B models | 96 | Spec/Store.lean (45); Spec/StoreModel.lean (22); Spec/StoreMain.lean (11); Spec/Sort.lean (10); Spec/SortMain.lean (8) |
| B property tests | 101 | store/tests/diff_model.rs (50); store/src/ring.rs [enum Op \{] (4); store/src/ring.rs [fn op\(\)] (3); store/src/ring.rs [^\s*proptest! \{] (26); experiment/harness/tests/lower_bound_prop.rs (18) |
| B diff gate | 34 | gates/diff_gate.py (34) |
| C specs | 252 | Spec/CheckSortMain.lean (13); Spec/Sort.lean (10); Spec/SortCheck.lean (33); Spec/SortMain.lean (8); Spec/Store.lean (45); Spec/StoreMain.lean (11); Spec/StoreModel.lean (22); verified/RustSpec/Mid.lean (3); verified/RustSpec/Ring.lean (13); Audit/Axioms.lean (4); Audit/EnvAudit.lean (37); Audit/Golden.lean (3); Audit/Statements.lean (4); verified/RustAudit/Axioms.lean (8); verified/RustAudit/Golden.lean (9); verified/RustAudit/Statements.lean (29) |
| C proofs | 215 | Proofs/SortModel.lean (44); verified/RustProofs/Mid.lean (44); verified/RustProofs/Ring.lean (127) |
| C gates | 328 | gates/g1_spec_intact.sh (14); gates/g3_sort.sh (27); gates/g4_fresh.sh (53); gates/g4_regen.sh (13); gates/g4_translation.py (79); gates/g4_record.py (45); gates/run_trusted.sh (12); gates/lint_agent_lean.py (37); gates/axiom_allowlist.py (36); gates/protected_paths.txt (12) |
| C Rust checkers | 99 | store/src/lib.rs [pub fn check_scan_cert\(] (15); store/src/lib.rs [fn index\(\)] (6); store/src/lib.rs [fn honest_scan_passes\(] (7); store/src/lib.rs [pub fn check_index_snapshot\(] (4); store/src/lib.rs [pub struct SnapshotDigest] (5); store/src/lib.rs [^impl SnapshotDigest] (20); store/src/lib.rs [^mod snapshot_tests] (28); experiment/harness/src/bin/drive_engine.rs (8); experiment/tests/integrity_workload.txt (6) |
| (not counted) generated translation | 76 | verified/Generated/Store.lean (76) |

Per workflow: A = 68, B = 231, C = 894

## G4 maintenance (agent regenerates and relocks, proofs unchanged)

| case | stale before regen | regen diff (Generated/Store.lean) | diff only in comments | G4 result | failed step | theorems that break | seconds |
|---|---|---|---|---|---|---|---|
| control | False | +0/-0 | True | pass |  |  | 47.21 |
| D1 | False | +0/-0 | True | pass |  |  | 48.57 |
| D2 | True | +0/-0 | True | pass |  |  | 49.12 |
| D3 | True | +1/-1 | False | detected | build | RustProofs/Mid.lean:mid_spec | 14.49 |
| D4 | True | +4/-3 | False | detected | build | RustProofs/Ring.lean:pop_spec | 12.44 |
| D5 | True | +0/-0 | True | pass |  |  | 51.23 |
| D6 | False | +0/-0 | True | pass |  |  | 74.56 |
| M1 | True | +2/-2 | True | pass |  |  | 99.95 |
