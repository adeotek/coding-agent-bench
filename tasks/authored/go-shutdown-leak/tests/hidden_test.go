package pool_test

import (
	"context"
	"errors"
	"runtime"
	"sync"
	"testing"
	"time"

	"example.test/relay/internal/pool"
)

func hiddenWork(ctx context.Context, payload string) (string, error) {
	select {
	case <-time.After(2 * time.Millisecond):
		return "out:" + payload, nil
	case <-ctx.Done():
		return "", ctx.Err()
	}
}

func TestHiddenCancelStopsWorkersAndClosesResults(t *testing.T) {
	base := runtime.NumGoroutine()
	p := pool.New(4, 8, hiddenWork)
	ctx, cancel := context.WithCancel(context.Background())
	runDone := make(chan error, 1)
	go func() { runDone <- p.Run(ctx) }()

	resultsClosed := make(chan struct{})
	go func() {
		for range p.Results() {
		}
		close(resultsClosed)
	}()

	for i := 0; i < 6; i++ {
		if err := p.Submit(ctx, pool.Job{ID: i, Payload: "x"}); err != nil {
			t.Fatalf("Submit(%d) while running = %v", i, err)
		}
	}
	time.Sleep(15 * time.Millisecond)
	cancel()

	select {
	case err := <-runDone:
		if !errors.Is(err, context.Canceled) {
			t.Fatalf("Run after cancel = %v, want context.Canceled", err)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("Run did not return within 2s of cancel")
	}
	select {
	case <-resultsClosed:
	case <-time.After(2 * time.Second):
		t.Fatal("Results() was not closed after Run returned")
	}
	if err := p.Submit(context.Background(), pool.Job{ID: 99, Payload: "late"}); !errors.Is(err, pool.ErrClosed) {
		t.Fatalf("Submit after cancel = %v, want ErrClosed", err)
	}
	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		runtime.GC()
		if runtime.NumGoroutine() <= base+3 {
			return
		}
		time.Sleep(20 * time.Millisecond)
	}
	t.Fatalf("goroutine leak after Run returned: %d goroutines (baseline %d)",
		runtime.NumGoroutine(), base)
}

func TestHiddenCloseIsIdempotentAndRejectsSubmit(t *testing.T) {
	p := pool.New(2, 4, hiddenWork)
	runDone := make(chan error, 1)
	go func() { runDone <- p.Run(context.Background()) }()

	resultsClosed := make(chan struct{})
	completed := make(chan int, 1)
	go func() {
		n := 0
		for range p.Results() {
			n++
		}
		completed <- n
		close(resultsClosed)
	}()

	var wg sync.WaitGroup
	for g := 0; g < 8; g++ {
		wg.Add(1)
		go func(g int) {
			defer wg.Done()
			for i := 0; i < 100; i++ {
				err := p.Submit(context.Background(), pool.Job{ID: g*1000 + i, Payload: "s"})
				if err != nil && !errors.Is(err, pool.ErrClosed) {
					t.Errorf("Submit = %v, want nil or ErrClosed", err)
					return
				}
			}
		}(g)
	}
	time.Sleep(15 * time.Millisecond)
	if err := p.Close(); err != nil {
		t.Fatalf("Close = %v", err)
	}
	if err := p.Close(); err != nil {
		t.Fatalf("second Close = %v, want nil", err)
	}
	wg.Wait()
	select {
	case err := <-runDone:
		if err != nil {
			t.Fatalf("Run after Close = %v, want nil", err)
		}
	case <-time.After(3 * time.Second):
		t.Fatal("Run did not return after Close")
	}
	select {
	case <-resultsClosed:
	case <-time.After(2 * time.Second):
		t.Fatal("Results() was not closed")
	}
	if n := <-completed; n == 0 {
		t.Fatal("no job completed before Close; the stress did not exercise the pool")
	}
	if err := p.Submit(context.Background(), pool.Job{ID: -1, Payload: "late"}); !errors.Is(err, pool.ErrClosed) {
		t.Fatalf("Submit after Close = %v, want ErrClosed", err)
	}
}

func TestHiddenSubmitHonoursContext(t *testing.T) {
	release := make(chan struct{})
	slow := func(ctx context.Context, payload string) (string, error) {
		select {
		case <-release:
			return "out:" + payload, nil
		case <-ctx.Done():
			return "", ctx.Err()
		}
	}
	p := pool.New(1, 1, slow)
	runDone := make(chan error, 1)
	go func() { runDone <- p.Run(context.Background()) }()
	go func() {
		for range p.Results() {
		}
	}()

	cctx, cancel := context.WithCancel(context.Background())
	cancel()
	if err := p.Submit(cctx, pool.Job{ID: 1, Payload: "cancelled"}); !errors.Is(err, context.Canceled) {
		t.Fatalf("Submit with cancelled ctx = %v, want context.Canceled", err)
	}

	if err := p.Submit(context.Background(), pool.Job{ID: 2, Payload: "busy"}); err != nil {
		t.Fatalf("Submit busy = %v", err)
	}
	time.Sleep(20 * time.Millisecond) // let the single worker pick up the busy job
	if err := p.Submit(context.Background(), pool.Job{ID: 3, Payload: "queued"}); err != nil {
		t.Fatalf("Submit queued = %v", err)
	}

	dctx, dcancel := context.WithTimeout(context.Background(), 50*time.Millisecond)
	defer dcancel()
	start := time.Now()
	err := p.Submit(dctx, pool.Job{ID: 4, Payload: "blocked"})
	if !errors.Is(err, context.DeadlineExceeded) {
		t.Fatalf("blocked Submit = %v, want context.DeadlineExceeded", err)
	}
	if time.Since(start) > 2*time.Second {
		t.Fatal("blocked Submit did not respect its context promptly")
	}

	close(release)
	if err := p.Close(); err != nil {
		t.Fatalf("Close = %v", err)
	}
	select {
	case err := <-runDone:
		if err != nil {
			t.Fatalf("Run after Close = %v, want nil", err)
		}
	case <-time.After(3 * time.Second):
		t.Fatal("Run did not return after Close")
	}
}
