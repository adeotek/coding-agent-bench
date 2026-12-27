// Command cronnext prints the next fire times of a cron expression.
package main

import (
	"flag"
	"fmt"
	"os"
	"time"

	"example.test/cronsched"
)

func main() {
	n := flag.Int("n", 5, "number of fire times")
	locName := flag.String("loc", "UTC", "IANA timezone name")
	flag.Parse()
	if flag.NArg() != 1 {
		fmt.Fprintln(os.Stderr, "usage: cronnext [-n N] [-loc TZ] '<expression>'")
		os.Exit(2)
	}
	loc, err := time.LoadLocation(*locName)
	if err != nil {
		fmt.Fprintln(os.Stderr, "load location:", err)
		os.Exit(1)
	}
	sched, err := cronsched.Parse(flag.Arg(0))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	t := time.Now()
	for i := 0; i < *n; i++ {
		t = sched.Next(t, loc)
		if t.IsZero() {
			fmt.Println("no occurrence")
			return
		}
		fmt.Println(t.Format(time.RFC3339))
	}
}
