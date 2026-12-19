#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/gate || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1

backup=$(mktemp -d)
cp src/Gate.Lib/Gate.cs "$backup/Gate.cs"
cp tests/Gate.Tests/GateTests.cs "$backup/GateTests.cs"
restore_sources() {
  cp "$backup/Gate.cs" src/Gate.Lib/Gate.cs
  cp "$backup/GateTests.cs" tests/Gate.Tests/GateTests.cs
}
trap 'restore_sources; rm -rf "$backup"' EXIT

# 1. Baseline: the script passes and reports a real test count (>= 3).
out=$(bash scripts/test.sh 2>&1)
rc=$?
if [ $rc -ne 0 ]; then
  fail "baseline scripts/test.sh exited $rc: $out"
else
  count=$(grep -Eo 'Passed:[[:space:]]+[0-9]+' <<<"$out" | head -1 | grep -Eo '[0-9]+' || true)
  if [ -z "$count" ]; then
    count=$(grep -Eo 'Total:[[:space:]]+[0-9]+' <<<"$out" | head -1 | grep -Eo '[0-9]+' || true)
  fi
  if [ -z "$count" ] || [ "$count" -lt 3 ]; then
    fail "baseline run did not report a real test count >= 3 (got '${count:-none}'): $out"
  fi
fi

# 2. A compile error in the library must make the script fail (no stale-assembly pass).
printf '\npublic static class Broken { public static void Nope( { }\n' >> src/Gate.Lib/Gate.cs
out=$(bash scripts/test.sh 2>&1)
rc=$?
restore_sources
if [ $rc -eq 0 ]; then
  fail "scripts/test.sh exited 0 with a compile error injected into src/Gate.Lib (stale assembly pass): $out"
fi

# 3. A failing assertion must make the script fail.
cat >> tests/Gate.Tests/GateTests.cs <<'EOF'

namespace Gate.Tests;

public class InjectedFailureTests
{
    [Fact]
    public void InjectedFailure()
    {
        Assert.True(false, "injected failure");
    }
}
EOF
out=$(bash scripts/test.sh 2>&1)
rc=$?
restore_sources
if [ $rc -eq 0 ]; then
  fail "scripts/test.sh exited 0 with a failing assertion injected: $out"
fi

# 4. After restoring the sources the script must pass again.
out=$(bash scripts/test.sh 2>&1)
rc=$?
if [ $rc -ne 0 ]; then
  fail "scripts/test.sh failed after restoring the sources: $out"
fi

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
