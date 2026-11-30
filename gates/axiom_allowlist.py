#!/usr/bin/env python3
"""G1 helper: fail if any theorem depends on an axiom outside
the allowlist. Input: the output of `#print axioms` lines."""
import re, sys

ALLOWED = {"propext", "Classical.choice", "Quot.sound"}

def check(text):
    bad = []
    pat = r"'([^']+)' depends on axioms: \[([^\]]*)\]"
    for m in re.finditer(pat, text):
        name, axs = m.group(1), m.group(2)
        extra = {a.strip() for a in axs.split(",")} - ALLOWED
        if extra:
            bad.append((name, sorted(extra)))
    return bad

if __name__ == "__main__":
    bad = check(open(sys.argv[1]).read())
    for name, extra in bad:
        print(f"G1: {name} uses {', '.join(extra)}")
    sys.exit(1 if bad else 0)
