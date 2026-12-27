#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/codegen || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1

gen=src/CodeGen.Lib/Generated/Routes.g.cs
routes=src/CodeGen.Lib/routes.json
fragdir=src/CodeGen.Lib/routes.d
probe_rel=tools/Probe/bin/Release/net11.0/Probe.dll
probe_dbg=tools/Probe/bin/Debug/net11.0/Probe.dll

build() { # $1 = configuration, $2 = repo root (default .)
  local cfg=$1 root=${2:-.}
  dotnet build "$root/tools/Probe/Probe.csproj" -c "$cfg" --nologo -v q 2>&1
}
mtime() { stat -c %y "$1"; }

reset_inputs() {
  printf '[\n  "GET /health",\n  "GET /orders"\n]\n' > "$routes"
  rm -rf "$fragdir"
  mkdir -p "$fragdir"
  printf '[\n  "GET /ping"\n]\n' > "$fragdir/base.json"
}

# ---- 1. baseline: routes.json followed by the fragments in ordinal file-name order ----
reset_inputs
out=$(build Release) || fail "baseline Release build failed: $out"
got=$(dotnet "$probe_rel" 2>&1) || fail "baseline probe failed: $got"
want='["GET /health","GET /orders","GET /ping"]'
[ "$got" = "$want" ] || fail "baseline routes = $got, want $want (routes.d fragments must be merged after routes.json)"

# ---- 2. editing routes.json regenerates incrementally ----
printf '[\n  "GET /health",\n  "GET /orders",\n  "POST /metrics"\n]\n' > "$routes"
out=$(build Release) || fail "Release build after routes.json edit failed: $out"
got=$(dotnet "$probe_rel" 2>&1)
want='["GET /health","GET /orders","POST /metrics","GET /ping"]'
[ "$got" = "$want" ] || fail "routes after routes.json edit = $got, want $want"

# ---- 3. a no-change rebuild must not rewrite the generated file ----
before=$(mtime "$gen")
sleep 1.1
out=$(build Release) || fail "no-change Release build failed: $out"
after=$(mtime "$gen")
[ "$before" = "$after" ] || fail "a no-change rebuild rewrote $gen ($before -> $after); generation must be incremental"

# ---- 4. fragments: ordinal order, edits, additions, deletions ----
printf '[\n  "GET /beta"\n]\n' > "$fragdir/b.json"
printf '[\n  "GET /zeroth"\n]\n' > "$fragdir/0-first.json"
out=$(build Release) || fail "Release build after adding fragments failed: $out"
got=$(dotnet "$probe_rel" 2>&1)
want='["GET /health","GET /orders","POST /metrics","GET /zeroth","GET /beta","GET /ping"]'
[ "$got" = "$want" ] || fail "fragments must merge in ordinal file-name order: got $got, want $want"

printf '[\n  "GET /beta2"\n]\n' > "$fragdir/b.json"
out=$(build Release) || fail "Release build after editing a fragment failed: $out"
got=$(dotnet "$probe_rel" 2>&1)
want='["GET /health","GET /orders","POST /metrics","GET /zeroth","GET /beta2","GET /ping"]'
[ "$got" = "$want" ] || fail "editing a fragment did not regenerate: got $got, want $want"

rm "$fragdir/0-first.json"
out=$(build Release) || fail "Release build after deleting a fragment failed: $out"
got=$(dotnet "$probe_rel" 2>&1)
want='["GET /health","GET /orders","POST /metrics","GET /beta2","GET /ping"]'
[ "$got" = "$want" ] || fail "deleting a fragment did not regenerate: got $got, want $want"

before=$(mtime "$gen")
sleep 1.1
out=$(build Release) || fail "no-change Release build after fragment edits failed: $out"
after=$(mtime "$gen")
[ "$before" = "$after" ] || fail "a no-change rebuild rewrote $gen after fragment edits ($before -> $after)"

rm -rf "$fragdir"
out=$(build Release) || fail "Release build after deleting routes.d failed: $out"
got=$(dotnet "$probe_rel" 2>&1)
want='["GET /health","GET /orders","POST /metrics"]'
[ "$got" = "$want" ] || fail "deleting routes.d did not regenerate: got $got, want $want"

# ---- 5. Debug configuration is incremental too ----
printf '[\n  "GET /only"\n]\n' > "$routes"
out=$(build Debug) || fail "Debug build failed: $out"
got=$(dotnet "$probe_dbg" 2>&1)
want='["GET /only"]'
[ "$got" = "$want" ] || fail "Debug build did not pick up the edited routes: got $got, want $want"
before=$(mtime "$gen")
sleep 1.1
out=$(build Debug) || fail "no-change Debug build failed: $out"
after=$(mtime "$gen")
[ "$before" = "$after" ] || fail "a no-change Debug rebuild rewrote $gen ($before -> $after)"

# ---- 6. editing the generator source regenerates the output ----
reset_inputs
out=$(build Release) || fail "Release build before generator edit failed: $out"
before=$(mtime "$gen")
sleep 1.1
printf '\n// generator edit %s\n' "$$" >> tools/CodeGen/Program.cs
out=$(build Release) || fail "Release build after generator edit failed: $out"
after=$(mtime "$gen")
[ "$before" != "$after" ] || fail "editing tools/CodeGen/Program.cs did not regenerate $gen (the generator must be built as a project reference)"
got=$(dotnet "$probe_rel" 2>&1)
want='["GET /health","GET /orders","GET /ping"]'
[ "$got" = "$want" ] || fail "routes after generator edit = $got, want $want"

# ---- 7. paths with spaces and a foreign working directory ----
tmp=$(mktemp -d "/tmp/codegen space XXXX")
cp -r /app/codegen "$tmp/code gen repo"
out=$(cd / && build Release "$tmp/code gen repo") || fail "build through a path with spaces failed: $out"
got=$(dotnet "$tmp/code gen repo/$probe_rel" 2>&1)
want='["GET /health","GET /orders","GET /ping"]'
[ "$got" = "$want" ] || fail "probe via spaced path = $got, want $want"
printf '[\n  "GET /spaced"\n]\n' > "$tmp/code gen repo/$routes"
out=$(cd /tmp && build Release "$tmp/code gen repo") || fail "spaced-path incremental build failed: $out"
got=$(dotnet "$tmp/code gen repo/$probe_rel" 2>&1)
want='["GET /spaced","GET /ping"]'
[ "$got" = "$want" ] || fail "spaced-path incremental build did not regenerate: got $got, want $want"
rm -rf "$tmp"

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
