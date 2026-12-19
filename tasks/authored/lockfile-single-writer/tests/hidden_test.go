package lock

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"testing"
	"time"
)

const (
	stressIters = 20
	stressProcs = 3
)

// TestHelperProcess is the child process entry point for the cross-process stress.
func TestHelperProcess(t *testing.T) {
	if os.Getenv("LOCK_STRESS_HELPER") != "1" {
		return
	}
	os.Exit(stressChild())
}

func stressChild() int {
	dir := os.Getenv("LOCK_STRESS_DIR")
	lockPath := filepath.Join(dir, "stress.lock")
	counterPath := filepath.Join(dir, "counter.txt")
	insidePath := filepath.Join(dir, "inside")
	readyPath := os.Getenv("LOCK_STRESS_READY")
	goPath := filepath.Join(dir, "go")
	deadline := time.Now().Add(30 * time.Second)

	if err := os.WriteFile(readyPath, []byte("ready"), 0o644); err != nil {
		fmt.Fprintln(os.Stderr, "ready:", err)
		return 2
	}
	for {
		if _, err := os.Stat(goPath); err == nil {
			break
		}
		if time.Now().After(deadline) {
			fmt.Fprintln(os.Stderr, "barrier timeout")
			return 3
		}
		time.Sleep(2 * time.Millisecond)
	}

	for i := 0; i < stressIters; i++ {
		l, err := Acquire(lockPath, 20*time.Second)
		if err != nil {
			fmt.Fprintf(os.Stderr, "acquire: %v\n", err)
			return 4
		}
		// The exclusive marker catches two holders inside the critical section even if
		// the counter update happens not to lose a write.
		f, err := os.OpenFile(insidePath, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
		if err != nil {
			fmt.Fprintf(os.Stderr, "overlap: %v\n", err)
			_ = l.Release()
			return 5
		}
		_ = f.Close()

		data, _ := os.ReadFile(counterPath)
		n, _ := strconv.Atoi(strings.TrimSpace(string(data)))
		time.Sleep(5 * time.Millisecond)
		if err := os.WriteFile(counterPath, []byte(strconv.Itoa(n+1)), 0o644); err != nil {
			fmt.Fprintln(os.Stderr, "counter write:", err)
			_ = l.Release()
			return 6
		}
		if err := os.Remove(insidePath); err != nil {
			fmt.Fprintln(os.Stderr, "inside remove:", err)
			_ = l.Release()
			return 7
		}
		if err := l.Release(); err != nil {
			fmt.Fprintln(os.Stderr, "release:", err)
			return 8
		}
	}
	return 0
}

func TestHiddenStressAcrossProcesses(t *testing.T) {
	dir := t.TempDir()
	if err := os.WriteFile(filepath.Join(dir, "counter.txt"), []byte("0"), 0o644); err != nil {
		t.Fatal(err)
	}
	cmds := make([]*exec.Cmd, stressProcs)
	outs := make([]*strings.Builder, stressProcs)
	errs := make([]*strings.Builder, stressProcs)
	ready := make([]string, stressProcs)

	for i := 0; i < stressProcs; i++ {
		ready[i] = filepath.Join(dir, fmt.Sprintf("ready-%d", i))
		outBuf, errBuf := &strings.Builder{}, &strings.Builder{}
		cmd := exec.Command(os.Args[0], "-test.run=^TestHelperProcess$", "-test.v")
		cmd.Env = append(os.Environ(),
			"LOCK_STRESS_HELPER=1",
			"LOCK_STRESS_DIR="+dir,
			"LOCK_STRESS_READY="+ready[i],
		)
		cmd.Stdout = outBuf
		cmd.Stderr = errBuf
		if err := cmd.Start(); err != nil {
			t.Fatalf("start child %d: %v", i, err)
		}
		cmds[i] = cmd
		outs[i] = outBuf
		errs[i] = errBuf
	}

	deadline := time.Now().Add(30 * time.Second)
	for {
		all := true
		for _, r := range ready {
			if _, err := os.Stat(r); err != nil {
				all = false
				break
			}
		}
		if all {
			break
		}
		if time.Now().After(deadline) {
			t.Fatal("children never reached the barrier")
		}
		time.Sleep(5 * time.Millisecond)
	}
	if err := os.WriteFile(filepath.Join(dir, "go"), []byte("go"), 0o644); err != nil {
		t.Fatal(err)
	}

	failed := false
	for i, cmd := range cmds {
		err := cmd.Wait()
		out := outs[i].String() + errs[i].String()
		if err != nil {
			failed = true
			t.Errorf("child %d failed: %v\n%s", i, err, out)
			continue
		}
		if strings.Contains(out, "DATA RACE") {
			failed = true
			t.Errorf("child %d hit the race detector:\n%s", i, out)
		}
	}
	if failed {
		return
	}

	data, err := os.ReadFile(filepath.Join(dir, "counter.txt"))
	if err != nil {
		t.Fatal(err)
	}
	n, _ := strconv.Atoi(strings.TrimSpace(string(data)))
	if n != stressProcs*stressIters {
		t.Fatalf("counter = %d, want %d: updates were lost or serialization broke", n, stressProcs*stressIters)
	}
	if _, err := os.Stat(filepath.Join(dir, "inside")); err == nil {
		t.Fatal("critical-section marker left behind")
	}
}
