`/app/codegen` is a .NET 11 solution with a code-generation step wired into MSBuild:

- `tools/CodeGen` — a small console generator: `CodeGen <routes.json> <output.cs>` turns a JSON
  array of route names into `Generated/Routes.g.cs`
  (`namespace CodeGen.Lib; public static class GeneratedRoutes { public static readonly string[] Names = ... }`).
  It is prebuilt in both Debug and Release (no network; the generator has no packages).
- `src/CodeGen.Lib` — a library whose `CodeGen.Lib.csproj` runs the generator before compiling to
  produce `Generated/Routes.g.cs` from `src/CodeGen.Lib/routes.json`. `Router.Routes` exposes the
  generated list.
- `tools/Probe` — a console app referencing `CodeGen.Lib` that prints `Router.Routes` as JSON.

The first build works, but the generation target is wrong: it is conditioned on the generated file
not existing (`Condition="!Exists(...)"`) instead of being driven by its inputs and outputs, so
editing `routes.json` and rebuilding incrementally (no clean) leaves the stale generated code
compiled in.

Fix the MSBuild wiring so generation is incremental and correct:

- Editing `routes.json` and running an incremental build (`dotnet build <project> -c Release
  --no-restore`, no clean) regenerates `Generated/Routes.g.cs` and the probe prints the new routes.
- A second build with no change keeps the correct output (and does not break anything).
- The same holds for a Debug build: an edited `routes.json` is picked up.
- The first build from a clean tree still works, and the generated file keeps its namespace/type
  shape (`CodeGen.Lib.GeneratedRoutes.Names`) and the generator's two-argument CLI.
- The build must stay offline (`--no-restore` works; add no NuGet packages) and must not depend on
  the current working directory.

Keep the project layout, project names, public API (`CodeGen.Lib.Router`, `GeneratedRoutes.Names`)
and the generator CLI exactly as they are. Do not change `tools/Probe`. The verifier performs its
own incremental builds; it does not run unit tests.
