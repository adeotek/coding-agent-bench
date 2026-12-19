#!/bin/bash
set -euo pipefail
cd /app/gate

# Build first and let its failure stop the gate; only then run the freshly built tests.
cat > scripts/test.sh <<'EOF'
#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
dotnet build tests/Gate.Tests/Gate.Tests.csproj -c Release --no-restore --nologo
dotnet test tests/Gate.Tests/Gate.Tests.csproj -c Release --no-build --no-restore --nologo
EOF
chmod +x scripts/test.sh
bash scripts/test.sh
