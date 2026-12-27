package money

import "errors"

// ErrInvalidWeights marks a weights slice that cannot be split across.
var ErrInvalidWeights = errors.New("money: invalid weights")

// Split divides amount across weights proportionally. See SPEC.md invariant 1.
func Split(amount Cents, weights []int) ([]Cents, error) {
	total := 0
	for _, w := range weights {
		total += w
	}
	if len(weights) == 0 || total == 0 {
		return nil, ErrInvalidWeights
	}
	out := make([]Cents, len(weights))
	for i, w := range weights {
		out[i] = amount * Cents(w) / Cents(total)
	}
	return out, nil
}
