// Command append appends one record to a journal file under the cross-process lock.
package main

import (
	"flag"
	"fmt"
	"os"
	"time"

	"example.test/journal/internal/lock"
)

func main() {
	lockPath := flag.String("lock", "", "lock file path")
	journalPath := flag.String("journal", "", "journal file path")
	value := flag.String("value", "", "record to append")
	timeout := flag.Duration("timeout", 10*time.Second, "lock acquire timeout")
	hold := flag.Duration("hold", 0, "keep the lock for this long after appending")
	flag.Parse()
	if *lockPath == "" || *journalPath == "" || *value == "" {
		fmt.Fprintln(os.Stderr, "usage: append -lock PATH -journal PATH -value TEXT [-timeout DUR] [-hold DUR]")
		os.Exit(2)
	}
	l, err := lock.Acquire(*lockPath, *timeout)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	defer func() { _ = l.Release() }()
	f, err := os.OpenFile(*journalPath, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o644)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	_, werr := f.WriteString(*value + "\n")
	cerr := f.Close()
	if werr != nil || cerr != nil {
		fmt.Fprintln(os.Stderr, "write journal:", werr, cerr)
		os.Exit(1)
	}
	if *hold > 0 {
		time.Sleep(*hold)
	}
}
