`/app/shellguard` is a small Go module with one package, `internal/perm`. It classifies commands for a
runtime `goos` value:

- `NewAuto(rules, "windows")` returns the Windows classifier (case-insensitive command matching).
- `NewAuto(rules, <anything else>)` returns the POSIX classifier (exact-case command matching).

The module does not compile on Linux:

    cd /app/shellguard && go test ./...

Fix the module so that all of the following hold:

- `go test ./...` builds and passes on Linux.
- `GOOS=windows go build ./...` and `GOOS=windows go vet ./...` pass.
- The runtime routing is unchanged: both classifiers work for their own `goos` value, and the Windows
  classifier remains case-insensitive while the POSIX classifier remains exact-case.

Keep the package's exported API and the existing unexported helper names (`winVerdict`, `nixVerdict`) —
graders compile against them. You may rename or add files. Do not add dependencies (there is no
network); the module uses only the standard library. The visible test file is restored from a pristine
copy before grading, so editing tests does not help.
