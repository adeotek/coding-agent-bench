package cache_test

import (
	"fmt"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"example.test/sessioncache/internal/cache"
)

// ---- H1: deterministic timeline pinning every counter and eviction rule ----

func TestHiddenEvictionCountersTimeline(t *testing.T) {
	t0 := time.Unix(1000, 0)
	now := t0
	c := cache.New(3, 10*time.Second, func() time.Time { return now })
	at := func(offset int) { now = t0.Add(time.Duration(offset) * time.Second) }

	at(0)
	c.Set("a", "1")
	at(1)
	c.Set("b", "2")
	at(2)
	c.Set("c", "3") // LRU->MRU: a, b, c
	at(3)
	if v, ok := c.Get("a"); !ok || v != "1" {
		t.Fatalf("Get(a) at t+3 = %q, %v; want 1, true", v, ok)
	}
	// Get promoted a, so b is the LRU entry and is evicted by Set(d).
	at(4)
	c.Set("d", "4")
	if _, ok := c.Peek("b"); ok {
		t.Fatal("b must have been evicted as the LRU entry")
	}
	if _, ok := c.Get("b"); ok {
		t.Fatal("Get(b) must miss after the eviction")
	}
	at(5)
	if v, ok := c.Peek("c"); !ok || v != "3" {
		t.Fatalf("Peek(c) at t+5 = %q, %v; want 3, true", v, ok)
	}
	// At t+11, c (expires t+12) is still live and is the LRU entry -> eviction.
	at(11)
	c.Set("e", "5")
	// At t+12, a (expires t+10) is expired and is the LRU entry -> expiration, no eviction.
	at(12)
	c.Set("f", "6")
	if got := c.Len(); got != 3 {
		t.Fatalf("Len at t+12 = %d, want 3", got)
	}
	// At t+14, d (set at t+4, expires t+14) is expired: Get removes it.
	at(14)
	if v, ok := c.Get("d"); ok {
		t.Fatalf("Get(d) at t+14 = %q, true; want false", v)
	}
	if c.Delete("d") {
		t.Fatal("Delete(d) after Get removed it must be false")
	}
	if !c.Delete("e") {
		t.Fatal("Delete(e) must be true")
	}

	st := c.Stats()
	want := cache.Stats{
		Entries: 1, Live: 1, Gets: 3, Hits: 1, Misses: 2, Sets: 6,
		Evictions: 2, Expirations: 2, Deletes: 1,
	}
	if st != want {
		t.Fatalf("Stats = %+v\nwant    %+v", st, want)
	}
}

// ---- H2: LRU order, update promotion, Peek does not promote ----------------

func TestHiddenLRUEvictionOrder(t *testing.T) {
	now := time.Unix(500, 0)
	c := cache.New(3, time.Hour, func() time.Time { return now })
	c.Set("a", "1")
	c.Set("b", "2")
	c.Set("c", "3")
	if v, ok := c.Get("a"); !ok || v != "1" {
		t.Fatalf("Get(a) = %q, %v", v, ok)
	}
	c.Set("d", "4") // evicts b
	if _, ok := c.Peek("b"); ok {
		t.Fatal("b should have been evicted as LRU")
	}
	c.Set("c", "3b") // update: promotes c, evicts nothing
	if got := c.Stats().Evictions; got != 1 {
		t.Fatalf("Evictions after updating an existing key = %d, want 1", got)
	}
	c.Set("e", "5") // evicts a
	if _, ok := c.Peek("a"); ok {
		t.Fatal("a should have been evicted after c was updated")
	}
	for k, want := range map[string]string{"c": "3b", "d": "4", "e": "5"} {
		if v, ok := c.Peek(k); !ok || v != want {
			t.Fatalf("Peek(%s) = %q, %v; want %q, true", k, v, ok, want)
		}
	}
	// Peek must not promote d: d is still the LRU entry and is evicted by Set(f).
	if _, ok := c.Peek("d"); !ok {
		t.Fatal("Peek(d) should hit")
	}
	c.Set("f", "6")
	if _, ok := c.Peek("d"); ok {
		t.Fatal("Peek must not change the LRU order")
	}
	if got := c.Stats().Evictions; got != 3 {
		t.Fatalf("Evictions = %d, want 3", got)
	}
}

// ---- H3: concurrency, exact counters, -race safety -------------------------

func TestHiddenConcurrentExactCounters(t *testing.T) {
	c := cache.New(4096, time.Hour, nil)
	const workers, per = 8, 150
	start := make(chan struct{})
	var wg sync.WaitGroup
	for g := 0; g < workers; g++ {
		wg.Add(1)
		go func(g int) {
			defer wg.Done()
			<-start
			for i := 0; i < per; i++ {
				c.Set(fmt.Sprintf("k-%d-%d", g, i), fmt.Sprintf("v-%d", i))
			}
			for i := 0; i < per; i++ {
				key := fmt.Sprintf("k-%d-%d", g, i)
				if v, ok := c.Get(key); !ok || v != fmt.Sprintf("v-%d", i) {
					t.Errorf("Get(%s) = %q, %v", key, v, ok)
					return
				}
				_ = c.Stats()
			}
		}(g)
	}
	close(start)
	wg.Wait()

	wantSets := workers * per
	wantGets := workers * per
	st := c.Stats()
	if st.Entries != wantSets || st.Live != wantSets || st.Sets != wantSets ||
		st.Gets != wantGets || st.Hits != wantGets || st.Misses != 0 ||
		st.Evictions != 0 || st.Expirations != 0 || st.Deletes != 0 {
		t.Fatalf("Stats = %+v; want Entries=Live=Sets=%d Gets=Hits=%d all other counters 0",
			st, wantSets, wantGets)
	}
}

func TestHiddenConcurrentEvictionStress(t *testing.T) {
	c := cache.New(64, time.Hour, nil)
	const workers = 8
	start := make(chan struct{})
	var wg sync.WaitGroup
	var gets int64
	for g := 0; g < workers; g++ {
		wg.Add(1)
		go func(g int) {
			defer wg.Done()
			<-start
			for i := 0; i < 400; i++ {
				key := fmt.Sprintf("k-%d", (g*37+i)%128)
				switch i % 5 {
				case 0, 1:
					c.Set(key, "v")
				case 2, 3:
					_, _ = c.Get(key)
					atomic.AddInt64(&gets, 1)
				case 4:
					c.Delete(key)
				}
				if n := c.Len(); n < 0 || n > 64 {
					t.Errorf("Len = %d outside [0, 64]", n)
					return
				}
				_ = c.Stats()
			}
		}(g)
	}
	close(start)
	wg.Wait()

	st := c.Stats()
	if st.Entries > 64 || st.Live > 64 || st.Entries < 0 || st.Live < 0 {
		t.Fatalf("cache is not bounded: %+v", st)
	}
	if int64(st.Gets) != atomic.LoadInt64(&gets) {
		t.Fatalf("Gets = %d, want %d", st.Gets, gets)
	}
	if st.Hits+st.Misses != st.Gets {
		t.Fatalf("Hits+Misses = %d, Gets = %d", st.Hits+st.Misses, st.Gets)
	}
	if st.Sets == 0 || st.Evictions == 0 || st.Expirations != 0 {
		t.Fatalf("stress did not exercise eviction as expected: %+v", st)
	}
}

// ---- H4: O(1) hot loop (run without -race) ----------------------------------

func TestHiddenPerf(t *testing.T) {
	c := cache.New(8192, time.Hour, nil)
	const n = 400000
	start := time.Now()
	for i := 0; i < n; i++ {
		c.Set(fmt.Sprintf("k-%d", i%12000), "v")
		_, _ = c.Get(fmt.Sprintf("k-%d", (i*7)%12000))
	}
	elapsed := time.Since(start)
	if elapsed > 2*time.Second {
		t.Fatalf("400k Set/Get calls took %v (> 2s): operations are not O(1)", elapsed)
	}
	st := c.Stats()
	if st.Entries != 8192 {
		t.Fatalf("Entries = %d, want the capacity 8192", st.Entries)
	}
	if st.Sets != n || st.Gets != n {
		t.Fatalf("Sets=%d Gets=%d, want %d each", st.Sets, st.Gets, n)
	}
}
