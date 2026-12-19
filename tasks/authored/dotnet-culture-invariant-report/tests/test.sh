#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/reports || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1

cp /tests/SummaryTests.cs tests/Reports.Tests/SummaryTests.cs
cp /tests/HiddenTests.cs tests/Reports.Tests/HiddenTests.cs

proj=tests/Reports.Tests/Reports.Tests.csproj
out=$(dotnet test "$proj" -c Release --no-restore --nologo 2>&1) || fail "dotnet test failed: $out"
grep -q "Passed!" <<<"$out" || fail "dotnet test did not report a passing run: $out"
grep -Eq "Failed:[[:space:]]+0([^0-9]|$)" <<<"$out" || fail "test failures were reported: $out"
grep -Eq "Total:[[:space:]]+8([^0-9]|$)" <<<"$out" || fail "unexpected test count (want 8 = 4 visible + 4 hidden): $out"

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
