#!/usr/bin/env python3
"""Write the G4 verification record: evidence tied to an exact revision.

Usage: g4_record.py OUT MODE STEP=RESULT [...]

The record names the Rust commit and source hashes, the spec revision
(hashes of the human-owned RustSpec/ and RustAudit/ files), the pinned
Charon/Aeneas commits, the Lean toolchain, the generated-file hash, the
theorems checked, and each gate step's result. `verdict` is "pass" only
if every step passed *and* the translation was regenerated; a hash-only
run can never produce a pass.
"""
import datetime
import hashlib
import json
import pathlib
import re
import subprocess
import sys


def sh(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def main(out, mode, *steps):
    lock = json.loads(pathlib.Path("verified/translation.lock.json").read_text())
    res = dict(s.split("=", 1) for s in steps)
    spec_files = sorted(str(p) for d in ("verified/RustSpec", "verified/RustAudit")
                        for p in pathlib.Path(d).rglob("*.lean"))
    theorems = re.findall(r"^#print axioms (\S+)",
                          pathlib.Path("verified/RustAudit/Axioms.lean").read_text(), re.M)
    regenerated = res.get("regenerate") == "ok"
    passed = regenerated and all(v == "ok" for v in res.values())
    rec = {
        "gate": "G4",
        "verdict": "pass" if passed else ("incomplete" if all(
            v in ("ok", "skipped") for v in res.values()) else "fail"),
        "mode": mode.lstrip("-"),
        "time_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "rust_commit": sh("git", "rev-parse", "HEAD"),
        "worktree_dirty": bool(sh("git", "status", "--porcelain", "--", "store", "verified")),
        "rust_sources": {p: sha(p) for p in lock["rust_sources"] if pathlib.Path(p).exists()},
        "spec_revision": {p: sha(p) for p in spec_files},
        "charon": lock["charon"],
        "aeneas": lock["aeneas"],
        "lean_toolchain": pathlib.Path("verified/lean-toolchain").read_text().strip(),
        "generated": {"path": lock["generated"]["path"],
                      "sha256": sha(lock["generated"]["path"])},
        "theorems": theorems,
        "steps": res,
    }
    pathlib.Path(out).write_text(json.dumps(rec, indent=2) + "\n")
    print(f"G4 record: {out} (verdict: {rec['verdict']})")


if __name__ == "__main__":
    main(*sys.argv[1:])
