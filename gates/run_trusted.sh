#!/usr/bin/env sh
# gates/run_trusted.sh -- run a gate from the APPROVED revision's gates/.
# Usage: APPROVED_SPEC_REF=spec-approved sh gates/run_trusted.sh g1_spec_intact.sh [ARGS]
#
# The candidate tree (an agent's branch) may have edited gates/ to make a
# gate pass. This exports gates/ from the approved ref into a temporary
# directory and runs that copy, in the candidate tree. In CI, invoke the
# copy of this script that comes from the base branch, not the PR's
# (.github/workflows/gates-trusted.yml); a PR that edits this file is
# caught by G1 anyway, because gates/ is protected.
set -e
: "${APPROVED_SPEC_REF:?set to the last human-approved spec tag}"
gate=${1:?usage: run_trusted.sh GATE_SCRIPT [ARGS]}
shift
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
git archive "$APPROVED_SPEC_REF" gates | tar -x -C "$t"
echo "run_trusted: $gate from $APPROVED_SPEC_REF ($(git rev-parse --short "$APPROVED_SPEC_REF"))"
case "$gate" in
  *.sh) bash "$t/gates/$gate" "$@" ;;
  *)    sh -c "$t/gates/$gate \"\$@\"" _ "$@" ;;
esac
