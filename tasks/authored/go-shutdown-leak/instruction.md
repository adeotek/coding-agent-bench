`/app/relay` is a small Go module (`example.test/relay`). Its worker pool lives in
`internal/pool` and is used by `cmd/relayd`:

```go
type Work func(ctx context.Context, payload string) (string, error)

func New(workers, queue int, work Work) *Pool
func (p *Pool) Run(ctx context.Context) error
func (p *Pool) Submit(ctx context.Context, job Job) error
func (p *Pool) Results() <-chan Result
func (p *Pool) Close() error
```

The happy-path test passes, but the pool does not shut down honestly: when the run context is
cancelled, `Run` returns while the worker goroutines are still alive (blocked on the job queue),
`Results()` never closes, and `Submit` keeps accepting jobs. `Close` is not idempotent and races with
concurrent `Submit` calls.

Make the pool's lifecycle correct:

- `Run(ctx)` starts the workers and blocks until the pool stops. It returns `ctx.Err()` when `ctx` is
  cancelled and `nil` when `Close` stopped the pool. It returns **only after** every worker goroutine
  has exited and the `Results()` channel is closed.
- Cancelling `ctx` stops every worker promptly (they must not keep waiting on queued jobs); queued
  jobs that were not started may be abandoned.
- `Close()` stops accepting new submissions, lets the workers finish the jobs already queued, closes
  the results channel once they exit, and is idempotent (a second `Close`, or a `Close` after `Run`
  returned, succeeds with `nil`).
- `Submit(ctx, job)` blocks while the queue is full, honours `ctx` (returns `ctx.Err()` and enqueues
  nothing if `ctx` is done), and returns `ErrClosed` once the pool is closing or closed. Concurrent
  `Submit` calls during `Close` must not panic and must never lose an accepted job silently into a
  closed channel.
- Each accepted job runs exactly once; no data races (`go test -race ./...` must pass).
- `Work` receives the `Run` context so it can stop when the pool is cancelled.

Keep the exported API (`Pool`, `Job`, `Result`, `Work`, `ErrClosed`, `New`, `Run`, `Submit`,
`Results`, `Close`) exactly as it is. You may add files and unexported helpers. Do not add
dependencies (there is no network; standard library only). The visible test file is restored from a
pristine copy before grading, so editing tests does not help.
