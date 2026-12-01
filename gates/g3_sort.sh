#!/usr/bin/env sh
# gates/g3_sort.sh -- G3: check every sort answer with the Lean checker.
# Usage: sh gates/g3_sort.sh ENGINE [N]
# The gate chooses each input and passes it to the checker itself;
# the engine never gets to say what it was asked.
set -e
engine=${1:?usage: g3_sort.sh ENGINE [N]}
n=${2:-200}
checker=.lake/build/bin/check-sort
i=0
while [ "$i" -lt "$n" ]; do
  # Small values on purpose: duplicates must be common.
  in=$(awk -v s="$i" 'BEGIN { srand(s); k = 1 + int(rand() * 12);
    for (j = 0; j < k; j++) printf "%s%d", (j ? " " : ""), int(rand() * 10) }')
  out=$(printf '%s\n' "$in" | "$engine")
  if ! printf '%s\n%s\n' "$in" "$out" | "$checker"; then
    echo "G3 rejected: input [$in], engine said [$out]"
    exit 1
  fi
  i=$((i + 1))
done
echo "G3 OK: $n answers accepted"
