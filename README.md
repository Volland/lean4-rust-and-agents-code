# The Spec Layer: companion code

Companion code for **[Lean 4 for Rust Developers: the spec layer for agent-written code](https://leanpub.com/lean4rustandagents)** by Volodymyr Pavlyshyn.

AI agents write Rust faster than people can review it. The book argues for moving trust out of the diff and into three parts:

- **Spec**: a small Lean 4 model of what the code must do. Humans own it. Agents can read it but not edit it.
- **Implementation**: Rust, large, agent-written, untrusted.
- **Checkers**: differential tests, certificates and proofs that decide whether to believe the implementation.

This repository holds the Rust, the Lean, the C and the gate scripts from the book, in the layout the book uses. The running example is a small triple store.

## Status

Read this before you rely on anything here.

- The Rust code is tested. `cargo test` passes.
- The Lean side builds on Lean 4.36.0 (`lake build`). The Lean model `store-model` passes the Chapter 11 differential test against the Rust engine and catches the planted off-by-one. `sort-model` catches the agent's tidy sort at `[4, 4]`. CI runs all of this on every push (`.github/workflows/ci.yml`).
- `isort_correct` is proved against `SortSpec` and depends only on `propext` and `Quot.sound`. The golden statements in `Audit/` build.
- CI runs G1 (`gates/g1_spec_intact.sh`) in full against the tag `spec-approved`, the last human-approved state of `Spec/`, `gates/` and `Audit/`. A pull request that changes those directories fails G1 until a human reviews it and moves the tag.
- CI runs G5 (`gates/g5_replay.sh`). Two checkers that ship with the Lean 4.36.0 toolchain re-check every declaration under `Proofs` in fresh processes: `leanchecker` (Lean's own kernel) and `nanoda_bin` (an independent kernel written in Rust). Then the lint, golden-statement and axiom checks run again.
- CI runs G3 (`gates/g3_sort.sh`, Chapter 10). The Lean checker `check-sort` (`Spec/SortCheck.lean`, with `checkSort_sound` proved) accepts every answer from the honest `sort-model` and rejects the agent's tidy sort.
- CI links Lean and Rust into one binary (`ffi/lean`, Chapter 9): a `lakefile.lean` compiles the C shim against the pinned `lean.h`, builds the Rust static library with Cargo, and links both into `fnv-ffi`, which checks the Rust hash against the pure-Lean `fnv1aSpec`. The reverse direction (a Rust host calling `@[export]`ed Lean) is not built here.
- `store/src/ring.rs` has two Kani harnesses (Chapter 12). CI runs them on Linux: the harness for `pop` must verify, and the harness for the bit-mask `pop_masked` must fail.
- The chapter-by-chapter Lean listings, including the Chapter 8 golden-statement attack, are in <https://github.com/Volland/lean4-rust-and-agents-examples>.

## Layout

| Path | Chapter | What it is |
|---|---|---|
| `Spec/` | 2, 3, 4 | Human-owned Lean: the store vocabulary (`Store.lean`), the executable reference model (`StoreModel.lean`, built as `store-model`), `SortSpec` with `isort` (`Sort.lean`, built as `sort-model`), and the G3 sort checker (`SortCheck.lean`, built as `check-sort`) |
| `Proofs/` | 4 | Agent-owned Lean: the proof that `isort` meets `SortSpec` |
| `Impl/` | 8 | Agent-owned Lean mirrors of Rust code (empty for now) |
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
