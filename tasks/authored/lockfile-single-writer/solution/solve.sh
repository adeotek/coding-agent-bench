#!/bin/bash
set -euo pipefail

# Removing the lock path on release lets a waiter that already opened the old inode
# and a newcomer that creates a fresh inode hold two different locks at once. Keep the
# lock file: every process then waits on the same inode.
cat > /app/journal/internal/lock/lock.go <<'EOF'
package lock

import (
	"errors"
	"os"
	"syscall"
	"time"
)

// ErrHeld is returned when the lock could not be acquired before the timeout.
var ErrHeld = errors.New("lock held")

// Lock is an exclusive advisory lock backed by a file.
type Lock struct {
	f *os.File
}

// Acquire opens path and polls for an exclusive flock until timeout.
func Acquire(path string, timeout time.Duration) (*Lock, error) {
	f, err := os.OpenFile(path, os.O_CREATE|os.O_RDWR, 0o644)
	if err != nil {
		return nil, err
	}
	deadline := time.Now().Add(timeout)
	for {
		err := syscall.Flock(int(f.Fd()), syscall.LOCK_EX|syscall.LOCK_NB)
		if err == nil {
			return &Lock{f: f}, nil
		}
		if !errors.Is(err, syscall.EWOULDBLOCK) && !errors.Is(err, syscall.EAGAIN) {
			f.Close()
			return nil, err
		}
		if time.Now().After(deadline) {
			f.Close()
			return nil, ErrHeld
		}
		time.Sleep(5 * time.Millisecond)
	}
}

// Release unlocks the lock file and closes it. The lock file stays on disk so that
// every process locks the same inode.
func (l *Lock) Release() error {
	if l == nil || l.f == nil {
		return nil
	}
	f := l.f
	l.f = nil
	_ = syscall.Flock(int(f.Fd()), syscall.LOCK_UN)
	return f.Close()
}
EOF

cd /app/journal
go test ./...
