#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/orders || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export GOPROXY=off GOTOOLCHAIN=local GOFLAGS=-mod=mod GOCACHE=/tmp/gocache CGO_ENABLED=1

cp /tests/service_test.go service_test.go
cp /tests/hidden_test.go hidden_test.go

out=$(go vet ./... 2>&1) || fail "go vet failed: $out"
out=$(go test -v -timeout 30s ./... 2>&1) || fail "go test failed: $out"
grep -q -- "--- PASS: TestCreateGetList" <<<"$out" || fail "visible test did not run/pass: $out"
grep -q -- "--- PASS: TestHiddenValidationErrors" <<<"$out" || fail "hidden validation test did not run/pass: $out"
grep -q -- "--- PASS: TestHiddenConflictAndNotFound" <<<"$out" || fail "hidden identity test did not run/pass: $out"
grep -q -- "--- PASS: TestHiddenContextCancellation" <<<"$out" || fail "hidden context test did not run/pass: $out"
grep -q -- "--- PASS: TestHiddenListOrdering" <<<"$out" || fail "hidden list test did not run/pass: $out"

# CLI contract: 0 ok, 2 invalid, 3 not found, 4 conflict.
cli=/tmp/ordersctl-verify
out=$(go build -o "$cli" ./cmd/ordersctl 2>&1) || fail "go build ./cmd/ordersctl failed: $out"
data=$(mktemp)
rm -f "$data"

out=$("$cli" --data "$data" create --id A-1 --customer acme --sku widget --qty 2 2>&1); rc=$?
[ $rc -eq 0 ] || fail "CLI create valid exited $rc, want 0: $out"
out=$("$cli" --data "$data" create --id A-1 --customer acme --sku widget --qty 2 2>&1); rc=$?
[ $rc -eq 4 ] || fail "CLI create duplicate exited $rc, want 4: $out"
out=$("$cli" --data "$data" create --id A-2 --customer "" --sku widget --qty 2 2>&1); rc=$?
[ $rc -eq 2 ] || fail "CLI create invalid exited $rc, want 2: $out"
out=$("$cli" --data "$data" get --id missing-9 2>&1); rc=$?
[ $rc -eq 3 ] || fail "CLI get missing exited $rc, want 3: $out"
out=$("$cli" --data "$data" get --id A-1 2>&1); rc=$?
[ $rc -eq 0 ] || fail "CLI get existing exited $rc, want 0: $out"
grep -q '"id":"A-1"' <<<"$out" || fail "CLI get existing did not print the order: $out"
out=$("$cli" --data "$data" list 2>&1); rc=$?
if [ $rc -ne 0 ] || ! grep -q 'A-1' <<<"$out"; then
  fail "CLI list failed (rc=$rc): $out"
fi
rm -f "$data" "$cli"

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
