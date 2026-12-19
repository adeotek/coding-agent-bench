`/app/journal` is a Go module whose `internal/lock` package provides a cross-process file lock and whose
`cmd/append` command appends records to a journal under that lock:

```go
func Acquire(path string, timeout time.Duration) (*Lock, error)
func (l *Lock) Release() error
```

The lock is meant to serialize writers on the same machine — across goroutines **and** across separate
processes (a package-level `sync.Mutex` is not a cross-process lock). The tests fail intermittently
and show two writers inside the critical section at the same time:

    cd /app/journal && go test ./...

Find the race and fix the locking so that all of the following hold:

- Concurrent writers — goroutines in one process and separate OS processes — never hold the critical
  section at the same time; no update is lost when processes contend for the same lock path.
- `go test ./...` passes repeatedly, and the multi-process stress passes under `go test -race`.
- Keep `Acquire(path, timeout)` / `Release()` and the module layout (`internal/lock`, `cmd/append`).
- Do not add dependencies (there is no network). The visible test file is restored from a pristine copy
  before grading, so editing tests does not help.
