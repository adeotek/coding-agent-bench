FROM mcr.microsoft.com/dotnet/sdk:11.0

ENV DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1

WORKDIR /app
COPY app/ /app/gate/
WORKDIR /app/gate

# Pre-restore the xUnit v3 packages and bake the Release outputs (the warm bin/ that
# makes the --no-build script look green after a broken build).
RUN dotnet restore tests/Gate.Tests/Gate.Tests.csproj --nologo -v q \
 && dotnet build tests/Gate.Tests/Gate.Tests.csproj -c Release --no-restore --nologo -v q
