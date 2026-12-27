#!/bin/bash
set -euo pipefail

# Map + container/list LRU with a single mutex for every operation, expiry-aware
# eviction from the LRU tail, exact counters, and O(1) Get/Peek/Set/Delete.
cat > /app/sessioncache/internal/cache/cache.go <<'EOF'
// Package cache is a bounded TTL cache with LRU eviction and operation counters.
package cache

import (
	"container/list"
	"sync"
	"time"
)

type entry struct {
	key     string
	value   string
	expires time.Time
}

// Stats is a snapshot of the cache counters.
type Stats struct {
	Entries     int
	Live        int
	Gets        int
	Hits        int
	Misses      int
	Sets        int
	Evictions   int
	Expirations int
	Deletes     int
}

// Cache is a bounded TTL cache keyed by string.
type Cache struct {
	mu          sync.Mutex
	capacity    int
	ttl         time.Duration
	now         func() time.Time
	items       map[string]*list.Element
	lru         *list.List
	gets        int
	hits        int
	misses      int
	sets        int
	evictions   int
	expirations int
	deletes     int
}

// New creates a cache of the given capacity whose entries live for ttl;
// now nil means time.Now.
func New(capacity int, ttl time.Duration, now func() time.Time) *Cache {
	if capacity < 1 {
		capacity = 1
	}
	if now == nil {
		now = time.Now
	}
	return &Cache{
		capacity: capacity,
		ttl:      ttl,
		now:      now,
		items:    make(map[string]*list.Element),
		lru:      list.New(),
	}
}

// Cap returns the configured capacity.
func (c *Cache) Cap() int { return c.capacity }

// Get returns the live value stored under key.
func (c *Cache) Get(key string) (string, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.gets++
	el, ok := c.items[key]
	if !ok {
		c.misses++
		return "", false
	}
	e := el.Value.(*entry)
	if !c.now().Before(e.expires) {
		c.removeElement(el)
		c.misses++
		c.expirations++
		return "", false
	}
	c.hits++
	c.lru.MoveToFront(el)
	return e.value, true
}

// Peek returns the live value stored under key without touching counters or order.
func (c *Cache) Peek(key string) (string, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	el, ok := c.items[key]
	if !ok {
		return "", false
	}
	e := el.Value.(*entry)
	if !c.now().Before(e.expires) {
		return "", false
	}
	return e.value, true
}

// Set stores value under key with the cache TTL, evicting from the LRU tail when full.
func (c *Cache) Set(key, value string) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.sets++
	now := c.now()
	if el, ok := c.items[key]; ok {
		e := el.Value.(*entry)
		e.value = value
		e.expires = now.Add(c.ttl)
		c.lru.MoveToFront(el)
		return
	}
	for c.lru.Len() >= c.capacity {
		tail := c.lru.Back()
		te := tail.Value.(*entry)
		c.removeElement(tail)
		if !now.Before(te.expires) {
			c.expirations++
		} else {
			c.evictions++
		}
	}
	c.items[key] = c.lru.PushFront(&entry{key: key, value: value, expires: now.Add(c.ttl)})
}

// Delete removes key if it is stored and reports whether anything was removed.
func (c *Cache) Delete(key string) bool {
	c.mu.Lock()
	defer c.mu.Unlock()
	el, ok := c.items[key]
	if !ok {
		return false
	}
	c.removeElement(el)
	c.deletes++
	return true
}

func (c *Cache) removeElement(el *list.Element) {
	e := el.Value.(*entry)
	delete(c.items, e.key)
	c.lru.Remove(el)
}

// Len returns the number of live entries.
func (c *Cache) Len() int {
	c.mu.Lock()
	defer c.mu.Unlock()
	now := c.now()
	n := 0
	for el := c.lru.Front(); el != nil; el = el.Next() {
		if now.Before(el.Value.(*entry).expires) {
			n++
		}
	}
	return n
}

// Stats returns a snapshot of the counters.
func (c *Cache) Stats() Stats {
	c.mu.Lock()
	defer c.mu.Unlock()
	now := c.now()
	live := 0
	for el := c.lru.Front(); el != nil; el = el.Next() {
		if now.Before(el.Value.(*entry).expires) {
			live++
		}
	}
	return Stats{
		Entries:     c.lru.Len(),
		Live:        live,
		Gets:        c.gets,
		Hits:        c.hits,
		Misses:      c.misses,
		Sets:        c.sets,
		Evictions:   c.evictions,
		Expirations: c.expirations,
		Deletes:     c.deletes,
	}
}
EOF

cd /app/sessioncache
go test -race -timeout 40s -skip 'TestHiddenPerf' ./internal/cache
go test -timeout 20s -run 'TestHiddenPerf' ./internal/cache
