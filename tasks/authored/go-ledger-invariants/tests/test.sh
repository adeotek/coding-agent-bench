#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/ledger || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export GOPROXY=off GOTOOLCHAIN=local GOFLAGS=-mod=mod GOCACHE=/tmp/gocache CGO_ENABLED=1

# Drop every agent-supplied test file so grading only runs the pristine visible
# tests plus the hidden contract tests.
find . -name '*_test.go' -delete
cp /tests/money_test.go internal/money/money_test.go
cp /tests/money_hidden_test.go internal/money/hidden_test.go
cp /tests/ledger_test.go internal/ledger/ledger_test.go
cp /tests/ledger_hidden_test.go internal/ledger/hidden_test.go
cp /tests/format_test.go internal/report/format_test.go
cp /tests/report_hidden_test.go internal/report/hidden_test.go
cp /tests/service_test.go internal/api/service_test.go
cp /tests/api_hidden_test.go internal/api/hidden_test.go
cp /tests/snapshot_test.go internal/store/snapshot_test.go
cp /tests/journal_test.go internal/audit/journal_test.go

out=$(go build ./... 2>&1) || fail "go build failed: $out"
out=$(go vet ./... 2>&1) || fail "go vet failed: $out"
out=$(go test -v -race -timeout 60s -skip 'TestHiddenBalanceIsConstantTime' ./... 2>&1) \
  || fail "go test -race failed: $out"

for t in TestStringParseRoundTrip TestSplitEven TestOpenPostBalanceStatement \
         TestFormatStatementRows TestAllocateAndPostEvenSplit TestSaveAndLoadSnapshot \
         TestJournalRendersAcceptedTransactions \
         TestHiddenParseEdges TestHiddenSplitIsExact TestHiddenSplitInvariants \
         TestHiddenSplitRejectsBadWeights TestHiddenPostRejections \
         TestHiddenStatementOrderBoundaryAndOpening \
         TestHiddenSameTransactionDoublePostingOrder TestHiddenConcurrentUseIsRaceFree \
         TestHiddenCSVMoneyAndEscaping TestHiddenAllocateAndPostInvariants; do
  grep -q -- "--- PASS: $t " <<<"$out" || fail "test $t did not run/pass: $out"
done
if grep -q "DATA RACE" <<<"$out"; then
  fail "race detector reported a data race: $out"
fi

out=$(go test -v -timeout 30s -run 'TestHiddenBalanceIsConstantTime' ./internal/ledger 2>&1) \
  || fail "balance perf test failed: $out"
grep -q -- "--- PASS: TestHiddenBalanceIsConstantTime " <<<"$out" \
  || fail "balance perf test did not run/pass: $out"

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
