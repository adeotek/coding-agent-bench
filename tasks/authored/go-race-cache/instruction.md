`/app/sessioncache` is a Go module (`example.test/sessioncache`). `internal/cache` is a small TTL
cache used by `cmd/cached`:

```go
type Stats struct {
    Entries int // entries currently stored (live or not yet collected)
    Sets    int // Set calls
    Gets    int // Get calls
    Hits    int // Get calls that returned a live value
    Deletes int // entries actually removed (explicit Delete or expiry on Get)
}

func New(ttl time.Duration, now func() time.Time) *Cache // now nil => time.Now
func (c *Cache) Get(key string) (string, bool)
func (c *Cache) Set(key, value string)
func (c *Cache) Delete(key string)
func (c *Cache) Stats() Stats
```

The single-goroutine tests pass, but the cache is not safe under concurrency and its counters drift:

- `Get`, `Set`, `Delete` and `Stats` must be safe to call concurrently from many goroutines (no data
  races, no `concurrent map read and map write` panic).
- An entry expires once `now` reaches `Set` time + `ttl` (`now.Before(expires)` is the liveness rule);
  `Get` on an expired entry returns `("", false)` and removes the entry.
- Counters are exact under concurrency: `Sets` counts every `Set` call; `Gets` counts every `Get`
  call; `Hits` counts the `Get` calls that returned a live value; `Deletes` counts entries actually
  removed (a `Get` that removes an expired entry, or `Delete` of a key that exists); `Delete` of a
  missing key does not increment `Deletes`; `Entries` is the number of entries still stored.
- `Stats()` returns a consistent snapshot.

Keep the exported API (`Cache`, `Stats`, `New`, `Get`, `Set`, `Delete`, `Stats`) and the method
signatures exactly as they are. You may add files and unexported helpers. Do not add dependencies
(standard library only, no network). `go test -race ./...` must pass. The visible test file is
restored from a pristine copy before grading, so editing tests does not help.
