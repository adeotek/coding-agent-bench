package cronsched_test

import (
	"errors"
	"testing"
	"time"

	"example.test/cronsched"
)

func TestParseAndNextStepList(t *testing.T) {
	s, err := cronsched.Parse("0,15,30,45 * * * *")
	if err != nil {
		t.Fatalf("Parse: %v", err)
	}
	from := time.Date(2026, 1, 1, 10, 7, 0, 0, time.UTC)
	want := []time.Time{
		time.Date(2026, 1, 1, 10, 15, 0, 0, time.UTC),
		time.Date(2026, 1, 1, 10, 30, 0, 0, time.UTC),
	}
	cur := from
	for i, w := range want {
		next := s.Next(cur, time.UTC)
		if !next.Equal(w) {
			t.Fatalf("next[%d] = %v, want %v", i, next, w)
		}
		cur = next
	}
}

func TestWeekdayRange(t *testing.T) {
	s, err := cronsched.Parse("0 12 * * 1-5")
	if err != nil {
		t.Fatalf("Parse: %v", err)
	}
	from := time.Date(2026, 1, 2, 13, 0, 0, 0, time.UTC) // Friday afternoon
	next := s.Next(from, time.UTC)
	want := time.Date(2026, 1, 5, 12, 0, 0, 0, time.UTC) // Monday noon
	if !next.Equal(want) {
		t.Fatalf("Next = %v, want %v", next, want)
	}
}

func TestParseRejectsGarbage(t *testing.T) {
	for _, expr := range []string{"not a cron", "60 * * * *", "* * * *"} {
		if _, err := cronsched.Parse(expr); !errors.Is(err, cronsched.ErrInvalid) {
			t.Fatalf("Parse(%q) error = %v, want ErrInvalid", expr, err)
		}
	}
}
