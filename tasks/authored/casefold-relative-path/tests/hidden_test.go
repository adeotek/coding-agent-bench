package pathfold

import (
	"math/rand"
	"path/filepath"
	"strings"
	"testing"
)

func TestHiddenUnicodeFoldTable(t *testing.T) {
	cases := []struct {
		base    string
		target  string
		folded  bool
		want    string
		wantErr bool
	}{
		{"C:/A/İx", "c:/a/İx/leaf", true, "leaf", false},
		{"C:/A/ẞ", "c:/a/ß/file", true, "file", false},
		{"/data/Kelvin", "/DATA/kelvin/x", true, "x", false},
		{"C:/A/İx", "c:/a/İx/LEAF", true, "LEAF", false},
		{"/a/İ", "/a/İ/tail", true, "tail", false},
		{"/a/ẞ", "/a/ẞ", true, ".", false},
		{"/a/β", "/a/Β/x", true, "x", false},
		{"/a/b", "/a/bc", true, "", true},
		{"/a/b", "/a/b", false, ".", false},
		{"/a/b", "/a/b/", false, ".", false},
		{"/a/b", "/a/b/c", true, "c", false},
		{"C:/a/İx", "c:/a/İx", true, ".", false},
		{"C:/a/İx", "c:/a/İ", true, "", true},
		{"/a/İx", "/a/İx/ẞstyle/out.txt", true, "ẞstyle/out.txt", false},
	}
	for _, tc := range cases {
		got, err := Rel(tc.base, tc.target, tc.folded)
		if tc.wantErr {
			if err == nil {
				t.Fatalf("Rel(%q, %q, %v) = %q, want error", tc.base, tc.target, tc.folded, got)
			}
			continue
		}
		if err != nil {
			t.Fatalf("Rel(%q, %q, %v) error: %v", tc.base, tc.target, tc.folded, err)
		}
		if got != tc.want {
			t.Fatalf("Rel(%q, %q, %v) = %q, want %q", tc.base, tc.target, tc.folded, got, tc.want)
		}
	}
}

func TestHiddenAsciiDifferential(t *testing.T) {
	rng := rand.New(rand.NewSource(20261219))
	const letters = "abcdefghijklmnopqrstuvwxyz"
	seg := func() string {
		n := 1 + rng.Intn(6)
		b := make([]byte, n)
		for i := range b {
			b[i] = letters[rng.Intn(len(letters))]
		}
		return string(b)
	}
	for i := 0; i < 200; i++ {
		baseParts := make([]string, 1+rng.Intn(3))
		for j := range baseParts {
			baseParts[j] = seg()
		}
		tailParts := make([]string, 1+rng.Intn(3))
		for j := range tailParts {
			tailParts[j] = seg()
		}
		base := "/" + strings.Join(baseParts, "/")
		target := base + "/" + strings.Join(tailParts, "/")

		want, err := filepath.Rel(base, target)
		if err != nil {
			t.Fatalf("filepath.Rel(%q, %q): %v", base, target, err)
		}
		got, err := Rel(base, target, false)
		if err != nil || got != want {
			t.Fatalf("Rel(%q, %q, false) = %q, %v; want %q (filepath.Rel)", base, target, got, err, want)
		}

		foldedBase := "/" + strings.ToUpper(strings.Join(baseParts, "/"))
		foldedTarget := "/" + strings.ToUpper(strings.Join(baseParts, "/")) + "/" +
			strings.ToUpper(strings.Join(tailParts, "/"))
		wantTail := strings.ToUpper(strings.Join(tailParts, "/"))
		got, err = Rel(base, foldedTarget, true)
		if err != nil || got != wantTail {
			t.Fatalf("Rel(%q, %q, true) = %q, %v; want %q", base, foldedTarget, got, err, wantTail)
		}
		if _, err := Rel(base, foldedTarget, false); err == nil {
			t.Fatalf("Rel(%q, %q, false) must reject a differently-cased prefix", base, foldedTarget)
		}
		if _, err := Rel(base, foldedBase+"x/y", false); err == nil {
			t.Fatalf("Rel(%q, %q, false) must reject an outside target", base, foldedBase+"x/y")
		}
	}
}
