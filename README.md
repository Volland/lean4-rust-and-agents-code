# The Spec Layer: companion code

Companion code for **[Lean 4 for Rust Developers: the spec layer for agent-written code](https://leanpub.com/lean4rustandagents)** by Volodymyr Pavlyshyn.

AI agents write Rust faster than people can review it. The book argues for moving trust out of the diff and into three parts:

- **Spec**: a small Lean 4 model of what the code must do. Humans own it. Agents can read it but not edit it.
- **Implementation**: Rust, large, agent-written, untrusted.
- **Checkers**: differential tests, certificates and proofs that decide whether to believe the implementation.

This repository holds the Rust, the C and the gate scripts from the book. The running example is a small triple store.

## Status

Read this before you rely on anything here.

- The Rust code and the Python stand-in model are tested. `cargo test` passes.
- The Lean side is **not in this repository yet**. The book's Lean listings are untested, and the `lake` targets that `gates/Makefile` calls (`lake build store-model`) do not exist here. Until they do, the differential test runs against a Python stand-in for the Lean model.
- `gates/Makefile` is marked `[untested]`. Adjust its paths to your repository.

## Layout

| Path | Chapter | What it is |
|---|---|---|
| `store/` | 2, 10, 11, 12 | The store crate: `Triple`, `Pattern`, range scan, a query-result certificate checker, and a bounded ring buffer (`ring.rs`), the kernel the book proves in Chapter 12 |
| `store/tests/diff_model.rs` | 11 | A `proptest` harness that drives the Rust engine and a reference model with the same commands and compares the output |
| `store/tests/model_store.py` | 11 | Python stand-in for the Lean reference model |
| `engine/` | 7, 10 | `agent_sort`, a "tidy" sort an agent might write. It stays sorted but silently drops duplicates, so it is not a permutation of its input. The gates exist to catch this |
| `ffi/` | 9 | A pure Rust function with a C ABI (FNV-1a hash) and `c/main.c`, a C caller that stands in for Lean's generated code |
| `gates/` | 7, 8 | The gate scripts: `diff_gate.py` (differential gate with shrinking), `axiom_allowlist.py` (fails on any axiom outside `propext`, `Classical.choice`, `Quot.sound`), `model.py` (sort oracle), `pr-template.md` (the proof-carrying PR summary) and a `Makefile` |

## Run it

You need a Rust toolchain (tested with 1.95) and Python 3. The Python scripts use only the standard library.

    cd store
    cargo test                 # unit tests + differential test vs the Python model

The differential test reads two environment variables:

- `MODEL`: the command that runs the reference model. The default is `python3 tests/model_store.py`. Once you have a Lean model binary, point it at that, for example `MODEL=.lake/build/bin/store-model`.
- `ENGINE_BUGGY=1`: switches on a planted off-by-one in the engine, so you can watch the gate fail and shrink the failure.

Catch the "tidy" sort with the differential gate:

    cd engine
    cargo build --release
    python3 ../gates/diff_gate.py ../gates/model.py target/release/agent_sort

The gate prints a minimal counterexample, which for this bug is an input with a repeated number.

Call Rust from C:

    cd ffi
    cargo build
    cc c/main.c target/debug/libstore_ffi.a -o main && ./main   # prints af63dc4c8601ec8c

(On Linux you may also need `-lpthread -ldl`.)

## Why the code is small

Every listing in the book is excerpted from here. Nothing is larger than it needs to be to show one verification move: a model, a gate, a certificate, a boundary or a proof.

## Book

The book is in progress on Leanpub: <https://leanpub.com/lean4rustandagents>. The Leanpub page lets you register interest and be notified at publication.

## Licence

No licence has been chosen yet. Until one is added, all rights are reserved.
