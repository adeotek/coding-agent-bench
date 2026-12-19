#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/journal || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export GOPROXY=off GOTOOLCHAIN=local GOFLAGS=-mod=mod GOCACHE=/tmp/gocache CGO_ENABLED=1

cp /tests/lock_test.go internal/lock/lock_test.go
cp /tests/hidden_test.go internal/lock/hidden_test.go

out=$(go test ./... 2>&1) || fail "go test ./... failed: $out"
out=$(go test -race -run '^TestHidden' -v ./internal/lock 2>&1) || fail "hidden cross-process stress failed under -race: $out"
grep -q -- "--- PASS: TestHiddenStressAcrossProcesses" <<<"$out" || fail "hidden stress did not run/pass: $out"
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
