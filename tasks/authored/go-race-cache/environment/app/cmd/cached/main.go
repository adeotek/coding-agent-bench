// Command cached exercises the TTL cache from the command line.
package main

import (
	"fmt"
	"os"
	"time"

	"example.test/sessioncache/internal/cache"
)

func main() {
	c := cache.New(16, 5*time.Second, nil)
	for i, arg := range os.Args[1:] {
		key := fmt.Sprintf("k%d", i)
		c.Set(key, arg)
		fmt.Printf("%s=%s\n", key, arg)
	}
	st := c.Stats()
	fmt.Printf("entries=%d sets=%d live=%d\n", st.Entries, st.Sets, st.Live)
}
