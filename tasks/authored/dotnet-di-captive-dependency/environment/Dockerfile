FROM mcr.microsoft.com/dotnet/sdk:11.0

ENV DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1

WORKDIR /app
COPY app/ /app/dispatch/
WORKDIR /app/dispatch

# Bake the xUnit v3 restore and a warm build so verification needs no network.
RUN dotnet restore tests/Dispatch.Tests/Dispatch.Tests.csproj --nologo -v q \
 && dotnet build tests/Dispatch.Tests/Dispatch.Tests.csproj -c Release --no-restore --nologo -v q
