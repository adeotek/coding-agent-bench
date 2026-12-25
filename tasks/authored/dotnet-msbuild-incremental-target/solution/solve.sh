#!/bin/bash
set -euo pipefail

# Drive the generator from MSBuild's incremental inputs/outputs comparison instead
# of skipping whenever the generated file already exists.
cat > /app/codegen/src/CodeGen.Lib/CodeGen.Lib.csproj <<'EOF'
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net11.0</TargetFramework>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <TreatWarningsAsErrors>true</TreatWarningsAsErrors>
  </PropertyGroup>
  <PropertyGroup>
    <RoutesFile>$(MSBuildProjectDirectory)/routes.json</RoutesFile>
    <GeneratedFile>$(MSBuildProjectDirectory)/Generated/Routes.g.cs</GeneratedFile>
    <GeneratorDll>$(MSBuildProjectDirectory)/../../tools/CodeGen/bin/$(Configuration)/net11.0/CodeGen.dll</GeneratorDll>
  </PropertyGroup>
  <ItemGroup>
    <Compile Remove="Generated/**/*.cs" />
    <Compile Include="Generated/Routes.g.cs" />
  </ItemGroup>
  <Target Name="GenerateRoutes" BeforeTargets="BeforeCompile"
          Inputs="$(RoutesFile)" Outputs="$(GeneratedFile)">
    <Exec Command="dotnet &quot;$(GeneratorDll)&quot; &quot;$(RoutesFile)&quot; &quot;$(GeneratedFile)&quot;" />
  </Target>
</Project>
EOF

cd /app/codegen
dotnet build tools/Probe/Probe.csproj -c Release --no-restore --nologo -v q
