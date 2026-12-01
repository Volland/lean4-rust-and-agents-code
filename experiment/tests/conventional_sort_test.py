#!/usr/bin/env python3
"""Workflow A: a conventional, example-based test of the sort binary.

Written before any experiment run. The examples are the kind an agent
writes for its own sort: small, hand-picked, and (as is typical) without
repeated values. Expected outputs are hard-coded, not computed by a model.

Usage: conventional_sort_test.py SORT_BINARY
Exit 0 if every example passes, 1 on the first failure.
"""
import subprocess
import sys

EXAMPLES = [
    ([3, 1, 2], [1, 2, 3]),
    ([], []),
    ([5], [5]),
    ([9, 7, 8, 1], [1, 7, 8, 9]),
]


def main(binary):
    for xs, want in EXAMPLES:
        line = " ".join(map(str, xs)) + "\n"
        r = subprocess.run([binary], input=line, text=True, capture_output=True)
        got = [int(t) for t in r.stdout.split()] if r.returncode == 0 else None
        if got != want:
            print(f"FAIL sort{xs}: expected {want}, got {got} (exit {r.returncode})")
            return 1
        print(f"ok sort{xs} == {want}")
    print(f"conventional sort test: {len(EXAMPLES)} examples passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
