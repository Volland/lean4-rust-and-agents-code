#!/usr/bin/env python3
"""G1/G5 helper: fail unless every key theorem reports only allowed axioms.

Usage: axiom_allowlist.py AXIOMS_OUTPUT AXIOMS_LEAN

AXIOMS_LEAN is Audit/Axioms.lean, one `#print axioms NAME` per key theorem.
AXIOMS_OUTPUT is what Lean printed for that file.

Fails closed: a theorem with no matching report line (renamed, deleted,
or a changed output format) is an error, and so is an empty theorem list.
"""
import re
import sys

ALLOWED = {"propext", "Classical.choice", "Quot.sound"}


def expected(lean_src):
    return re.findall(r"^\s*#print\s+axioms\s+(\S+)", lean_src, re.M)


def reports(text):
    found = {}
    for m in re.finditer(r"'([^']+)' depends on axioms: \[([^\]]*)\]", text):
        found[m.group(1)] = {a.strip() for a in m.group(2).split(",")}
    for m in re.finditer(r"'([^']+)' does not depend on any axioms", text):
        found[m.group(1)] = set()
    return found


def check(text, lean_src):
    names = expected(lean_src)
    if not names:
        return ["no `#print axioms` lines in the audit file"]
    found = reports(text)
    errors = []
    for name in names:
        short = name.split(".")[-1]
        hit = found.get(name)
        if hit is None:  # Lean may print the name without its namespace
            hit = next((v for k, v in found.items()
                        if k == short or k.endswith("." + short)), None)
        if hit is None:
            errors.append(f"{name}: no axiom report (missing or renamed?)")
        elif hit - ALLOWED:
            errors.append(f"{name} uses {', '.join(sorted(hit - ALLOWED))}")
    return errors


if __name__ == "__main__":
    out = open(sys.argv[1]).read()
    src = open(sys.argv[2]).read()
    errs = check(out, src)
    for e in errs:
        print(f"axioms: {e}")
    sys.exit(1 if errs else 0)
