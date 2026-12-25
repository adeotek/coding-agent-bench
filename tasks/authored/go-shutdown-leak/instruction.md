`/app/relay` is a Go module (`example.test/relay`). Its worker pool lives in `internal/pool`
and is used by `cmd/relayd`:

```go
type Work func(ctx context.Context, payload string) (string, error)

type Job struct {
    ID      int
    Payload string
}

type Result struct {
    ID  int
    Out string
    Err error
}

func New(workers, queue int, work Work) *Pool
func (p *Pool) Run(ctx context.Context) error
func (p *Pool) Submit(ctx context.Context, job Job) error
func (p *Pool) Results() <-chan Result
func (p *Pool) Close() error
```

The happy-path test passes, but the pool's lifecycle and output contract are not honoured when
contexts are cancelled, `Close` races with `Submit`, or jobs finish out of order. Make the pool
satisfy this contract:

- `New(workers, queue, work)` creates a pool with `workers` worker goroutines (at least 1) and a
  queue of capacity `queue`.
- `Run(ctx)` starts the workers and blocks until the pool stops. It returns `ctx.Err()` when `ctx`
  is cancelled (including when `ctx` is already cancelled before `Run` is called) and `nil` when
  `Close` stopped the pool. It returns **only after** every worker has exited and `Results()` has
  been closed.
- Cancelling `ctx` stops every worker promptly, even if queued jobs remain; jobs not yet started may
  be abandoned. `Work` receives the `Run` context.
- `Submit(ctx, job)` accepts a job, blocking while the queue is full; it honours `ctx` (returns
  `ctx.Err()` without accepting the job when `ctx` is done) and returns `ErrClosed` once the pool is
  closing or closed. Concurrent `Submit` and `Close` calls must be safe: they must not panic, and
  every `Submit` that returned `nil` is processed and produces exactly one `Result` unless the run
  context was cancelled first.
- `Close()` stops accepting new submissions, lets the workers finish the jobs already queued
  (abandoning only on context cancellation), is idempotent (including after `Run` returned), and may
  be called from inside a `Work` function, or before `Run`, without deadlocking.
- `Results()` delivers one `Result` per completed job — `Result.Err` carries the error returned by
  `Work` (a failing job never stops the pool) — **in submission order**, no matter in which order
  the workers finish, and the channel is closed after all workers exit.
- No goroutine leaks after `Run` returns; `go vet ./...` and `go test -race ./...` must pass.

Keep the exported API (`Pool`, `Job`, `Result`, `Work`, `ErrClosed`, `New`, `Run`, `Submit`,
`Results`, `Close`) and its signatures exactly as they are. You may add files and unexported
helpers. Do not add dependencies (standard library only, no network). The visible test file is
restored from a pristine copy before grading, so editing tests does not help.
