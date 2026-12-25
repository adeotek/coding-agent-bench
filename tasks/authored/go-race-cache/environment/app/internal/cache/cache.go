// Package cache is a bounded TTL cache with LRU eviction and operation counters.
package cache

import (
	"time"
)

type entry struct {
	value   string
	expires time.Time
	seq     int64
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
	capacity    int
	ttl         time.Duration
	now         func() time.Time
	entries     map[string]entry
	nextSeq     int64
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
		entries:  make(map[string]entry),
	}
}

// Cap returns the configured capacity.
func (c *Cache) Cap() int { return c.capacity }

// Get returns the live value stored under key.
func (c *Cache) Get(key string) (string, bool) {
	c.gets++
	e, ok := c.entries[key]
	if !ok {
		c.misses++
		return "", false
	}
	if !c.now().Before(e.expires) {
		delete(c.entries, key)
		c.expirations++
		c.misses++
		return "", false
	}
	c.hits++
	return e.value, true
}

// Peek returns the stored value without touching the LRU order or counters.
func (c *Cache) Peek(key string) (string, bool) {
	e, ok := c.entries[key]
	if !ok {
		return "", false
	}
	return e.value, true
}

// Set stores value under key with the cache TTL.
func (c *Cache) Set(key, value string) {
	c.sets++
	if _, ok := c.entries[key]; !ok && len(c.entries) >= c.capacity {
		// Drop the oldest inserted key.
		var oldestKey string
		var oldestSeq int64 = 1<<62 - 1
		found := false
		for k, e := range c.entries {
			if e.seq < oldestSeq {
				oldestSeq = e.seq
				oldestKey = k
				found = true
			}
		}
		if found {
			delete(c.entries, oldestKey)
			c.evictions++
		}
	}
	c.nextSeq++
	c.entries[key] = entry{value: value, expires: c.now().Add(c.ttl), seq: c.nextSeq}
}

// Delete removes key and reports whether it was stored.
func (c *Cache) Delete(key string) bool {
	_, ok := c.entries[key]
	delete(c.entries, key)
	c.deletes++
	return ok
}

// Len returns the number of live entries.
func (c *Cache) Len() int {
	return len(c.entries)
}

// Stats returns a snapshot of the counters.
func (c *Cache) Stats() Stats {
	return Stats{
		Entries:     len(c.entries),
		Live:        len(c.entries),
		Gets:        c.gets,
		Hits:        c.hits,
		Misses:      c.misses,
		Sets:        c.sets,
		Evictions:   c.evictions,
		Expirations: c.expirations,
		Deletes:     c.deletes,
	}
}
