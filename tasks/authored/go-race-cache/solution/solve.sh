#!/bin/bash
set -euo pipefail

# Every cache operation (including the Get fast path and Stats) must take the lock,
# expiry removal must go through the same locked delete path, and only a removal
# that actually deleted an entry may increment Deletes.
cat > /app/sessioncache/internal/cache/cache.go <<'EOF'
// Package cache is a small TTL cache with operation counters.
package cache

import (
	"sync"
	"time"
)

type entry struct {
	value   string
	expires time.Time
}

// Stats is a snapshot of the cache counters.
type Stats struct {
	Entries int
	Sets    int
	Gets    int
	Hits    int
	Deletes int
}

// Cache is a TTL cache keyed by string.
type Cache struct {
	mu      sync.Mutex
	ttl     time.Duration
	now     func() time.Time
	entries map[string]entry
	sets    int
	gets    int
	hits    int
	deletes int
}

// New creates a cache whose entries live for ttl; now nil means time.Now.
func New(ttl time.Duration, now func() time.Time) *Cache {
	if now == nil {
		now = time.Now
	}
	return &Cache{
		ttl:     ttl,
		now:     now,
		entries: make(map[string]entry),
	}
}

// Get returns the live value stored under key.
func (c *Cache) Get(key string) (string, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.gets++
	e, ok := c.entries[key]
	if !ok {
		return "", false
	}
	if !c.now().Before(e.expires) {
		c.deleteLocked(key)
		return "", false
	}
	c.hits++
	return e.value, true
}

// Set stores value under key with the cache TTL.
func (c *Cache) Set(key, value string) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.entries[key] = entry{value: value, expires: c.now().Add(c.ttl)}
	c.sets++
}

// Delete removes key if it is stored.
func (c *Cache) Delete(key string) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.deleteLocked(key)
}

func (c *Cache) deleteLocked(key string) {
	if _, ok := c.entries[key]; !ok {
		return
	}
	delete(c.entries, key)
	c.deletes++
}

// Stats returns a snapshot of the counters.
func (c *Cache) Stats() Stats {
	c.mu.Lock()
	defer c.mu.Unlock()
	return Stats{
		Entries: len(c.entries),
		Sets:    c.sets,
		Gets:    c.gets,
		Hits:    c.hits,
		Deletes: c.deletes,
	}
}
EOF

cd /app/sessioncache
go test -race -timeout 25s ./...
