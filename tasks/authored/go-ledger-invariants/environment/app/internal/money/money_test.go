package money_test

import (
	"testing"

	"example.test/ledger/internal/money"
)

func TestStringParseRoundTrip(t *testing.T) {
	cases := []struct {
		text  string
		cents money.Cents
	}{
		{"0.00", 0},
		{"12.34", 1234},
		{"-0.05", -5},
		{"100.00", 10000},
	}
	for _, tc := range cases {
		got, err := money.Parse(tc.text)
		if err != nil || got != tc.cents {
			t.Fatalf("Parse(%q) = %d, %v; want %d", tc.text, got, err, tc.cents)
		}
		if s := got.String(); s != tc.text {
			t.Fatalf("Cents(%d).String() = %q, want %q", got, s, tc.text)
		}
	}
	if _, err := money.Parse("12.3"); err == nil {
		t.Fatal("Parse(\"12.3\") succeeded, want an error")
	}
}

func TestSplitEven(t *testing.T) {
	parts, err := money.Split(100, []int{1, 1})
	if err != nil {
		t.Fatalf("Split: %v", err)
	}
	if len(parts) != 2 || parts[0] != 50 || parts[1] != 50 {
		t.Fatalf("Split(100, [1 1]) = %v, want [50 50]", parts)
	}
}
