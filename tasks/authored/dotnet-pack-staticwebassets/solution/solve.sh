#!/bin/bash
set -euo pipefail
cd /app/widgets

# The build pass runs with packing metadata disabled, and --no-build then skips the
# static-web-assets pack targets: the package is missing staticwebassets/ and build/.
# Let pack run its own build so those targets execute.
cat > scripts/pack.sh <<'EOF'
#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

dotnet build src/Widgets.Ui/Widgets.Ui.csproj -c Release -p:IsPackable=false --nologo -v q
dotnet pack src/Widgets.Ui/Widgets.Ui.csproj -c Release -o artifacts --nologo -v q
EOF
chmod +x scripts/pack.sh
bash scripts/pack.sh
