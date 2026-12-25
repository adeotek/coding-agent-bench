// Package money holds signed integer-cent amounts and split allocation.
package money

import (
	"errors"
	"fmt"
	"strconv"
	"strings"
)

// Cents is an amount in minor units.
type Cents int64

// ErrInvalid marks an unparseable amount.
var ErrInvalid = errors.New("money: invalid amount")

// String renders the amount with two decimals ("12.34", "-0.05").
func (c Cents) String() string {
	sign := ""
	v := int64(c)
	if v < 0 {
		sign = "-"
		v = -v
	}
	return fmt.Sprintf("%s%d.%02d", sign, v/100, v%100)
}

// Parse reads a two-decimal amount ("12.34", "-0.05", "7.00").
func Parse(s string) (Cents, error) {
	t := strings.TrimSpace(s)
	if t == "" {
		return 0, fmt.Errorf("parse %q: %w", s, ErrInvalid)
	}
	neg := false
	if strings.HasPrefix(t, "-") {
		neg = true
		t = t[1:]
	}
	parts := strings.Split(t, ".")
	if len(parts) > 2 || parts[0] == "" || (len(parts) == 2 && len(parts[1]) != 2) {
		return 0, fmt.Errorf("parse %q: %w", s, ErrInvalid)
	}
	whole, err := strconv.ParseInt(parts[0], 10, 64)
	if err != nil || whole < 0 {
		return 0, fmt.Errorf("parse %q: %w", s, ErrInvalid)
	}
	var frac int64
	if len(parts) == 2 {
		frac, err = strconv.ParseInt(parts[1], 10, 64)
		if err != nil || frac < 0 || frac > 99 {
			return 0, fmt.Errorf("parse %q: %w", s, ErrInvalid)
		}
	}
	cents := whole*100 + frac
	if neg {
		cents = -cents
	}
	return Cents(cents), nil
}
