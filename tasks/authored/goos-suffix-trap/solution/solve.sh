#!/bin/bash
set -euo pipefail

# The winVerdict implementation lives in a file whose _windows suffix excludes it from
# Linux builds, while auto.go references it on every platform. Renaming the file to a
# suffix that is not a GOOS token compiles it everywhere.
cd /app/shellguard
mv internal/perm/auto_windows.go internal/perm/auto_powershell.go
go test ./...
