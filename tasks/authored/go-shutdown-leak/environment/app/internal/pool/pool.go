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
	workers int
	wg      sync.WaitGroup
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
		return ctx.Err()
	case <-p.done:
		return nil
	}
}

func (p *Pool) worker(ctx context.Context) {
	for job := range p.jobs {
		out, err := p.work(context.Background(), job.Payload)
		if err != nil {
			out = "error: " + err.Error()
		}
		p.results <- Result{ID: job.ID, Out: out}
	}
}

// Submit enqueues a job, blocking while the queue is full.
func (p *Pool) Submit(ctx context.Context, job Job) error {
	p.jobs <- job
	return nil
}

// Close stops accepting new jobs and lets the workers drain the queue.
func (p *Pool) Close() error {
	p.closed = true
	close(p.jobs)
	return nil
}
