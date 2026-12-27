#!/bin/bash
set -euo pipefail

# Ordered, leak-free worker pool. Jobs are sequenced at acceptance time under the
# pool mutex (so Submit and Close cannot race on a closing channel); workers send
# tagged outcomes to an ordered dispatcher that emits results strictly by sequence;
# Run waits for the workers and the dispatcher before returning.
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
	Err error
}

// Work processes one job payload.
type Work func(ctx context.Context, payload string) (string, error)

type jobItem struct {
	seq int
	job Job
}

type outcome struct {
	seq int
	res Result
}

// Pool is a fixed-size worker pool with a bounded job queue.
type Pool struct {
	work     Work
	jobs     chan jobItem
	outcomes chan outcome
	results  chan Result
	done     chan struct{}
	closing  chan struct{}
	workers  int
	once     sync.Once
	mu       sync.Mutex
	closed   bool
	nextSeq  int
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
		work:     work,
		jobs:     make(chan jobItem, queue),
		outcomes: make(chan outcome),
		results:  make(chan Result, workers*2),
		done:     make(chan struct{}),
		closing:  make(chan struct{}),
		workers:  workers,
	}
}

// Results returns the channel of completed jobs.
func (p *Pool) Results() <-chan Result { return p.results }

// Run starts the workers and blocks until the pool stops.
func (p *Pool) Run(ctx context.Context) error {
	var wg sync.WaitGroup
	for i := 0; i < p.workers; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			p.worker(ctx)
		}()
	}
	go func() {
		wg.Wait()
		close(p.outcomes)
	}()
	go p.dispatch()

	select {
	case <-ctx.Done():
		p.stop()
		<-p.done
		return ctx.Err()
	case <-p.done:
		return nil
	}
}

func (p *Pool) stop() {
	p.once.Do(func() {
		p.mu.Lock()
		p.closed = true
		close(p.closing)
		p.mu.Unlock()
	})
}

// dispatch reorders worker outcomes by submission sequence and closes the results
// channel once all workers are gone.
func (p *Pool) dispatch() {
	next := 0
	pending := map[int]Result{}
	emit := func() {
		for {
			res, ok := pending[next]
			if !ok {
				return
			}
			delete(pending, next)
			next++
			p.results <- res
		}
	}
	for o := range p.outcomes {
		pending[o.seq] = o.res
		emit()
	}
	emit()
	close(p.results)
	close(p.done)
}

func (p *Pool) worker(ctx context.Context) {
	for {
		select {
		case <-ctx.Done():
			return
		case item := <-p.jobs:
			p.runItem(ctx, item)
		case <-p.closing:
			// Graceful stop: finish the jobs already queued, then exit.
			for {
				select {
				case <-ctx.Done():
					return
				default:
				}
				select {
				case item := <-p.jobs:
					p.runItem(ctx, item)
				default:
					return
				}
			}
		}
	}
}

func (p *Pool) runItem(ctx context.Context, item jobItem) {
	out, err := p.work(ctx, item.job.Payload)
	o := outcome{seq: item.seq, res: Result{ID: item.job.ID, Out: out, Err: err}}
	select {
	case p.outcomes <- o:
	case <-ctx.Done():
	}
}

// Submit enqueues a job, blocking while the queue is full.
func (p *Pool) Submit(ctx context.Context, job Job) error {
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.closed {
		return ErrClosed
	}
	if err := ctx.Err(); err != nil {
		return err
	}
	seq := p.nextSeq
	select {
	case <-ctx.Done():
		return ctx.Err()
	case p.jobs <- jobItem{seq: seq, job: job}:
		p.nextSeq++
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
go test -race -timeout 45s ./...
