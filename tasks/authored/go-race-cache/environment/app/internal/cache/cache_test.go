package cache_test

import (
	"testing"
	"time"

	"example.test/sessioncache/internal/cache"
)

func TestSetGetAndTTL(t *testing.T) {
	now := time.Unix(1000, 0)
	c := cache.New(10, 30*time.Second, func() time.Time { return now })

	if _, ok := c.Get("missing"); ok {
		t.Fatal("missing key must miss")
	}
	c.Set("k", "v")
	if v, ok := c.Get("k"); !ok || v != "v" {
		t.Fatalf("Get(k) = %q, %v; want v, true", v, ok)
	}
	now = now.Add(29 * time.Second)
	if v, ok := c.Get("k"); !ok || v != "v" {
		t.Fatalf("Get(k) before expiry = %q, %v; want v, true", v, ok)
	}
	now = now.Add(1 * time.Second)
	if _, ok := c.Get("k"); ok {
		t.Fatal("entry must expire at Set time + ttl")
	}
	if got := c.Stats().Entries; got != 0 {
		t.Fatalf("Entries = %d after expiry, want 0", got)
	}
}

func TestDeleteReportsRemoval(t *testing.T) {
	c := cache.New(10, time.Minute, nil)
	c.Set("a", "1")
	if !c.Delete("a") {
		t.Fatal("Delete(a) = false, want true")
	}
	if c.Delete("a") {
		t.Fatal("second Delete(a) = true, want false")
	}
	if _, ok := c.Get("a"); ok {
		t.Fatal("deleted key must miss")
	}
}

func TestPeekReturnsLiveValue(t *testing.T) {
	now := time.Unix(2000, 0)
	c := cache.New(10, 5*time.Second, func() time.Time { return now })
	c.Set("p", "v")
	if v, ok := c.Peek("p"); !ok || v != "v" {
		t.Fatalf("Peek(p) = %q, %v; want v, true", v, ok)
	}
	if _, ok := c.Peek("nope"); ok {
		t.Fatal("Peek of a missing key must be false")
	}
	if c.Cap() != 10 {
		t.Fatalf("Cap = %d, want 10", c.Cap())
	}
}
