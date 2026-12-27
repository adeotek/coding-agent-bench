`/app/sessioncache` is a Go module (`example.test/sessioncache`). `internal/cache` is a small
bounded, TTL-aware cache used by `cmd/cached`:

```go
type Stats struct {
    Entries     int // entries currently stored (live or expired-but-not-removed)
    Live        int // entries that are not expired at the snapshot instant
    Gets        int
    Hits        int
    Misses      int
    Sets        int
    Evictions   int
    Expirations int
    Deletes     int
}

func New(capacity int, ttl time.Duration, now func() time.Time) *Cache // capacity < 1 => 1; now nil => time.Now
func (c *Cache) Get(key string) (string, bool)
func (c *Cache) Peek(key string) (string, bool)
func (c *Cache) Set(key, value string)
func (c *Cache) Delete(key string) bool
func (c *Cache) Len() int
func (c *Cache) Cap() int
func (c *Cache) Stats() Stats
```

The single-goroutine happy-path tests pass, but the cache is neither bounded correctly nor safe
under concurrency, and its counters drift. Make it satisfy this contract:

- **Bounded LRU.** The cache stores at most `capacity` entries and is ordered from most- to
  least-recently-used. `Set` (insert or update) and a `Get` that hits a live entry make that key
  the most-recently-used. `Peek` never changes the order.
- **Expiry.** An entry is live while `now.Before(expires)`, where `expires` is the time of the
  key's most recent `Set` plus `ttl`; at `now == expires` it is expired.
  - `Get` on a live entry returns the value and `true` (a hit, and promotes the key).
  - `Get` on a missing key returns `("", false)` and counts a miss.
  - `Get` on an expired entry removes it, counts a miss **and** an expiration, and returns
    `("", false)`.
  - `Peek` returns the value and `true` only for a live entry; it never removes anything, never
    changes the order and never changes a counter.
- **Set and eviction.** Every `Set` counts in `Sets` and (re)starts the key's TTL. Updating an
  existing key never removes anything. Inserting a new key when the cache is at capacity removes
  entries from the least-recently-used end until there is room; each removed entry counts as an
  `Expiration` if it was already expired at that instant, otherwise as an `Eviction`.
- **Delete.** Removes the key if it is stored (live or expired), counts a `Delete` and returns
  `true`; otherwise changes nothing and returns `false`.
- **Len / Stats.** `Len()` is the number of live entries at the call instant (it does not remove
  anything). `Stats()` is a consistent snapshot; `Entries` counts everything still stored.
- **Concurrency.** Every method is safe to call from many goroutines at once (no data races, no
  `concurrent map read and map write`); counters stay exact.
- **Complexity.** `Get`, `Peek`, `Set` and `Delete` are O(1) on average; a hot loop of hundreds of
  thousands of `Set`/`Get` calls on a several-thousand-entry cache must finish in well under two
  seconds.

Keep the exported API and signatures exactly as they are. You may add files and unexported helpers.
Do not add dependencies (standard library only, no network). `go vet ./...` and `go test -race ./...`
must pass. The visible test file is restored from a pristine copy before grading, so editing tests
does not help.
