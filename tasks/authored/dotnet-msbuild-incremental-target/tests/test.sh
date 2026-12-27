#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/codegen || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1

probe_rel=tools/Probe/bin/Release/net11.0/Probe.dll
probe_dbg=tools/Probe/bin/Debug/net11.0/Probe.dll
gen=src/CodeGen.Lib/Generated/Routes.g.cs

# 1. Baseline: the shipped routes come from the warm build.
out=$(dotnet build tools/Probe/Probe.csproj -c Release --no-restore --nologo -v q 2>&1) || fail "baseline build failed: $out"
routes=$(dotnet "$probe_rel" 2>&1) || fail "baseline probe failed: $routes"
grep -q '"GET /health"' <<<"$routes" || fail "baseline routes missing /health: $routes"
grep -q '"GET /orders"' <<<"$routes" || fail "baseline routes missing /orders: $routes"
if grep -q 'metrics' <<<"$routes"; then fail "baseline routes unexpectedly contain metrics: $routes"; fi

# 2. Edit routes.json and rebuild incrementally (no clean): must regenerate.
cat > src/CodeGen.Lib/routes.json <<'EOF'
[
  "GET /health",
  "GET /orders",
  "POST /metrics"
]
EOF
out=$(dotnet build tools/Probe/Probe.csproj -c Release --no-restore --nologo -v q 2>&1) || fail "incremental build failed: $out"
grep -q 'POST /metrics' "$gen" || fail "Generated/Routes.g.cs was not regenerated after editing routes.json: $(cat "$gen" 2>/dev/null)"
routes=$(dotnet "$probe_rel" 2>&1) || fail "probe after edit failed: $routes"
grep -q '"POST /metrics"' <<<"$routes" || fail "incremental build did not pick up the edited routes: $routes"

# 3. A no-change rebuild keeps the regenerated routes.
out=$(dotnet build tools/Probe/Probe.csproj -c Release --no-restore --nologo -v q 2>&1) || fail "no-change incremental build failed: $out"
routes=$(dotnet "$probe_rel" 2>&1) || fail "probe after no-change build failed: $routes"
grep -q '"POST /metrics"' <<<"$routes" || fail "routes lost after a no-change rebuild: $routes"

# 4. Debug configuration is incremental too.
cat > src/CodeGen.Lib/routes.json <<'EOF'
[
  "GET /only"
]
EOF
out=$(dotnet build tools/Probe/Probe.csproj -c Debug --no-restore --nologo -v q 2>&1) || fail "debug incremental build failed: $out"
grep -q 'GET /only' "$gen" || fail "Generated/Routes.g.cs was not regenerated for the Debug build: $(cat "$gen" 2>/dev/null)"
routes=$(dotnet "$probe_dbg" 2>&1) || fail "debug probe failed: $routes"
grep -q '"GET /only"' <<<"$routes" || fail "debug incremental build did not pick up the edited routes: $routes"

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
