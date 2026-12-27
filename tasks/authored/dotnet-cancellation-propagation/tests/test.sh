#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/pipeline || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1

rm -f tests/Pipeline.Tests/*.cs
cp /tests/BatchImporterTests.cs tests/Pipeline.Tests/BatchImporterTests.cs
cp /tests/HiddenTests.cs tests/Pipeline.Tests/HiddenTests.cs

proj=tests/Pipeline.Tests/Pipeline.Tests.csproj
out=$(dotnet build "$proj" -c Release --no-restore --nologo 2>&1) || fail "dotnet build failed: $out"
out=$(dotnet test "$proj" -c Release --no-restore --no-build --nologo 2>&1) || fail "dotnet test failed: $out"
grep -q "Passed!" <<<"$out" || fail "dotnet test did not report a passing run: $out"
grep -Eq "Failed:[[:space:]]+0([^0-9]|$)" <<<"$out" || fail "test failures were reported: $out"
grep -Eq "Total:[[:space:]]+11([^0-9]|$)" <<<"$out" || fail "unexpected test count (want 11 = 4 visible + 7 hidden): $out"

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
