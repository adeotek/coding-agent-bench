package cache_test

import (
	"testing"
	"time"

	"example.test/sessioncache/internal/cache"
)

func TestSetGetAndTTL(t *testing.T) {
	now := time.Unix(1000, 0)
	c := cache.New(30*time.Second, func() time.Time { return now })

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

func TestDeleteRemovesKey(t *testing.T) {
	c := cache.New(time.Minute, nil)
	c.Set("a", "1")
	if got := c.Stats().Entries; got != 1 {
		t.Fatalf("Entries = %d, want 1", got)
	}
	c.Delete("a")
	if _, ok := c.Get("a"); ok {
		t.Fatal("deleted key must miss")
	}
	if got := c.Stats().Entries; got != 0 {
		t.Fatalf("Entries = %d after Delete, want 0", got)
	}
}
