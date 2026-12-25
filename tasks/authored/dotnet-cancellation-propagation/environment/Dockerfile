FROM mcr.microsoft.com/dotnet/sdk:11.0

ENV DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1

WORKDIR /app
COPY app/ /app/pipeline/
WORKDIR /app/pipeline

# Bake the xUnit v3 restore and a warm build so verification needs no network.
RUN dotnet restore tests/Pipeline.Tests/Pipeline.Tests.csproj --nologo -v q \
 && dotnet build tests/Pipeline.Tests/Pipeline.Tests.csproj -c Release --no-restore --nologo -v q
