#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/cronsched || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export GOPROXY=off GOTOOLCHAIN=local GOFLAGS=-mod=mod GOCACHE=/tmp/gocache CGO_ENABLED=1

find . -name '*_test.go' -delete
cp /tests/cronsched_test.go cronsched_test.go
cp /tests/hidden_test.go hidden_test.go

out=$(go vet ./... 2>&1) || fail "go vet failed: $out"
out=$(go test -v -timeout 90s ./... 2>&1) || fail "go test failed: $out"
for t in TestParseAndNextStepList TestWeekdayRange TestParseRejectsGarbage \
         TestHiddenParseErrors TestHiddenParseFormsAndNext TestHiddenDomDowOrRule \
         TestHiddenDSTSpringForward TestHiddenDSTFallBack \
         TestHiddenStrictAfterAndSubMinute TestHiddenMacros \
         TestHiddenImpossibleAndLeapDates TestHiddenPerfManyOccurrences; do
  grep -q -- "--- PASS: $t " <<<"$out" || fail "test $t did not run/pass: $out"
done

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
