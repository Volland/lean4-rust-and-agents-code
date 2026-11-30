# gates/diff_gate.py -- G2 differential gate:
# the Rust engine against the Lean reference model.
# Usage: diff_gate.py MODEL IMPL [N] [SEED] [MAX_VALUE]
import random, subprocess, sys

def run(exe, xs):
    """Send one line of numbers to exe; return its tokens."""
    line = " ".join(map(str, xs)) + "\n"
    out = subprocess.run([exe], input=line, text=True,
                         capture_output=True, check=True)
    return out.stdout.split()

def shrink(model, impl, xs):
    """Drop elements one at a time while they still differ."""
    i = 0
    while i < len(xs):
        cand = xs[:i] + xs[i + 1:]
        if cand and run(model, cand) != run(impl, cand):
            xs = cand
        else:
            i += 1
    return xs

def report(gate, xs, expected, actual):
    print(f"{gate} on input: {xs}")
    print("  model :", " ".join(expected))
    print("  agent :", " ".join(actual))

def main(model, impl, n=500, seed=0, max_value=9):
    rng = random.Random(seed)
    for _ in range(n):
        # Small range on purpose: duplicates must be common.
        size = rng.randint(1, 12)
        xs = [rng.randint(0, max_value) for _ in range(size)]
        if run(model, xs) != run(impl, xs):
            small = shrink(model, impl, xs)
            report("G2 differential mismatch", small,
                   run(model, small), run(impl, small))
            sys.exit(1)
    print(f"G2 OK: {n} inputs agree "
          f"(seed={seed}, max_value={max_value})")

if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], *(int(x) for x in a[3:6]))
