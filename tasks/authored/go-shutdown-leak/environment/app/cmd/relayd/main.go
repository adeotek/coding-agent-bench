// Command relayd runs a tiny batch through the worker pool and prints the results.
package main

import (
	"context"
	"fmt"
	"os"
	"strings"

	"example.test/relay/internal/pool"
)

func main() {
	work := func(_ context.Context, payload string) (string, error) {
		return strings.ToUpper(payload), nil
	}
	p := pool.New(2, 4, work)
	ctx := context.Background()
	done := make(chan error, 1)
	go func() { done <- p.Run(ctx) }()

	for i, word := range os.Args[1:] {
		if err := p.Submit(ctx, pool.Job{ID: i, Payload: word}); err != nil {
			fmt.Fprintln(os.Stderr, "submit:", err)
			os.Exit(1)
		}
	}
	if err := p.Close(); err != nil {
		fmt.Fprintln(os.Stderr, "close:", err)
		os.Exit(1)
	}
	if err := <-done; err != nil {
		fmt.Fprintln(os.Stderr, "run:", err)
		os.Exit(1)
	}
	for res := range p.Results() {
		if res.Err != nil {
			fmt.Printf("%d error %v\n", res.ID, res.Err)
			continue
		}
		fmt.Printf("%d %s\n", res.ID, res.Out)
	}
}
