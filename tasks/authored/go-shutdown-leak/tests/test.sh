#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/relay || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export GOPROXY=off GOTOOLCHAIN=local GOFLAGS=-mod=mod GOCACHE=/tmp/gocache CGO_ENABLED=1

# Drop every agent-supplied test file so grading only runs the pristine visible
# tests plus the hidden contract tests (a leftover agent test must not break the
# package build or the run).
find . -name '*_test.go' -delete
cp /tests/pool_test.go internal/pool/pool_test.go
cp /tests/hidden_test.go internal/pool/hidden_test.go

out=$(go vet ./... 2>&1) || fail "go vet failed: $out"
out=$(go test -v -race -timeout 45s ./... 2>&1) || fail "go test -race failed: $out"
grep -q -- "--- PASS: TestProcessesSubmittedJobs" <<<"$out" || fail "visible test did not run/pass: $out"
for t in TestHiddenResultsPreserveSubmissionOrder \
         TestHiddenCancelStopsWorkersAndClosesResults \
         TestHiddenCloseIsIdempotentAndRejectsSubmit \
         TestHiddenSubmitHonoursContext \
         TestHiddenCloseFromWorkDoesNotDeadlock; do
  grep -q -- "--- PASS: $t " <<<"$out" || fail "hidden test $t did not run/pass: $out"
done
if grep -q "DATA RACE" <<<"$out"; then
  fail "race detector reported a data race: $out"
fi

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
