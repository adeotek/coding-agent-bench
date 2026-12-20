#!/bin/bash
cd "$(dirname "$0")/.."
dotnet test tests/Gate.Tests/Gate.Tests.csproj -c Release --no-build --no-restore --nologo
