`/app/widgets` holds a Razor class library (`src/Widgets.Ui`, package id `Widgets.Ui`, version `0.1.0`)
with one static asset, `wwwroot/widget.css`, plus `scripts/pack.sh` which is supposed to build the NuGet
package into `artifacts/` and a consumer web project (`tools/consumer`) that references that package from
the local source configured in `NuGet.config`.

On a clean tree the script reports success, but the package it produces is incomplete: the archive is
missing the package's static web assets and `build/` assets, so the consumer publish has no
`wwwroot/_content/Widgets.Ui/widget.css` and any page that links `_content/Widgets.Ui/widget.css` 404s.

Make the packaging honest:

- From a clean tree (no `bin/`, `obj/`, `artifacts/`), `bash scripts/pack.sh` produces
  `artifacts/Widgets.Ui.0.1.0.nupkg` containing `staticwebassets/widget.css` and `build/` entries.
- `dotnet publish tools/consumer/Consumer.csproj -c Release -o out` succeeds and produces
  `out/wwwroot/_content/Widgets.Ui/widget.css`.
- `dotnet build src/Widgets.Ui/Widgets.Ui.csproj -c Release` completes with 0 warnings.
- Re-running `bash scripts/pack.sh` on a warm tree also produces a complete package.
- Do not change the package id or version, and do not add external dependencies — there is no network,
  the only NuGet source is the local `artifacts/` feed.
