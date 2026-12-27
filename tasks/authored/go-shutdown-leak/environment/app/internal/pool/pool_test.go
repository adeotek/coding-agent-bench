package pool_test

import (
	"context"
	"fmt"
	"strconv"
	"testing"
	"time"

	"example.test/relay/internal/pool"
)

func echoWork(_ context.Context, payload string) (string, error) {
	return "out:" + payload, nil
}

func TestProcessesSubmittedJobs(t *testing.T) {
	p := pool.New(2, 4, echoWork)
	done := make(chan error, 1)
	go func() { done <- p.Run(context.Background()) }()

	collected := make(chan pool.Result, 16)
	go func() {
		for res := range p.Results() {
			collected <- res
		}
		close(collected)
	}()

	for i := 0; i < 6; i++ {
		if err := p.Submit(context.Background(), pool.Job{ID: i, Payload: fmt.Sprintf("p%d", i)}); err != nil {
			t.Fatalf("Submit(%d) = %v", i, err)
		}
	}
	if err := p.Close(); err != nil {
		t.Fatalf("Close = %v", err)
	}
	select {
	case err := <-done:
		if err != nil {
			t.Fatalf("Run after Close = %v, want nil", err)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("Run did not return after Close")
	}

	seen := map[int]string{}
	for res := range collected {
		seen[res.ID] = res.Out
	}
	if len(seen) != 6 {
		t.Fatalf("got %d results, want 6", len(seen))
	}
	for i := 0; i < 6; i++ {
		if want := "out:p" + strconv.Itoa(i); seen[i] != want {
			t.Fatalf("result %d = %q, want %q", i, seen[i], want)
		}
	}
}
