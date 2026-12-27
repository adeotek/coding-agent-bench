#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/sessioncache || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export GOPROXY=off GOTOOLCHAIN=local GOFLAGS=-mod=mod GOCACHE=/tmp/gocache CGO_ENABLED=1

# Drop every agent-supplied test file so grading only runs the pristine visible
# tests plus the hidden contract tests.
find . -name '*_test.go' -delete
cp /tests/cache_test.go internal/cache/cache_test.go
cp /tests/hidden_test.go internal/cache/hidden_test.go

out=$(go vet ./... 2>&1) || fail "go vet failed: $out"
out=$(go test -v -race -timeout 40s -skip 'TestHiddenPerf' ./internal/cache 2>&1) \
  || fail "go test -race failed: $out"
for t in TestSetGetAndTTL TestDeleteReportsRemoval TestPeekReturnsLiveValue \
         TestHiddenEvictionCountersTimeline TestHiddenLRUEvictionOrder \
         TestHiddenConcurrentExactCounters TestHiddenConcurrentEvictionStress; do
  grep -q -- "--- PASS: $t " <<<"$out" || fail "test $t did not run/pass: $out"
done
if grep -q "DATA RACE" <<<"$out"; then
  fail "race detector reported a data race: $out"
fi

out=$(go test -v -timeout 20s -run 'TestHiddenPerf' ./internal/cache 2>&1) \
  || fail "perf test failed: $out"
grep -q -- "--- PASS: TestHiddenPerf " <<<"$out" || fail "perf test did not run/pass: $out"

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
