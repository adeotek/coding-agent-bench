FROM mcr.microsoft.com/dotnet/sdk:11.0

ENV DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1

WORKDIR /app
COPY app/ /app/codegen/
WORKDIR /app/codegen

# Prebuild the generator in both configurations and warm the probe (the warm build
# generates src/CodeGen.Lib/Generated/Routes.g.cs and leaves the bin/obj caches in place).
RUN dotnet build tools/CodeGen/CodeGen.csproj -c Release --nologo -v q \
 && dotnet build tools/CodeGen/CodeGen.csproj -c Debug --nologo -v q \
 && dotnet build tools/Probe/Probe.csproj -c Release --nologo -v q \
 && dotnet build tools/Probe/Probe.csproj -c Debug --nologo -v q
