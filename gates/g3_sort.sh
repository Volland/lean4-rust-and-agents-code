#!/usr/bin/env sh
# gates/g3_sort.sh -- G3: check every sort answer with the Lean checker.
# Usage: sh gates/g3_sort.sh ENGINE [N]
# The gate chooses each input and passes it to the checker itself;
# the engine never gets to say what it was asked.
# Fails closed: an engine that crashes, hangs (G3_TIMEOUT seconds, default
# 10) or prints more than one line is rejected, and so is a checker that
# exits with anything but 0.
set -e
engine=${1:?usage: g3_sort.sh ENGINE [N]}
n=${2:-200}
limit=${G3_TIMEOUT:-10}
checker=.lake/build/bin/check-sort
# Build the checker from this tree's Spec/ (G1 has already checked that it
# is the approved Spec/). Delete the binary first: Lake trusts its trace
# files and does NOT notice an output that was replaced after the build
# (gates/tests/adversarial.sh, case g3_fake_checker). The rest of .lake/
# is still trusted; in CI it starts empty.
rm -f "$checker"
lake build check-sort >/dev/null
# Record exactly which binaries were trusted for this run.
for b in "$checker" "$engine"; do
  printf 'G3 binary: %s sha256=%s\n' "$b" \
    "$(shasum -a 256 "$b" 2>/dev/null | cut -d' ' -f1 || sha256sum "$b" | cut -d' ' -f1)"
done
# Portable timeout (perl is on macOS and every CI image).
with_timeout() { perl -e 'alarm shift; exec @ARGV or exit 127' "$limit" "$@"; }
i=0
while [ "$i" -lt "$n" ]; do
  # Small values on purpose: duplicates must be common.
  in=$(awk -v s="$i" 'BEGIN { srand(s); k = 1 + int(rand() * 12);
    for (j = 0; j < k; j++) printf "%s%d", (j ? " " : ""), int(rand() * 10) }')
  if ! out=$(printf '%s\n' "$in" | with_timeout "$engine"); then
    echo "G3 rejected: engine failed or timed out on input [$in]"
    exit 1
  fi
  if ! printf '%s\n%s\n' "$in" "$out" | with_timeout "$checker"; then
    echo "G3 rejected: input [$in], engine said [$out]"
    exit 1
  fi
  i=$((i + 1))
done
echo "G3 OK: $n answers accepted"
