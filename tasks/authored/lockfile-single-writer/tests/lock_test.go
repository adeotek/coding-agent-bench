package lock

import (
	"sync"
	"testing"
	"time"
)

// A second holder must never enter the critical section while the first is inside,
// including a waiter that was already blocked on the lock path when it was released.
func TestReleaseKeepsWaitersSerialized(t *testing.T) {
	path := t.TempDir() + "/shared.lock"
	a, err := Acquire(path, time.Second)
	if err != nil {
		t.Fatalf("A acquire: %v", err)
	}

	var mu sync.Mutex
	insideB := false
	bEntered := make(chan struct{})
	cEntered := make(chan struct{})
	allowBFinish := make(chan struct{})
	bDone := make(chan error, 1)
	go func() {
		l, err := Acquire(path, 3*time.Second)
		if err != nil {
			bDone <- err
			return
		}
		mu.Lock()
		insideB = true
		mu.Unlock()
		close(bEntered)
		<-allowBFinish
		mu.Lock()
		insideB = false
		mu.Unlock()
		bDone <- l.Release()
	}()

	// Let B open the lock path and start polling on it while A holds the lock.
	time.Sleep(150 * time.Millisecond)
	if err := a.Release(); err != nil {
		t.Fatalf("A release: %v", err)
	}
	select {
	case <-bEntered:
	case <-time.After(2 * time.Second):
		t.Fatal("B never acquired the lock after A released it")
	}

	// C tries to acquire while B is still inside the critical section.
	cDone := make(chan error, 1)
	go func() {
		l, err := Acquire(path, 3*time.Second)
		if err != nil {
			cDone <- err
			return
		}
		mu.Lock()
		overlap := insideB
		mu.Unlock()
		if overlap {
			close(cEntered)
			_ = l.Release()
			cDone <- nil
			return
		}
		close(cEntered)
		cDone <- l.Release()
	}()
	select {
	case <-cEntered:
		mu.Lock()
		overlap := insideB
		mu.Unlock()
		if overlap {
			close(allowBFinish)
			t.Fatal("B and C held the lock at the same time — the lock file was replaced while B waited")
		}
	case <-time.After(150 * time.Millisecond):
		// expected: C is blocked while B holds the lock
	}

	close(allowBFinish)
	if err := <-bDone; err != nil {
		t.Fatalf("B: %v", err)
	}
	select {
	case <-cEntered:
	case <-time.After(3 * time.Second):
		t.Fatal("C never acquired the lock after B released it")
	}
	if err := <-cDone; err != nil {
		t.Fatalf("C: %v", err)
	}
}
