#!/bin/bash
set -euo pipefail

# Compare path segments instead of slicing the original target by the folded
# prefix length: Unicode case folding changes byte length, so the old slice
# landed inside the tail or past the end.
cat > /app/pathfold/pathfold.go <<'EOF'
package pathfold

import (
	"errors"
	"strings"
)

func splitPath(p string) []string {
	trimmed := strings.TrimRight(p, "/")
	if trimmed == "" {
		return nil
	}
	parts := strings.Split(trimmed, "/")
	out := make([]string, 0, len(parts))
	for i, part := range parts {
		if i == 0 && part == "" {
			continue
		}
		if part == "" || part == "." {
			continue
		}
		out = append(out, part)
	}
	return out
}

// Rel returns target relative to base. With folded set, the base prefix is
// compared case-insensitively; otherwise the comparison is exact. A target
// outside base is an error.
func Rel(base, target string, folded bool) (string, error) {
	b := splitPath(base)
	t := splitPath(target)
	if len(t) < len(b) {
		return "", errors.New("target outside base")
	}
	for i := range b {
		if folded {
			if !strings.EqualFold(b[i], t[i]) {
				return "", errors.New("target outside base")
			}
		} else if b[i] != t[i] {
			return "", errors.New("target outside base")
		}
	}
	if len(t) == len(b) {
		return ".", nil
	}
	return strings.Join(t[len(b):], "/"), nil
}
EOF

cd /app/pathfold
go test ./...
