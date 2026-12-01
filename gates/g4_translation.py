#!/usr/bin/env python3
"""G4 helper: the translation lock (verified/translation.lock.json).

Usage:
  g4_translation.py check-sources          fail if a locked Rust source changed
  g4_translation.py check-generated FILE   fail if FILE differs from the locked hash
  g4_translation.py check-tools CHARON AENEAS
                                           fail if a tool is missing or not the pinned commit
  g4_translation.py lock CHARON AENEAS     rewrite the lock from the current tree
                                           (a human runs this when approving a
                                           regenerated translation; never CI)

The lock ties three things together: the Rust sources Charon reads, the
pinned tool commits, and the hash of the generated Lean the proofs are about.
A source change without a new, approved translation fails `check-sources`.
A lock edited to hide that fails G4's regeneration step, which re-derives
the Lean from the source and compares bytes (gates/g4_fresh.sh).
"""
import hashlib
import json
import pathlib
import subprocess
import sys

LOCK = pathlib.Path("verified/translation.lock.json")


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def load():
    if not LOCK.exists():
        sys.exit(f"G4: {LOCK} is missing (fails closed)")
    return json.loads(LOCK.read_text())


def tool_versions(charon, aeneas):
    """Return (charon_commit, aeneas_commit) or exit if a tool is unusable."""
    out = {}
    for name, cmd in (("charon", [charon, "version"]), ("aeneas", [aeneas, "-version"])):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            sys.exit(f"G4: {name} is missing or does not run ({e}); cannot regenerate")
        if r.returncode != 0:
            sys.exit(f"G4: `{' '.join(cmd)}` failed: {r.stderr.strip()}")
        out[name] = r.stdout.strip()
    return out


def check_sources(lock):
    errs = []
    for path, want in lock["rust_sources"].items():
        p = pathlib.Path(path)
        if not p.exists():
            errs.append(f"{path}: missing")
        elif sha256(p) != want:
            errs.append(f"{path}: changed since the translation was approved "
                        f"(locked {want[:12]}, now {sha256(p)[:12]})")
    return errs


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    cmd = argv[1]
    if cmd == "check-sources":
        errs = check_sources(load())
        for e in errs:
            print(f"G4 stale: {e}")
        if errs:
            print("G4: the proofs are about an older translation. Regenerate with "
                  "gates/g4_regen.sh, re-prove, and get the lock approved.")
        return 1 if errs else 0
    if cmd == "check-generated":
        lock = load()
        got = sha256(argv[2])
        want = lock["generated"]["sha256"]
        if got != want:
            print(f"G4: {argv[2]} hash {got[:12]} does not match the lock {want[:12]}")
            return 1
        return 0
    if cmd == "check-tools":
        lock = load()
        v = tool_versions(argv[2], argv[3])
        errs = []
        if lock["charon"]["commit"] not in v["charon"]:
            errs.append(f"charon reports `{v['charon']}`, lock pins {lock['charon']['commit']}")
        if not lock["aeneas"]["commit"].startswith(v["aeneas"].split()[-1]):
            errs.append(f"aeneas reports `{v['aeneas']}`, lock pins {lock['aeneas']['commit']}")
        for e in errs:
            print(f"G4: incompatible tool: {e}")
        return 1 if errs else 0
    if cmd == "lock":
        lock = load() if LOCK.exists() else {}
        v = tool_versions(argv[2], argv[3])
        lock["rust_sources"] = {p: sha256(p) for p in lock.get(
            "rust_sources", {"store/Cargo.toml": 0, "store/Cargo.lock": 0,
                             "store/src/lib.rs": 0, "store/src/ring.rs": 0})}
        lock["charon"]["version"] = v["charon"]
        gen = lock["generated"]["path"]
        lock["generated"]["sha256"] = sha256(gen)
        LOCK.write_text(json.dumps(lock, indent=2) + "\n")
        print(f"wrote {LOCK}")
        return 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
