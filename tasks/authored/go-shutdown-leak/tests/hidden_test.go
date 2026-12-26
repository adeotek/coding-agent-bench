package pool_test

import (
	"context"
	"errors"
	"fmt"
	"runtime"
	"sync"
	"sync/atomic"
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

// ---- H1: results are delivered in submission order --------------------------------

func TestHiddenResultsPreserveSubmissionOrder(t *testing.T) {
	const n = 24
	work := func(_ context.Context, payload string) (string, error) {
		var seq int
		if _, err := fmt.Sscanf(payload, "%d", &seq); err != nil {
			return "", err
		}
		// Reverse the work durations: higher sequence numbers finish first.
		time.Sleep(time.Duration(n-seq) * 300 * time.Microsecond)
		if seq%5 == 3 {
			return "", errors.New("boom")
		}
		return "ok", nil
	}
	p := pool.New(4, 8, work)
	done := make(chan error, 1)
	go func() { done <- p.Run(context.Background()) }()

	got := make(chan []pool.Result, 1)
	go func() {
		var out []pool.Result
		for res := range p.Results() {
			out = append(out, res)
		}
		got <- out
	}()

	for i := 0; i < n; i++ {
		if err := p.Submit(context.Background(), pool.Job{ID: i, Payload: fmt.Sprint(i)}); err != nil {
			t.Fatalf("Submit(%d): %v", i, err)
		}
	}
	if err := p.Close(); err != nil {
		t.Fatalf("Close: %v", err)
	}
	select {
	case err := <-done:
		if err != nil {
			t.Fatalf("Run: %v", err)
		}
	case <-time.After(5 * time.Second):
		t.Fatal("Run did not return after Close")
	}
	select {
	case results := <-got:
		if len(results) != n {
			t.Fatalf("got %d results, want %d", len(results), n)
		}
		for i, res := range results {
			if res.ID != i {
				t.Fatalf("result %d has ID %d — results are not in submission order", i, res.ID)
			}
			if i%5 == 3 {
				if res.Err == nil || res.Out != "" {
					t.Fatalf("result %d = {Out:%q Err:%v}, want the work error in Err and empty Out",
						i, res.Out, res.Err)
				}
			} else if res.Err != nil || res.Out != "ok" {
				t.Fatalf("result %d = {Out:%q Err:%v}, want ok/nil", i, res.Out, res.Err)
			}
		}
	case <-time.After(3 * time.Second):
		t.Fatal("Results() did not close after Run returned")
	}
}

// ---- H2: cancellation stops workers, closes results, leaks nothing ------------------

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

	// A pool whose context is already cancelled must return promptly too.
	pre := pool.New(3, 4, hiddenWork)
	preCtx, preCancel := context.WithCancel(context.Background())
	preCancel()
	preDone := make(chan error, 1)
	go func() { preDone <- pre.Run(preCtx) }()
	select {
	case err := <-preDone:
		if !errors.Is(err, context.Canceled) {
			t.Fatalf("Run(already-cancelled) = %v, want context.Canceled", err)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("Run(already-cancelled) hung")
	}
	for range pre.Results() {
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

// ---- H3: Close idempotent + concurrent Submit/Close stress ---------------------------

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

	var accepted, rejected int64
	var wg sync.WaitGroup
	for g := 0; g < 8; g++ {
		wg.Add(1)
		go func(g int) {
			defer wg.Done()
			for i := 0; i < 100; i++ {
				err := p.Submit(context.Background(), pool.Job{ID: g*1000 + i, Payload: "s"})
				switch {
				case err == nil:
					atomic.AddInt64(&accepted, 1)
				case errors.Is(err, pool.ErrClosed):
					atomic.AddInt64(&rejected, 1)
				default:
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
	case <-time.After(5 * time.Second):
		t.Fatal("Run did not return after Close")
	}
	select {
	case <-resultsClosed:
	case <-time.After(2 * time.Second):
		t.Fatal("Results() was not closed")
	}
	n := <-completed
	if n != int(accepted) {
		t.Fatalf("accepted %d jobs but got %d results (rejected %d)", accepted, n, rejected)
	}
	if n == 0 {
		t.Fatal("no job was accepted; the stress did not exercise the pool")
	}
	if err := p.Submit(context.Background(), pool.Job{ID: -1, Payload: "late"}); !errors.Is(err, pool.ErrClosed) {
		t.Fatalf("Submit after Close = %v, want ErrClosed", err)
	}
}

// ---- H4: Submit honours ctx -------------------------------------------------------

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

// ---- H5: Close called from inside Work must not deadlock ---------------------------

func TestHiddenCloseFromWorkDoesNotDeadlock(t *testing.T) {
	var p *pool.Pool
	closeErr := make(chan error, 3)
	picked := make(chan struct{})
	release := make(chan struct{})
	work := func(_ context.Context, payload string) (string, error) {
		if payload == "stop-here" {
			close(picked)
			<-release
			closeErr <- p.Close()
		}
		return "out:" + payload, nil
	}
	p = pool.New(2, 8, work)
	runDone := make(chan error, 1)
	go func() { runDone <- p.Run(context.Background()) }()

	collected := make(chan []pool.Result, 1)
	go func() {
		var out []pool.Result
		for res := range p.Results() {
			out = append(out, res)
		}
		collected <- out
	}()

	payloads := []string{"a", "b", "stop-here", "d", "e"}
	for i, payload := range payloads {
		if err := p.Submit(context.Background(), pool.Job{ID: i, Payload: payload}); err != nil {
			t.Fatalf("Submit(%d): %v", i, err)
		}
	}
	// All jobs are accepted before the worker holding "stop-here" calls Close.
	select {
	case <-picked:
	case <-time.After(3 * time.Second):
		t.Fatal("worker never picked up the stop-here job")
	}
	close(release)
	select {
	case err := <-runDone:
		if err != nil {
			t.Fatalf("Run after Close-from-Work = %v, want nil", err)
		}
	case <-time.After(4 * time.Second):
		t.Fatal("Run deadlocked after Close was called from Work")
	}
	select {
	case err := <-closeErr:
		if err != nil {
			t.Fatalf("Close from Work = %v, want nil", err)
		}
	default:
		t.Fatal("Close from Work never ran")
	}
	select {
	case results := <-collected:
		if len(results) != len(payloads) {
			t.Fatalf("got %d results, want %d (accepted jobs must not be dropped by a graceful Close)",
				len(results), len(payloads))
		}
		for i, res := range results {
			if res.ID != i {
				t.Fatalf("result %d has ID %d — order lost", i, res.ID)
			}
		}
	case <-time.After(3 * time.Second):
		t.Fatal("Results() did not close")
	}
	if err := p.Submit(context.Background(), pool.Job{ID: -1, Payload: "late"}); !errors.Is(err, pool.ErrClosed) {
		t.Fatalf("Submit after Close-from-Work = %v, want ErrClosed", err)
	}
	if err := p.Close(); err != nil {
		t.Fatalf("Close after Close-from-Work = %v, want nil", err)
	}
}
