#!/bin/bash
set -euo pipefail

# Leak-free worker pool: workers select on the run context and on the close signal
# (the job channel is never closed, so a Submit racing Close cannot panic); Close
# is idempotent via sync.Once, and Run returns only after the workers exited and
# the results channel was closed.
cat > /app/relay/internal/pool/pool.go <<'EOF'
// Package pool runs jobs on a fixed set of workers with a bounded queue.
package pool

import (
	"context"
	"errors"
	"sync"
)

// ErrClosed is returned by Submit once the pool is closing or closed.
var ErrClosed = errors.New("pool: closed")

// Job is one unit of work.
type Job struct {
	ID      int
	Payload string
}

// Result is one completed unit of work.
type Result struct {
	ID  int
	Out string
}

// Work processes one job payload.
type Work func(ctx context.Context, payload string) (string, error)

// Pool is a fixed-size worker pool with a bounded job queue.
type Pool struct {
	work    Work
	jobs    chan Job
	results chan Result
	done    chan struct{}
	closing chan struct{}
	workers int
	wg      sync.WaitGroup
	once    sync.Once
	mu      sync.RWMutex
	closed  bool
}

// New creates a pool with workers worker goroutines and a queue of the given capacity.
func New(workers, queue int, work Work) *Pool {
	if workers < 1 {
		workers = 1
	}
	if queue < 0 {
		queue = 0
	}
	return &Pool{
		work:    work,
		jobs:    make(chan Job, queue),
		results: make(chan Result, workers*2),
		done:    make(chan struct{}),
		closing: make(chan struct{}),
		workers: workers,
	}
}

// Results returns the channel of completed jobs.
func (p *Pool) Results() <-chan Result { return p.results }

// Run starts the workers and blocks until the pool stops.
func (p *Pool) Run(ctx context.Context) error {
	for i := 0; i < p.workers; i++ {
		p.wg.Add(1)
		go func() {
			defer p.wg.Done()
			p.worker(ctx)
		}()
	}
	go func() {
		p.wg.Wait()
		close(p.results)
		close(p.done)
	}()
	select {
	case <-ctx.Done():
		p.stop()
		<-p.done
		return ctx.Err()
	case <-p.done:
		return nil
	}
}

// stop closes the pool exactly once and wakes blocked Submits.
func (p *Pool) stop() {
	p.once.Do(func() {
		p.mu.Lock()
		p.closed = true
		close(p.closing)
		p.mu.Unlock()
	})
}

func (p *Pool) worker(ctx context.Context) {
	for {
		select {
		case <-ctx.Done():
			return
		case job := <-p.jobs:
			p.runJob(ctx, job)
		case <-p.closing:
			// Graceful stop: finish what is already queued, then exit.
			for {
				select {
				case <-ctx.Done():
					return
				default:
				}
				select {
				case job := <-p.jobs:
					p.runJob(ctx, job)
				default:
					return
				}
			}
		}
	}
}

func (p *Pool) runJob(ctx context.Context, job Job) {
	out, err := p.work(ctx, job.Payload)
	if err != nil {
		out = "error: " + err.Error()
	}
	select {
	case p.results <- Result{ID: job.ID, Out: out}:
	case <-ctx.Done():
	}
}

// Submit enqueues a job, blocking while the queue is full.
func (p *Pool) Submit(ctx context.Context, job Job) error {
	p.mu.RLock()
	defer p.mu.RUnlock()
	if p.closed {
		return ErrClosed
	}
	if err := ctx.Err(); err != nil {
		return err
	}
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-p.closing:
		return ErrClosed
	case p.jobs <- job:
		return nil
	}
}

// Close stops accepting new jobs, lets the workers drain the queue, and is idempotent.
func (p *Pool) Close() error {
	p.stop()
	return nil
}
EOF

cd /app/relay
go test -race -timeout 25s ./...
