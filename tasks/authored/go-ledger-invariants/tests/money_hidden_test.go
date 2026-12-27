package money_test

import (
	"errors"
	"math"
	"testing"

	"example.test/ledger/internal/money"
)

func hiddenSumParts(parts []money.Cents) money.Cents {
	var s money.Cents
	for _, p := range parts {
		s += p
	}
	return s
}

func TestHiddenParseEdges(t *testing.T) {
	okCases := []struct {
		text string
		want money.Cents
		str  string
	}{
		{"0.00", 0, "0.00"},
		{"1", 100, "1.00"},
		{"-0.00", 0, "0.00"},
		{"007.50", 750, "7.50"},
		{"12.34", 1234, "12.34"},
		{"-12.34", -1234, "-12.34"},
		{"92233720368547758.07", math.MaxInt64, "92233720368547758.07"},
	}
	for _, tc := range okCases {
		got, err := money.Parse(tc.text)
		if err != nil || got != tc.want {
			t.Fatalf("Parse(%q) = %d, %v; want %d", tc.text, got, err, tc.want)
		}
		if s := got.String(); s != tc.str {
			t.Fatalf("Cents(%d).String() = %q, want %q", got, s, tc.str)
		}
	}
	bad := []string{
		"", "   ", ".50", "1.5", "1.234", "+1.00", "1,000.00", "1.-2", "--1.00",
		"1.0a", "12.34 5", "92233720368547758.08", "-92233720368547758.09",
	}
	for _, text := range bad {
		if _, err := money.Parse(text); !errors.Is(err, money.ErrInvalid) {
			t.Fatalf("Parse(%q) error = %v, want ErrInvalid", text, err)
		}
	}
}

func TestHiddenSplitIsExact(t *testing.T) {
	cases := []struct {
		amount  money.Cents
		weights []int
		want    []money.Cents
	}{
		{100, []int{1, 1, 1}, []money.Cents{34, 33, 33}},
		{101, []int{1, 1, 1}, []money.Cents{34, 34, 33}},
		{1, []int{1, 1, 1}, []money.Cents{1, 0, 0}},
		{5, []int{1, 2, 3}, []money.Cents{1, 2, 2}},
		{-101, []int{1, 1, 1}, []money.Cents{-34, -34, -33}},
		{100, []int{0, 4}, []money.Cents{0, 100}},
		{7, []int{0, 1, 0}, []money.Cents{0, 7, 0}},
	}
	for _, tc := range cases {
		got, err := money.Split(tc.amount, tc.weights)
		if err != nil {
			t.Fatalf("Split(%d, %v) error: %v", tc.amount, tc.weights, err)
		}
		if len(got) != len(tc.want) {
			t.Fatalf("Split(%d, %v) len = %d, want %d", tc.amount, tc.weights, len(got), len(tc.want))
		}
		for i := range tc.want {
			if got[i] != tc.want[i] {
				t.Fatalf("Split(%d, %v) = %v, want %v", tc.amount, tc.weights, got, tc.want)
			}
		}
		if s := hiddenSumParts(got); s != tc.amount {
			t.Fatalf("Split(%d, %v) sums to %d, want %d", tc.amount, tc.weights, s, tc.amount)
		}
	}
}

func TestHiddenSplitInvariants(t *testing.T) {
	for amount := money.Cents(1); amount <= 40; amount++ {
		for _, weights := range [][]int{{1, 1, 1}, {2, 3, 5}, {1, 4, 4, 1}, {7, 1, 1, 1, 1, 1, 1, 1}} {
			parts, err := money.Split(amount, weights)
			if err != nil {
				t.Fatalf("Split(%d, %v): %v", amount, weights, err)
			}
			if len(parts) != len(weights) {
				t.Fatalf("Split(%d, %v) len = %d, want %d", amount, weights, len(parts), len(weights))
			}
			total := 0
			for _, w := range weights {
				total += w
			}
			var sum money.Cents
			extras := 0
			for i, w := range weights {
				num := int64(amount) * int64(w)
				floor := money.Cents(num / int64(total))
				ceil := floor
				if num%int64(total) != 0 {
					ceil = floor + 1
				}
				p := parts[i]
				if p != floor && p != ceil {
					t.Fatalf("Split(%d, %v) part %d = %d, want floor %d or ceil %d",
						amount, weights, i, p, floor, ceil)
				}
				if p == ceil && ceil != floor {
					extras++
				}
				sum += p
			}
			if sum != amount {
				t.Fatalf("Split(%d, %v) = %v sums to %d, want %d", amount, weights, parts, sum, amount)
			}
			left := int64(amount)
			for _, w := range weights {
				left -= int64(amount) * int64(w) / int64(total)
			}
			if extras != int(left) {
				t.Fatalf("Split(%d, %v) = %v: %d parts rounded up, want %d", amount, weights, parts, extras, left)
			}
		}
	}
}

func TestHiddenSplitRejectsBadWeights(t *testing.T) {
	for _, w := range [][]int{{}, {0, 0}, {1, -1}, {-3, 5}} {
		if _, err := money.Split(100, w); !errors.Is(err, money.ErrInvalidWeights) {
			t.Fatalf("Split(100, %v) error = %v, want ErrInvalidWeights", w, err)
		}
	}
}
