#!/usr/bin/env python3
"""Is this G4 verification record evidence for *this* tree?

Usage: check_record.py RECORD

A record is only evidence for the exact revision it names. This fails if
the verdict is not "pass", if the record was made on a dirty tree, if it
names a different commit than HEAD, or if any Rust source or the generated
Lean now hashes differently from what the record says was verified. A
stale record (copied from an older run, or kept after the Rust changed)
is therefore rejected rather than trusted.
"""
import hashlib
import json
import pathlib
import subprocess
import sys


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def main(path):
    rec = json.loads(pathlib.Path(path).read_text())
    errs = []
    if rec.get("gate") != "G4" or rec.get("verdict") != "pass":
        errs.append(f"verdict is {rec.get('verdict')!r}, not 'pass'")
    if rec.get("worktree_dirty"):
        errs.append("record was made on a dirty tree")
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()
    if rec.get("rust_commit") != head:
        errs.append(f"record is for {rec.get('rust_commit', '?')[:12]}, HEAD is {head[:12]}")
    for p, h in rec.get("rust_sources", {}).items():
        if not pathlib.Path(p).exists() or sha(p) != h:
            errs.append(f"{p} differs from the verified version")
    g = rec.get("generated", {})
    if not g or sha(g["path"]) != g["sha256"]:
        errs.append("generated translation differs from the verified version")
    for e in errs:
        print(f"record: {e}")
    if not errs:
        print(f"record: OK for {head[:12]} ({len(rec['theorems'])} theorems)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
