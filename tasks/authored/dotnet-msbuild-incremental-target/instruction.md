`/app/codegen` is a .NET 11 solution with a code-generation step wired into MSBuild:

- `tools/CodeGen` — a small console generator, currently `CodeGen <routes.json> <output.cs>`,
  that turns a JSON array of route names into `Generated/Routes.g.cs`
  (`namespace CodeGen.Lib; public static class GeneratedRoutes { public static readonly string[] Names = ...; }`).
- `src/CodeGen.Lib` — a library whose `CodeGen.Lib.csproj` runs the generator before compiling to
  produce `Generated/Routes.g.cs` from `src/CodeGen.Lib/routes.json`. `Router.Routes` exposes the
  generated list.
- `tools/Probe` — a console app referencing `CodeGen.Lib` that prints `Router.Routes` as JSON
  (`["a","b"]`).

The first build works, but the generation wiring is wrong: the target is conditioned on the
generated file not existing (`Condition="!Exists(...)"`) instead of being driven by its inputs and
outputs, so editing `routes.json` and rebuilding incrementally (no clean) leaves the stale
generated code compiled in. It also ignores the `routes.d/` fragment directory next to
`routes.json`, assumes the generator binary was built by someone else, and breaks when the
repository path contains spaces.

Make the generation incremental and complete:

**Generator CLI** — keep the two-argument form and add an optional third argument:
`CodeGen <routes.json> <output.cs> [<fragment-dir>]`. With a fragment directory, every `*.json`
file in it is read as a JSON array of strings and appended after the entries of `routes.json`, in
ordinal order of file name (`0-first.json`, `b.json`, `base.json`, ...). A missing third argument
or a directory that does not exist means "no fragments". Invalid JSON or a wrong argument count
exits non-zero. The generated namespace/type shape (`CodeGen.Lib.GeneratedRoutes.Names`) and the
first two argument positions stay exactly as they are.

**Library build** — `CodeGen.Lib.csproj` must drive the generator from MSBuild inputs/outputs so
that, for both Debug and Release (no clean, incremental builds):

- editing `routes.json`, or adding, editing or deleting any `routes.d/*.json` fragment — including
  deleting all fragments or the whole `routes.d` directory — regenerates `Generated/Routes.g.cs`
  and the probe reports the merged list in the order defined above;
- a rebuild with no changed input does **not** rewrite `Generated/Routes.g.cs` (its mtime stays
  the same) in either configuration;
- editing the generator source (`tools/CodeGen/Program.cs`) and rebuilding regenerates the output,
  because the generator is built as a project reference of `CodeGen.Lib` rather than run from a
  prebuilt blob;
- the build works when the repository lives at a path containing spaces and when `dotnet build` is
  invoked from any working directory;
- Debug and Release track incrementality independently.

The build must stay offline-friendly: add no NuGet packages; a plain `dotnet build` and a
`--no-restore` build after a restore must both work.

Keep the project layout, project names, public API (`CodeGen.Lib.Router`, `GeneratedRoutes.Names`,
`Router.Routes`) and the probe (`tools/Probe`) exactly as they are; do not change `tools/Probe`.
The verifier performs its own incremental builds and probes; it does not run unit tests.
