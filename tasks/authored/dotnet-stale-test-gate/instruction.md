`/app/gate` is a .NET 11 repository with a library (`src/Gate.Lib`) and an xUnit v3 test project
(`tests/Gate.Tests`); the NuGet restore is baked into the image. `scripts/test.sh` is the CI entrypoint.

The CI has been reporting green on a branch whose library does not even compile — `dotnet test
--no-build` re-runs the previously built test assembly from `bin/`, so a compile error in
`src/Gate.Lib` never stops the script and the stale binary still passes.

Make `scripts/test.sh` an honest gate:

- It must build the projects and run the tests; it succeeds (exit 0) only when the build succeeds and
  every test passes.
- A compile error in `src/Gate.Lib` must make it exit non-zero (never a stale-assembly pass).
- A failing test must make it exit non-zero, and a passing run must report the real number of tests
  (at least the 4 tests that exist today).
- It must work without network access (dependencies are pre-restored; use `--no-restore` where needed)
  and without deleting or skipping tests.

Keep the script at `scripts/test.sh`; verification runs it as `bash scripts/test.sh` from `/app/gate`,
including with an injected compile error and an injected failing assertion.
