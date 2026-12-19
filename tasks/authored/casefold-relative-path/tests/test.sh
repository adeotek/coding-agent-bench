#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/pathfold || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export GOPROXY=off GOTOOLCHAIN=local GOFLAGS=-mod=mod GOCACHE=/tmp/gocache

cp /tests/pathfold_test.go pathfold_test.go
cp /tests/hidden_test.go hidden_test.go

out=$(go test ./... 2>&1) || fail "go test ./... failed: $out"
out=$(go test -run '^TestHidden' -v ./... 2>&1) || fail "hidden tests failed: $out"
grep -q -- "--- PASS: TestHiddenUnicodeFoldTable" <<<"$out" || fail "hidden unicode table did not run/pass: $out"
grep -q -- "--- PASS: TestHiddenAsciiDifferential" <<<"$out" || fail "hidden ASCII differential did not run/pass: $out"

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
