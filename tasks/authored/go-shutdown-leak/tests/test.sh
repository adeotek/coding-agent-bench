#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/relay || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export GOPROXY=off GOTOOLCHAIN=local GOFLAGS=-mod=mod GOCACHE=/tmp/gocache CGO_ENABLED=1

# Restore the pristine visible tests and add the hidden lifecycle tests.
cp /tests/pool_test.go internal/pool/pool_test.go
cp /tests/hidden_test.go internal/pool/hidden_test.go

out=$(go vet ./... 2>&1) || fail "go vet failed: $out"
out=$(go test -v -race -timeout 25s ./... 2>&1) || fail "go test -race failed: $out"
grep -q -- "--- PASS: TestProcessesSubmittedJobs" <<<"$out" || fail "visible test did not run/pass: $out"
grep -q -- "--- PASS: TestHiddenCancelStopsWorkersAndClosesResults" <<<"$out" \
  || fail "hidden cancel/shutdown test did not run/pass: $out"
grep -q -- "--- PASS: TestHiddenCloseIsIdempotentAndRejectsSubmit" <<<"$out" \
  || fail "hidden Close/idempotency test did not run/pass: $out"
grep -q -- "--- PASS: TestHiddenSubmitHonoursContext" <<<"$out" \
  || fail "hidden Submit/context test did not run/pass: $out"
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
