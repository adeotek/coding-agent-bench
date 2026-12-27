package cache_test

import (
	"fmt"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"example.test/sessioncache/internal/cache"
)

func TestHiddenConcurrentAccessKeepsCountersExact(t *testing.T) {
	c := cache.New(time.Hour, nil)
	const workers = 8
	const per = 300

	start := make(chan struct{})
	var wg sync.WaitGroup
	for g := 0; g < workers; g++ {
		wg.Add(1)
		go func(g int) {
			defer wg.Done()
			<-start
			for i := 0; i < per; i++ {
				c.Set(fmt.Sprintf("k-%d-%d", g, i), fmt.Sprintf("v%d", i))
			}
		}(g)
	}
	close(start)
	wg.Wait()

	// A hot key read by everyone while one goroutine rewrites it.
	c.Set("hot", "v0")
	var hotWrites int64
	start2 := make(chan struct{})
	wg = sync.WaitGroup{}
	for g := 0; g < workers; g++ {
		wg.Add(1)
		go func(g int) {
			defer wg.Done()
			<-start2
			for i := 0; i < per; i++ {
				key := fmt.Sprintf("k-%d-%d", g, i)
				if got, ok := c.Get(key); !ok || got != fmt.Sprintf("v%d", i) {
					t.Errorf("Get(%s) = %q, %v", key, got, ok)
					return
				}
				if _, ok := c.Get("hot"); !ok {
					t.Errorf("Get(hot) missed")
					return
				}
				_ = c.Stats()
			}
		}(g)
	}
	wg.Add(1)
	go func() {
		defer wg.Done()
		<-start2
		for i := 1; i <= per; i++ {
			c.Set("hot", fmt.Sprintf("v%d", i))
			atomic.AddInt64(&hotWrites, 1)
		}
	}()
	close(start2)
	wg.Wait()

	st := c.Stats()
	wantSets := workers*per + 1 + int(atomic.LoadInt64(&hotWrites))
	wantEntries := workers*per + 1
	wantGets := workers * per * 2
	if st.Sets != wantSets {
		t.Fatalf("Sets = %d, want %d", st.Sets, wantSets)
	}
	if st.Entries != wantEntries {
		t.Fatalf("Entries = %d, want %d", st.Entries, wantEntries)
	}
	if st.Gets != wantGets {
		t.Fatalf("Gets = %d, want %d", st.Gets, wantGets)
	}
	if st.Hits != wantGets {
		t.Fatalf("Hits = %d, want %d", st.Hits, wantGets)
	}
}

func TestHiddenExpiryAndCounters(t *testing.T) {
	now := time.Unix(1000, 0)
	c := cache.New(10*time.Second, func() time.Time { return now })
	c.Set("a", "1")
	c.Set("b", "2")
	if v, ok := c.Get("a"); !ok || v != "1" {
		t.Fatalf("Get(a) = %q, %v; want 1, true", v, ok)
	}
	now = now.Add(9 * time.Second)
	if v, ok := c.Get("a"); !ok || v != "1" {
		t.Fatalf("a expired early: Get(a) = %q, %v", v, ok)
	}
	now = now.Add(1 * time.Second) // now == Set time + ttl: expired
	if _, ok := c.Get("a"); ok {
		t.Fatal("a must be expired at its TTL boundary")
	}
	if _, ok := c.Get("b"); ok {
		t.Fatal("b must be expired at its TTL boundary")
	}
	c.Delete("missing")
	st := c.Stats()
	if st.Entries != 0 || st.Gets != 4 || st.Hits != 2 || st.Sets != 2 || st.Deletes != 2 {
		t.Fatalf("Stats = %+v; want Entries=0 Gets=4 Hits=2 Sets=2 Deletes=2 (Delete of a missing key must not count)",
			st)
	}
}
