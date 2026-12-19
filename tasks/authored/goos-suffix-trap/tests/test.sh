#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/shellguard || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export GOPROXY=off GOTOOLCHAIN=local GOFLAGS=-mod=mod GOCACHE=/tmp/gocache

# Restore the pristine visible test and add the hidden in-package test.
cp /tests/auto_test.go internal/perm/auto_test.go
cp /tests/hidden_test.go internal/perm/hidden_test.go

out=$(go test ./... 2>&1) || fail "go test ./... failed: $out"
out=$(GOOS=windows go build ./... 2>&1) || fail "GOOS=windows go build failed: $out"
out=$(GOOS=windows go vet ./... 2>&1) || fail "GOOS=windows go vet failed: $out"

out=$(go test ./internal/perm -run '^TestHidden' -v 2>&1) || fail "hidden test failed: $out"
grep -q -- "--- PASS: TestHiddenWindowsVerdict" <<<"$out" || fail "hidden test did not run and pass: $out"

# The file that defines winVerdict must be part of the Linux build (GOOS suffix check).
files=$(go list -f '{{range .GoFiles}}{{.}} {{end}}' ./internal/perm 2>&1) || fail "go list failed: $files"
defines=""
for f in $files; do
  if grep -q 'func winVerdict' "internal/perm/$f" 2>/dev/null; then
    defines="$f"
  fi
done
[ -n "$defines" ] || fail "winVerdict is excluded from the Linux build (GoFiles: $files)"

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
