# The Spec Layer: companion code

Companion code for **[Lean 4 for Rust Developers: the spec layer for agent-written code](https://leanpub.com/lean4rustandagents)** by Volodymyr Pavlyshyn.

AI agents write Rust faster than people can review it. The book argues for moving trust out of the diff and into three parts:

- **Spec**: a small Lean 4 model of what the code must do. Humans own it. Agents can read it but not edit it.
- **Implementation**: Rust, large, agent-written, untrusted.
- **Checkers**: differential tests, certificates and proofs that decide whether to believe the implementation.

This repository holds the Rust, the Lean, the C and the gate scripts from the book, in the layout the book uses. The running example is a small triple store.

## Status

Read this before you rely on anything here. The book's `status/artifacts.toml` is the authoritative per-artifact record.

- The Rust code is tested (`cargo test`). The Lean side builds on Lean 4.36.0 (`lake build`).
- G2: the Lean model `store-model` passes the differential test against the Rust engine and catches the planted off-by-one; `sort-model` catches the agent's tidy sort at `[4, 4]`.
- G1 (`gates/g1_spec_intact.sh`) checks the protected paths in `gates/protected_paths.txt` against the tag `spec-approved`, lints agent-owned Lean, builds the golden statements, runs the environment audit (`Audit/EnvAudit.lean`) and the fail-closed axiom allowlist. **G1 is red on GitHub until a human reviews the changes to protected paths since `spec-approved` and moves the tag.** That is the gate doing its job.
- Gate scripts run from the approved tag, not the branch under test (`gates/run_trusted.sh`); on pull requests the authoritative run is `.github/workflows/gates-trusted.yml` (`pull_request_target`), which has not run on GitHub yet.
- G3 (`gates/g3_sort.sh`): the Lean checker `check-sort` (`checkSort_sound` proved) accepts the honest sort and rejects the tidy sort; it rejects malformed, empty, truncated or extra input, crashed or hung engines, and is relinked before each run.
- G4 (`gates/g4_fresh.sh`, `verified/`): the ring buffer and the Chapter 1 midpoint are proved against the real Charon and Aeneas translation of `store/src/{lib,ring}.rs`. G4 regenerates the translation with the pinned tools, requires it to equal the committed one, rebuilds and audits the proofs, replays them with `leanchecker`, and writes a record tied to the commit. It ran locally on macOS; the CI job (`g4` in `ci.yml`) is written but has not run on GitHub yet.
- G5 (`gates/g5_replay.sh`): `leanchecker` and `nanoda_bin` re-check every declaration under `Proofs`.
- `gates/tests/adversarial.sh` applies 26 attacks (weakened theorems and specs, hidden instances and axioms, `implemented_by`, a kernel-unchecked proof of `False`, tampered gates, Lake files and CI, stale or forged translations, wrong tools, a substituted checker, hostile engines) and requires the right gate to stop each one. `gates/tests/last-run.tsv` is the latest local run: 26/26.
- Lean is linked with Rust in one binary (`ffi/lean`); the reverse direction (a Rust host calling `@[export]`ed Lean) is not built here.
- `store/src/ring.rs` has two Kani harnesses, run in CI on Linux (on macOS, Kani 0.68 fails even on correct code).
- `experiment/` compares three workflows on the same planted defects (Appendix L of the book).

## Layout

| Path | Chapter | What it is |
|---|---|---|
| `Spec/` | 2, 3, 4 | Human-owned Lean: the store vocabulary (`Store.lean`), the executable reference model (`StoreModel.lean`, built as `store-model`), `SortSpec` with `isort` (`Sort.lean`, built as `sort-model`), and the G3 sort checker (`SortCheck.lean`, built as `check-sort`) |
| `Proofs/` | 4 | Agent-owned Lean: the proof that `isort` meets `SortSpec` |
| `Impl/` | 8 | Agent-owned Lean mirrors of Rust code (empty for now) |
| `verified/` | 1, 12 | G4 package: `Generated/` (Charon+Aeneas output, never hand-edited), `RustSpec/` (human-owned contracts), `RustProofs/` (agent-owned proofs), `RustAudit/` (golden statements, axioms), `translation.lock.json` |
| `Audit/` | 8 | Human-owned: golden statements (`Statements.lean`, which never imports `Proofs`), the check that the proofs match them (`Golden.lean`), and the axiom report (`Axioms.lean`) |
| `store/` | 2, 10, 11, 12 | The store crate: `Triple`, `Pattern`, range scan, a query-result certificate checker, and a bounded ring buffer (`ring.rs`), the kernel the book proves in Chapter 12 |
| `store/tests/diff_model.rs` | 11 | A `proptest` harness that drives the Rust engine and a reference model with the same commands and compares the output |
| `store/tests/model_store.py` | 11 | The Python stand-in used before the Lean model existed; still the default `MODEL` so `cargo test` runs without Lean |
| `engine/` | 7, 10 | `agent_sort`, a "tidy" sort an agent might write. It stays sorted but silently drops duplicates, so it is not a permutation of its input. The gates exist to catch this |
| `slice/` | 6 | A write buffer sliced into a pure `step(state, cmd) -> effects` core and a mutex-and-I/O shell; the Lean model and its two laws are `Examples/Ch06Slice.lean` in the examples repo |
| `ffi/` | 9 | A pure Rust function with a C ABI (FNV-1a hash), `c/main.c`, a C caller, and `lean/`, a Lake project that links the Rust library into a Lean executable through a C shim |
| `gates/` | 7, 8 | The gate scripts: `diff_gate.py` (differential gate with shrinking), `g1_spec_intact.sh` (the G1 gate), `g3_sort.sh` (the G3 certificate gate), `g5_replay.sh` (the G5 replay gate, with `nanoda.json`), `axiom_allowlist.py` (fails on any axiom outside `propext`, `Classical.choice`, `Quot.sound`, and fails closed when a key theorem has no report), `lint_agent_lean.py` (rejects `instance`, `notation`, macros, `implemented_by` and similar in agent-owned Lean), `model.py` (sort oracle), `pr-template.md` (the proof-carrying PR summary) and a `Makefile` |

## Run it

You need a Rust toolchain (tested with 1.95), Python 3 (standard library only) and [elan](https://github.com/leanprover/elan). `lean-toolchain` pins Lean 4.36.0.

    lake build                 # Spec, Proofs, store-model, sort-model, check-sort
    cd store
    MODEL=../.lake/build/bin/store-model cargo test   # Rust engine vs the Lean model

The differential test reads two environment variables:

- `MODEL`: the command that runs the reference model. Point it at the Lean binary as above. Without it, the test falls back to the Python stand-in.
- `ENGINE_BUGGY=1`: switches on a planted off-by-one in the engine, so you can watch the gate fail and shrink the failure.

Check the spec layer (the G1 steps):

    python3 gates/lint_agent_lean.py Impl Proofs
    lake build Audit.Golden
    lake env lean Audit/Axioms.lean > axioms.txt
    python3 gates/axiom_allowlist.py axioms.txt Audit/Axioms.lean

Catch the "tidy" sort with the differential gate:

    cd engine
    cargo build --release
    python3 ../gates/diff_gate.py ../.lake/build/bin/sort-model target/release/agent_sort

The gate prints a minimal counterexample, `[4, 4]`: an input with a repeated number. (`gates/model.py` is a Python sort oracle that works without Lean.)

Check every sort answer with the proved-sound Lean checker (G3):

    sh gates/g3_sort.sh .lake/build/bin/sort-model        # G3 OK
    sh gates/g3_sort.sh engine/target/release/agent_sort  # rejected

`make -f gates/Makefile gates` runs G0 to G3 from the repository root. It fails at G2, because the agent's sort is wrong: that is the point.

Call Rust from C:

    cd ffi
    cargo build
    cc c/main.c target/debug/libstore_ffi.a -o main && ./main   # prints af63dc4c8601ec8c

(On Linux you may also need `-lpthread -ldl`.)

Call Rust from Lean, in one binary:

    cd ffi/lean
    lake build                 # compiles the shim, runs cargo, links
    ./.lake/build/bin/fnv-ffi  # prints af63dc4c8601ec8c

## Why the code is small

Every listing in the book is excerpted from here. Nothing is larger than it needs to be to show one verification move: a model, a gate, a certificate, a boundary or a proof.

## Book

The book is in progress on Leanpub: <https://leanpub.com/lean4rustandagents>. The Leanpub page lets you register interest and be notified at publication.

## Licence

MIT. See `LICENSE`. The code is MIT-licensed; the book's text is not.
