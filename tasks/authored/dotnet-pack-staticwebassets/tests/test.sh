#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
ok=1
fail() { echo "FAIL: $*" >&2; ok=0; }

cd /app/widgets || { echo 0 > /logs/verifier/reward.txt; exit 0; }
rm -f /logs/verifier/reward.txt

export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1
export DOTNET_ROOT="${DOTNET_ROOT:-/usr/share/dotnet}"

check_nupkg() {
  local nupkg="artifacts/Widgets.Ui.0.1.0.nupkg"
  [ -f "$nupkg" ] || { fail "$1: $nupkg was not produced"; return; }
  local listing
  listing=$(unzip -Z1 "$nupkg" 2>&1) || { fail "$1: unzip failed: $listing"; return; }
  grep -qx 'staticwebassets/widget.css' <<<"$listing" || fail "$1: nupkg is missing staticwebassets/widget.css"
  grep -q '^build/' <<<"$listing" || fail "$1: nupkg is missing build/ entries"
  grep -qx 'lib/net11.0/Widgets.Ui.dll' <<<"$listing" || fail "$1: nupkg is missing the assembly"
}

# Clean tree: no bin/obj/artifacts/out.
rm -rf src/Widgets.Ui/bin src/Widgets.Ui/obj artifacts tools/consumer/bin tools/consumer/obj out

out=$(bash scripts/pack.sh 2>&1) || fail "cold pack.sh failed: $out"
check_nupkg "cold pack"

out=$(dotnet publish tools/consumer/Consumer.csproj -c Release -o out --nologo 2>&1) \
  || fail "consumer publish failed: $out"
[ -f out/wwwroot/_content/Widgets.Ui/widget.css ] \
  || fail "consumer publish is missing wwwroot/_content/Widgets.Ui/widget.css"

out=$(dotnet build src/Widgets.Ui/Widgets.Ui.csproj -c Release --nologo 2>&1) || fail "dotnet build failed: $out"
if grep -q ": warning" <<<"$out"; then
  fail "dotnet build emitted warnings: $out"
fi

# Warm tree: repack after the build above must also carry the assets.
out=$(bash scripts/pack.sh 2>&1) || fail "warm pack.sh failed: $out"
check_nupkg "warm pack"

if [ "$ok" = 1 ]; then
  echo 1 > /logs/verifier/reward.txt
  echo "verifier: PASS"
else
  echo 0 > /logs/verifier/reward.txt
  echo "verifier: FAIL"
fi
exit 0
