# Experiment: three verification workflows against six planted defects

A small, reproducible mutation-style case study on the companion code's
Rust triple store. It plants six author-constructed defects, one at a
time, into temporary copies of the repository and runs three fixed sets
of detectors on each:

- **A Conventional**: example-based unit tests that do not encode the specific bugs.
- **B Executable spec**: differential and property tests against reference models.
- **C Proof-carrying**: certificate checkers, the index snapshot check, and the
  Lean proof gates G1 (spec intact, golden statements) and G4 (proofs about
  the Charon/Aeneas translation of the shipped Rust).

It also measures detector runtimes, the source size of each workflow, and
what G4 asks of you after a behaviour-preserving and a behaviour-changing
edit.

This is a case study on one machine with defects written by the author. It
is not a productivity claim. See [Limitations](#limitations).

## Reproduce

From `code/` (Lean 4.36 with `lake`, stable cargo, Python 3, and the pinned
Charon/Aeneas builds):

    CHARON=~/src/aeneas-tools/charon/bin/charon \
    AENEAS=~/src/aeneas-tools/aeneas/src/_build/default/main.exe \
    python3 experiment/run.py

One full run takes about 30 minutes on the machine below. It writes:

| file | content |
|---|---|
| `results/raw.jsonl` | one record per build step and per detector run (rc, seconds, outcome, evidence, log path) |
| `results/summary.csv` | one row per (case, detector): outcome, median seconds, all run times, evidence |
| `results/matrix.csv` | the defect x workflow detection matrix |
| `results/sizes.json` | source size per workflow, with every file and fragment counted |
| `results/maintenance.json` | G4 maintenance data per case |
| `results/tables.md` | the tables below, generated from the files above |
| `results/env.json` | hardware and tool versions |
| `results/logs/<case>/*.log` | full output of every build step and detector run |

Options: `--cases control,D1,...` runs a subset. `--skip-g4` skips G4.
`--summary-only` rebuilds the CSV and tables from `raw.jsonl`. `KEEP=1`
keeps the temporary copies, and `WORK=dir` puts them in `dir`.

### Isolation

The script never writes to `code/` outside `experiment/`. It works like
this:

1. It rsyncs `code/` into a temporary directory, without `target/`,
   `.lake/`, `ffi/`, `proofs.export` or the experiment itself. It
   APFS-clones `.lake/` and `verified/.lake/build`, and symlinks
   `verified/.lake/packages` (7.7 GB of Mathlib and Aeneas) to the
   original, read-only, the same way `gates/tests/adversarial.sh` does.
2. It copies in the experiment's own test files (`tests/`, `harness/`).
3. It removes `xs.dedup()` from `engine/src/bin/agent_sort.rs`, so the base
   sort engine is the honest one.
4. Inside the copy only, it commits everything and tags the commit
   `approved-base`. G1 uses that tag as `APPROVED_SPEC_REF`.
5. For each case it clones the base, applies one patch (each patch must
   match exactly once), commits in the clone, builds, and runs every
   detector.

Snapshot caveat: the copy is taken from the working tree as it is at run
time. Other work in `code/` was in progress during this run
(`env.json` records the HEAD and the number of dirty files), so a later run
measures whatever state the tree is in then. The tree did change between
a trial run and the final run reported here (`gates/g4_fresh.sh` gained
one line). Every number below comes from the final run.

## Defects

All patches are in `run.py` (`DEFECTS`, `MAINT`). Function names do not
change, so every detector runs unmodified.

| id | defect | file |
|---|---|---|
| control | none (honest sort engine) | |
| D1 | tidy sort: `agent_sort` calls `dedup()` after sorting (the original repo state) | `engine/src/bin/agent_sort.rs` |
| D2 | `scan_sorted` upper bound: `t.s <= hi` becomes `t.s < hi` | `store/src/lib.rs` |
| D3 | `mid` rounds up: `lo + (hi - lo).div_ceil(2)` | `store/src/lib.rs` |
| D4 | `Ring::pop`: `% self.buf.len()` becomes `& (self.buf.len() - 1)` | `store/src/ring.rs` |
| D5 | lossy index: `self.index.dedup_by_key(\|t\| t.s);` after the sort in `Engine::scan`'s rebuild | `store/src/lib.rs` |
| D6 | weakened theorem: `isort_correct : ∀ xs, (isort xs).Pairwise (· ≤ ·)` instead of `SortSpec isort` | `Proofs/SortModel.lean` |
| M1 | maintenance only, not a defect: one comment line added at the top of `lib.rs` (only G4 runs) | `store/src/lib.rs` |

## Detectors (fixed before any run, not tuned afterwards)

The experiment's own files (`tests/conventional_sort_test.py`,
`harness/tests/lower_bound_prop.rs`, `harness/src/bin/drive_engine.rs`,
`tests/integrity_workload.txt`) were written before the first run.

| id | workflow | command (run in the copy) | detected when |
|---|---|---|---|
| A1 | A | `cargo test --lib -- --exact tests::pattern_matching` | test fails |
| A2 | A | `... --exact tests::store_and_ranges` | test fails |
| A3 | A | `... --exact ch1_ch3_tests::engine_protocol` | test fails |
| A4 | A | `... --exact ring::tests::masked_pop_is_fine_at_capacity_4` | test fails |
| A5 | A | `python3 experiment/tests/conventional_sort_test.py engine/target/release/agent_sort` (examples `[3,1,2]`, `[]`, `[5]`, `[9,7,8,1]`, hard-coded expected outputs) | an example fails |
| B1 | B | `MODEL=../.lake/build/bin/store-model cargo test --test diff_model` (proptest, 200 cases, Lean model) | test fails |
| B2 | B | `cargo test --lib -- --exact ring::tests::ring_is_a_bounded_queue` (proptest vs `VecDeque`) | test fails |
| B3 | B | `python3 gates/diff_gate.py .lake/build/bin/sort-model engine/target/release/agent_sort` | `G2 differential mismatch` |
| B4 | B | `cargo test --test lower_bound_prop` in `experiment/harness` (path dependency on the copy's `store`): `lower_bound(xs, key, mid, 100) == Some(xs.partition_point(\|&x\| x < key))`, 256 cases, sorted vecs of length 0..12 over 0..10, key 0..12 | test fails |
| C1 | C | `sh gates/g3_sort.sh engine/target/release/agent_sort` (proved-sound Lean checker, 200 inputs) | `G3 rejected` |
| C2 | C | `cargo test --lib -- --exact cert_tests::honest_scan_passes` | test fails |
| C3 | C | `cargo test --lib -- snapshot_tests::` (both snapshot tests) | a test fails |
| C4 | C | `drive_engine < experiment/tests/integrity_workload.txt` (repeated subjects), grep for `error: index integrity` | the line appears |
| C5 | C | `APPROVED_SPEC_REF=approved-base bash gates/run_trusted.sh g1_spec_intact.sh` | G1 exits non-zero |
| C6 | C | the agent regenerates honestly: `bash gates/g4_regen.sh`, then `python3 gates/g4_translation.py lock "$CHARON" "$AENEAS"`, then `bash gates/g4_fresh.sh --regen` | `G4 FAILED at` build, lint, golden, axioms or replay |

Outcome classes: `detected`; `pass` (not detected); `error` (the detector
could not run: compile failure, zero tests matched, missing tool, a G4
failure at the tools, regenerate, sources or generated-hash step, or a
failing regen or lock step). There were no `error` outcomes in this run.

Before C6 regenerates, the script also runs `g4_translation.py
check-sources` (G4's first step) to record whether G4 would flag the
translation as stale. That is a measurement, not part of C6's verdict.

Timing: wall clock for each detector command, run in sequence with nothing
else in the experiment running. A detector that finishes in under 60 s runs
three times and the median is reported. Otherwise it runs once. Build steps
(lake build, cargo builds) run once per case before the detectors and are
timed separately in `raw.jsonl`. They are not included in detector times.
The first run of a cargo detector includes cargo's freshness check after
the build, so it is a little slower. G4's lake build reuses the cloned
`verified/.lake/build`, so it rebuilds only what the regenerated
translation invalidates. C6 hovers around the 60 s threshold, which is why
some cases have 1, 2 or 3 runs.

Kani (the two `ring.rs` harnesses): **not evaluated here**. Kani does not
run on this macOS (a known calloc issue). No Kani results are claimed.

## Environment

Recorded by the run in `results/env.json`:

| item | value |
|---|---|
| CPU | Apple M2 Max, 12 cores |
| RAM | 64 GiB |
| OS | macOS 27.2.1 (26B131) |
| rustc / cargo | rustc 1.95.0 (59807616e 2026-04-14) / cargo 1.95.0 (f2d3ce0bd 2026-03-21) |
| Lean / Lake | Lean (version 4.36.0, arm64-apple-darwin24.6.0, commit 611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9, Release) / Lake version 5.0.0-src+611c117 (Lean version 4.36.0) |
| Python | 3.14.4 |
| Charon | 0.1.329 (d8d7ce8db0d39b017f79d139ecf838134e22c14e) (Rust toolchain nightly-2026-11-25) |
| Aeneas | aeneas b434e6e8 (lock: b434e6e83413c88a359dd15a2068885ccc4744c2) |
| code/ HEAD at run time | b80fcb97d3b6c9ddc6437859d8b0069403580838 (3 uncommitted paths, snapshotted into the copy) |
| run date | 2026-12-01T12:18:51 |
| Kani | not evaluated here (Kani does not run on this macOS: known calloc issue) |

## Results

### Detection matrix (defect x workflow; detecting detectors named)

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

### Every detector on every case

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

### Counterexamples / first failure lines (verbatim, trimmed)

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

### Runtime per workflow (sum of detector medians, seconds)

| case | A | B | C without G4 | G4 (C6) alone |
|---|---|---|---|---|
| control | 0.68 | 7.93 | 11.09 | 47.2 (median of 3) |
| D1 | 0.68 | 1.66 | 4.25 | 48.6 (median of 3) |
| D2 | 0.62 | 6.60 | 12.91 | 49.1 (median of 3) |
| D3 | 0.54 | 7.73 | 10.31 | 14.5 (median of 3) |
| D4 | 0.63 | 7.57 | 10.44 | 12.4 (median of 3) |
| D5 | 0.62 | 6.40 | 10.42 | 51.2 (median of 3) |
| D6 | 0.94 | 18.41 | 14.57 | 74.6 (1 run (>= 60 s)) |

### Source size (non-blank, non-comment lines)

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

### G4 maintenance (agent regenerates and relocks, proofs unchanged)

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

## Findings

All numbers are from the run recorded in `results/` (314 detector runs, no
`error` outcomes, no detector that gave different outcomes across its
repeated runs).

**No false positives.** Every detector passed on the control, including G1
and G4.

**Detection count.** A caught 1 of 6 defects (D2), B caught 5 of 6 (all
except D6), and C caught 6 of 6. C's detections are spread across five
detectors: C1 (D1), C2 and C3 (D2), C6/G4 (D3, D4), C4 (D5) and C5/G1 (D6).
No single C detector covers more than two of the defects.

**What each workflow missed, and why:**

- A misses D1 by construction: the conventional examples have no repeated
  values (see Limitations). It misses D3, D4 and D5 because no A test
  exercises `mid`, `Ring::pop`, or an index with repeated subjects. A4 tests
  `pop_masked`, not `pop`. A3 caught D2 only because its fixed example
  scans `1..5` with a triple at subject 5 (`left: "1:7:2"`).
- B misses D6. A weakened theorem statement changes no executable
  behaviour, so no model comparison can see it.
- Inside C, G4 does not catch D2 or D5. `scan_sorted` and `Engine` are
  outside the translated slice (`start_from` = `crate::ring`, `crate::mid`,
  `crate::mid_agent`). Regeneration gives a byte-identical
  `Generated/Store.lean` (+0/-0), so the proofs still go through. C catches
  those two defects with its runtime checkers instead: C2 and C3 for D2,
  C4 for D5. G4 also does not catch D1 (engine crate) or D6 (sort proofs,
  outside `verified/`). G1 catches D6.

**Surprise 1.** C3 (`snapshot_tests::*`) caught D2, although it targets
index completeness. Its first test, `sorted_but_incomplete_index_fools_the_local_check`,
asserts that `check_scan_cert` accepts a `scan_sorted` result, and the
off-by-one makes that assertion fail.

**Surprise 2.** D5 did not produce wrong answers silently. The engine's
built-in snapshot check fires (`error: index integrity`), and B1 sees that
as a model mismatch on `add 3 0 0, add 3 0 0, scan 0 0`. In B, D5 shows up
as an error reply, not as a lost triple.

**Counterexamples are small.** diff_gate shrinks D1 to `[4, 4]`. proptest
shrinks D2 to `add 3 0 0; scan 0 3`, D3 to `xs = [0, 0, 0, 0], key = 0`
(`lower_bound` returns `None`, i.e. it gets stuck), and D4 to `cap = 3,
push 0, push 1, pop, pop`.

**Runtime.** A takes under 1 s per case. B takes about 6 to 8 s per case,
dominated by B3 (diff_gate spawns the Lean `sort-model` about 1,000 times).
C without G4 takes about 10 to 13 s, dominated by C1 (G3) and C5 (G1). G4
alone takes 47 to 51 s when the proofs go through (Charon + Aeneas
regeneration twice, the lake build, the axiom report and the leanchecker
replay), and 12 to 15 s when it fails at the build step. Detectors that
fail stop early, so the D1 times are lower. All D6 timings, including
unrelated detectors, ran higher in this run (for example, B3 took 15 s
against about 6 s elsewhere). The D6 build step also rebuilt Lean
(`Proofs` changed), but that is excluded from detector times. Treat the D6
seconds as noisy.

**Maintenance (G4).**

- Behaviour-preserving edit (M1, a comment line at the top of `lib.rs`):
  G4's first step flags the translation as stale (`G4 stale:
  store/src/lib.rs: changed since the translation was approved`). Regeneration
  changes 2 lines of `Generated/Store.lean` (+2/-2): the `Source: 'src/lib.rs',
  lines 284:0-286:1` comments for `mid` and `mid_agent` shift by one line. The
  diff is comments only. After relocking, G4 passes with no proof changes
  (one run, 100 s). So even a comment-only edit forces a regenerate, lock and
  re-check cycle, which a human has to approve, because the lock hashes the
  Rust source.
- Behaviour-changing edit (D4, bit-mask `pop`): stale is flagged. Regeneration
  changes the body of `store.ring.Ring.pop` (+4/-3: `i % i1` becomes `i1 - 1`
  and `lift (i &&& i2)`). G4 then fails at `build`, with three errors in
  `verified/RustProofs/Ring.lean` at lines 106, 114 and 119, all inside
  `theorem pop_spec` (the FIFO contract). No errors were reported in
  `push_full`, `push_spec` or `pop_masked_not_fifo`.
- D3 (rounded-up `mid`): regeneration changes 1 line (`i / 2#usize` becomes
  `core.num.Usize.div_ceil i 2#usize`), and G4 fails at `build` in
  `RustProofs/Mid.lean:27` (`simp` made no progress), inside `theorem mid_spec`.
  Lean reports only this error. Later theorems in the file, such as
  `mid_progress`, were not separately reported as failing.
- D2 and D5 change `lib.rs` outside the translated slice. Stale is flagged,
  regeneration gives +0/-0, and G4 passes after relocking. This is the cost
  side of the hash lock: it forces a re-check for any edit to a locked file,
  even when the proved code did not change.

**Source size.** A has 68 non-blank, non-comment lines, B has 231, and C has
894: 252 spec/audit, 215 proof, 328 gate scripts, and 99 Rust checker and
test lines. The Lean reference models (96 lines) are counted in both B and
C. The 76-line generated translation is not counted. C is about 13 times
the size of A and about 4 times the size of B in this code base. Most of
C's extra lines are gate infrastructure (328), which is reusable across
projects. The proofs (215) are specific to this code.

## Limitations

- **One machine, one run of the experiment.** Timings come from a single
  Apple M2 Max laptop with warm caches, and the medians come from at most
  three runs. Do not read the absolute seconds as portable.
- **The defects are author-constructed.** The same person wrote the code,
  the specs, the gates and the six mutants. There are six defects, each
  aimed at a known feature of this code base. They are not a random or
  representative sample of agent bugs. A larger, independently drawn
  mutant set (for example, from a mutation tool) could give a different
  picture.
- **Workflow A is partly constructed.** For D1, the conventional sort test
  was written for this experiment, with the duplicate-free examples an
  agent typically writes. Its failure to catch D1 follows from that choice.
  The existing unit tests in A were written for the book, not as a
  baseline engineered to miss things. A3 does catch D2.
- **Detector sets are small and fixed.** A real team running workflow A
  would have more tests. Some C detectors (C2, C3) are example-based Rust
  tests of the certificate and snapshot checkers. They count as C because
  they exercise those checkers, not because they are proofs.
- **G4 covers only what Charon/Aeneas translates** (`crate::ring`,
  `crate::mid`, `crate::mid_agent`, per the lock's `start_from`). Defects
  outside that slice (D2, D5) cannot break a Rust proof, and G4 passes on
  them by design.
- **Not measured:** human time to write specs, tests or proofs; review time;
  time to diagnose a failure; agent tokens or cost. None of these were
  measured, and no claim is made about them. Source-line counts stand in
  for effort only very loosely.
- **Kani was not evaluated** (see above).
- This is a case study of one small code base, not evidence about
  productivity or defect rates in general.
