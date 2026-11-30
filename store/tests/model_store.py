#!/usr/bin/env python3
# Stand-in for the Lean reference model (Spec/StoreModel.lean,
# Chapter 3) until the Lean toolchain runs in CI. Same protocol,
# same semantics: closed ranges, insertion order, one line out
# per line in.
import sys

store = []
for line in sys.stdin:
    w = line.split()
    try:
        n = [int(x) for x in w[1:]]
    except ValueError:
        print("error: bad number")
        continue
    if w[:1] == ["add"] and len(n) == 3:
        store.append(tuple(n))
        print("ok")
    elif w[:1] == ["scan"] and len(n) == 2:
        lo, hi = n
        if lo > hi:
            print("error: empty range")
        else:
            hits = [t for t in store if lo <= t[0] <= hi]
            print(" ".join(f"{s}:{p}:{o}" for s, p, o in hits))
    else:
        print("error: unknown command")
    sys.stdout.flush()
