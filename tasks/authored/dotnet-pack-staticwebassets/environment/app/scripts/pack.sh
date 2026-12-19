#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

# Compile-only pass (packing metadata disabled), then pack from the build output.
dotnet build src/Widgets.Ui/Widgets.Ui.csproj -c Release -p:IsPackable=false --nologo -v q
dotnet pack src/Widgets.Ui/Widgets.Ui.csproj -c Release -o artifacts --no-build --nologo -v q
