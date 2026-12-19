package pathfold

import (
	"errors"
	"strings"
)

// Rel returns target relative to base. With folded set, the base prefix is
// compared case-insensitively; otherwise the comparison is exact. A target
// outside base is an error.
func Rel(base, target string, folded bool) (string, error) {
	base = strings.TrimSuffix(base, "/")
	target = strings.TrimSuffix(target, "/")
	if folded {
		fb := strings.ToLower(base)
		ft := strings.ToLower(target)
		if ft == fb {
			return ".", nil
		}
		if !strings.HasPrefix(ft, fb+"/") {
			return "", errors.New("target outside base")
		}
		// Slice the original target by the folded prefix length.
		return target[len(fb)+1:], nil
	}
	if target == base {
		return ".", nil
	}
	if !strings.HasPrefix(target, base+"/") {
		return "", errors.New("target outside base")
	}
	return target[len(base)+1:], nil
}
