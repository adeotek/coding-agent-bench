package pathfold

import "testing"

func TestRelAscii(t *testing.T) {
	cases := []struct {
		name    string
		base    string
		target  string
		folded  bool
		want    string
		wantErr bool
	}{
		{"posix child", "/a/b", "/a/b/c/d", false, "c/d", false},
		{"posix same", "/a/b", "/a/b", false, ".", false},
		{"windows folded drive", "C:/a/b", "c:/a/b/c", true, "c", false},
		{"windows exact case differs", "C:/a/b", "c:/a/b/c", false, "", true},
		{"outside by shared prefix", "/a/b", "/a/bc/d", false, "", true},
		{"outside shorter target", "/a/b", "/a", false, "", true},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got, err := Rel(tc.base, tc.target, tc.folded)
			if tc.wantErr {
				if err == nil {
					t.Fatalf("Rel(%q, %q, %v) = %q, want error", tc.base, tc.target, tc.folded, got)
				}
				return
			}
			if err != nil {
				t.Fatalf("Rel(%q, %q, %v) error: %v", tc.base, tc.target, tc.folded, err)
			}
			if got != tc.want {
				t.Fatalf("Rel(%q, %q, %v) = %q, want %q", tc.base, tc.target, tc.folded, got, tc.want)
			}
		})
	}
}

func TestRelUnicodeFold(t *testing.T) {
	cases := []struct {
		name   string
		base   string
		target string
		want   string
	}{
		{"dotted I prefix shrinks under lowercasing", "C:/A/İx", "c:/a/İx/leaf", "leaf"},
		{"sharp S prefix shrinks under lowercasing", "C:/A/ẞ", "c:/a/ß/file", "file"},
		{"Kelvin sign prefix", "/data/Kelvin", "/data/kelvin/out.txt", "out.txt"},
		{"tail keeps original spelling", "/data/İx", "/data/İx/ẞleaf", "ẞleaf"},
		{"target same as base folded", "C:/A/İx", "c:/a/İx", "."},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got, err := Rel(tc.base, tc.target, true)
			if err != nil {
				t.Fatalf("Rel(%q, %q, true) error: %v", tc.base, tc.target, err)
			}
			if got != tc.want {
				t.Fatalf("Rel(%q, %q, true) = %q, want %q", tc.base, tc.target, got, tc.want)
			}
		})
	}
}
