package cronsched_test

import (
	"errors"
	"testing"
	"time"
	_ "time/tzdata"

	"example.test/cronsched"
)

func hiddenMustParse(t *testing.T, expr string) *cronsched.Schedule {
	t.Helper()
	s, err := cronsched.Parse(expr)
	if err != nil {
		t.Fatalf("Parse(%q): %v", expr, err)
	}
	return s
}

func hiddenUTC(y int, m time.Month, d, h, min int) time.Time {
	return time.Date(y, m, d, h, min, 0, 0, time.UTC)
}

func TestHiddenParseErrors(t *testing.T) {
	bad := []string{
		"", "   ", "* * * *", "* * * * * *", "60 * * * *", "* 24 * * *", "* * 0 * *",
		"* * 32 * *", "* * * 0 *", "* * * 13 *", "* * * * 8", "*/0 * * * *",
		"1/ * * * *", "1-70 * * * *", "abc * * * *", "*/15, * * * *", "@reboot",
		"@daily extra", "@nope", "0 0 * * MON-", "0 0 * * 1--2", "1,,2 * * * *",
	}
	for _, expr := range bad {
		if _, err := cronsched.Parse(expr); !errors.Is(err, cronsched.ErrInvalid) {
			t.Fatalf("Parse(%q) error = %v, want ErrInvalid", expr, err)
		}
	}
}

func TestHiddenParseFormsAndNext(t *testing.T) {
	s := hiddenMustParse(t, "*/15 * * * *")
	if got := s.Next(hiddenUTC(2026, 1, 1, 10, 7), time.UTC); !got.Equal(hiddenUTC(2026, 1, 1, 10, 15)) {
		t.Fatalf("*/15: Next = %v, want 10:15", got)
	}
	s = hiddenMustParse(t, "5-30/10 * * * *") // 5, 15, 25
	if got := s.Next(hiddenUTC(2026, 1, 1, 10, 16), time.UTC); !got.Equal(hiddenUTC(2026, 1, 1, 10, 25)) {
		t.Fatalf("5-30/10 from 10:16 = %v, want 10:25", got)
	}
	if got := s.Next(hiddenUTC(2026, 1, 1, 10, 26), time.UTC); !got.Equal(hiddenUTC(2026, 1, 1, 11, 5)) {
		t.Fatalf("5-30/10 from 10:26 = %v, want 11:05", got)
	}
	s = hiddenMustParse(t, "0 22-2 * * *") // wrapping hour range
	if got := s.Next(hiddenUTC(2026, 1, 1, 23, 30), time.UTC); !got.Equal(hiddenUTC(2026, 1, 2, 0, 0)) {
		t.Fatalf("22-2 from 23:30 = %v, want next-day 00:00", got)
	}
	if got := s.Next(hiddenUTC(2026, 1, 1, 1, 59), time.UTC); !got.Equal(hiddenUTC(2026, 1, 1, 2, 0)) {
		t.Fatalf("22-2 from 01:59 = %v, want 02:00", got)
	}
	if got := s.Next(hiddenUTC(2026, 1, 1, 3, 0), time.UTC); !got.Equal(hiddenUTC(2026, 1, 1, 22, 0)) {
		t.Fatalf("22-2 from 03:00 = %v, want 22:00", got)
	}
	s = hiddenMustParse(t, "50-10/5 * * * *") // 50, 55, 0, 5, 10
	if got := s.Next(hiddenUTC(2026, 1, 1, 10, 51), time.UTC); !got.Equal(hiddenUTC(2026, 1, 1, 10, 55)) {
		t.Fatalf("50-10/5 from 10:51 = %v, want 10:55", got)
	}
	if got := s.Next(hiddenUTC(2026, 1, 1, 10, 56), time.UTC); !got.Equal(hiddenUTC(2026, 1, 1, 11, 0)) {
		t.Fatalf("50-10/5 from 10:56 = %v, want 11:00", got)
	}
	if got := s.Next(hiddenUTC(2026, 1, 1, 11, 1), time.UTC); !got.Equal(hiddenUTC(2026, 1, 1, 11, 5)) {
		t.Fatalf("50-10/5 from 11:01 = %v, want 11:05", got)
	}
	s = hiddenMustParse(t, "0 0 1 JAN,jun *")
	if got := s.Next(hiddenUTC(2026, 2, 1, 0, 0), time.UTC); !got.Equal(hiddenUTC(2026, 6, 1, 0, 0)) {
		t.Fatalf("JAN,jun from Feb = %v, want Jun 1", got)
	}
	if got := s.Next(hiddenUTC(2026, 7, 1, 0, 0), time.UTC); !got.Equal(hiddenUTC(2027, 1, 1, 0, 0)) {
		t.Fatalf("JAN,jun from Jul = %v, want next Jan 1", got)
	}
	s = hiddenMustParse(t, "0 12 * * FRI-MON")
	if got := s.Next(hiddenUTC(2026, 1, 2, 11, 0), time.UTC); !got.Equal(hiddenUTC(2026, 1, 2, 12, 0)) {
		t.Fatalf("FRI-MON from Friday 11:00 = %v, want Friday 12:00", got)
	}
	if got := s.Next(hiddenUTC(2026, 1, 7, 12, 1), time.UTC); !got.Equal(hiddenUTC(2026, 1, 9, 12, 0)) {
		t.Fatalf("FRI-MON from Wednesday = %v, want Friday 12:00", got)
	}
	s = hiddenMustParse(t, "0 0 * * 7") // 7 = Sunday
	if got := s.Next(hiddenUTC(2026, 1, 1, 0, 0), time.UTC); !got.Equal(hiddenUTC(2026, 1, 4, 0, 0)) {
		t.Fatalf("dow 7 from Jan 1: %v, want Jan 4 (Sunday)", got)
	}
	s = hiddenMustParse(t, "0 0 1 */3 *") // months 1, 4, 7, 10
	if got := s.Next(hiddenUTC(2026, 2, 1, 0, 0), time.UTC); !got.Equal(hiddenUTC(2026, 4, 1, 0, 0)) {
		t.Fatalf("month step */3 = %v, want Apr 1", got)
	}
}

func TestHiddenDomDowOrRule(t *testing.T) {
	cases := []struct {
		expr  string
		after time.Time
		match func(day time.Time) bool
		n     int
	}{
		{"0 0 15 * MON", hiddenUTC(2026, 1, 1, 0, 1), func(d time.Time) bool {
			return d.Day() == 15 || d.Weekday() == time.Monday
		}, 10},
		{"0 0 1 * *", hiddenUTC(2026, 1, 2, 0, 0), func(d time.Time) bool { return d.Day() == 1 }, 5},
		{"0 0 * * MON", hiddenUTC(2026, 1, 1, 0, 1), func(d time.Time) bool { return d.Weekday() == time.Monday }, 6},
		{"0 0 */2 * MON", hiddenUTC(2026, 1, 1, 0, 1), func(d time.Time) bool {
			return d.Weekday() == time.Monday && d.Day()%2 == 1
		}, 6},
	}
	for _, tc := range cases {
		s := hiddenMustParse(t, tc.expr)
		cur := tc.after
		day := time.Date(cur.Year(), cur.Month(), cur.Day(), 0, 0, 0, 0, time.UTC)
		for i := 0; i < tc.n; i++ {
			for {
				cand := time.Date(day.Year(), day.Month(), day.Day(), 0, 0, 0, 0, time.UTC)
				if tc.match(day) && cand.After(cur) {
					got := s.Next(cur, time.UTC)
					if !got.Equal(cand) {
						t.Fatalf("%q: next[%d] = %v, want %v", tc.expr, i, got, cand)
					}
					cur = cand
					break
				}
				day = day.AddDate(0, 0, 1)
			}
		}
	}
}

func TestHiddenDSTSpringForward(t *testing.T) {
	ny, err := time.LoadLocation("America/New_York")
	if err != nil {
		t.Fatalf("load NY: %v", err)
	}
	s := hiddenMustParse(t, "30 2 * * *")
	from := time.Date(2026, 3, 7, 12, 0, 0, 0, ny)
	got := s.Next(from, ny)
	want := time.Date(2026, 3, 9, 2, 30, 0, 0, ny)
	if !got.Equal(want) {
		t.Fatalf("Next = %v, want %v (Mar 8 02:30 does not exist in the DST gap)", got, want)
	}
	if got.Hour() != 2 || got.Minute() != 30 || got.Location() != ny {
		t.Fatalf("returned time %v is not 02:30 in America/New_York", got)
	}
}

func TestHiddenDSTFallBack(t *testing.T) {
	ny, err := time.LoadLocation("America/New_York")
	if err != nil {
		t.Fatalf("load NY: %v", err)
	}
	s := hiddenMustParse(t, "30 1 * * *")
	from := time.Date(2026, 10, 31, 12, 0, 0, 0, ny)
	first := s.Next(from, ny)
	wantFirst := time.Date(2026, 11, 1, 5, 30, 0, 0, time.UTC) // 01:30 EDT — the earlier occurrence
	if !first.Equal(wantFirst) {
		t.Fatalf("first occurrence = %v (%v), want %v", first, first.UTC(), wantFirst)
	}
	second := s.Next(first, ny)
	wantSecond := time.Date(2026, 11, 2, 6, 30, 0, 0, time.UTC) // 01:30 EST next day
	if !second.Equal(wantSecond) {
		t.Fatalf("second occurrence = %v (%v), want %v (the repeated 01:30 must not fire twice)",
			second, second.UTC(), wantSecond)
	}
	mid := time.Date(2026, 11, 1, 6, 0, 0, 0, time.UTC) // 01:00 EST, inside the repeated hour
	if third := s.Next(mid, ny); !third.Equal(wantSecond) {
		t.Fatalf("from mid-repeat = %v (%v), want %v", third, third.UTC(), wantSecond)
	}
}

func TestHiddenStrictAfterAndSubMinute(t *testing.T) {
	s := hiddenMustParse(t, "0 12 * * *")
	if got := s.Next(hiddenUTC(2026, 1, 1, 12, 0), time.UTC); !got.Equal(hiddenUTC(2026, 1, 2, 12, 0)) {
		t.Fatalf("from exact fire instant = %v, want next day 12:00", got)
	}
	if got := s.Next(time.Date(2026, 1, 1, 11, 59, 59, 999999999, time.UTC), time.UTC); !got.Equal(hiddenUTC(2026, 1, 1, 12, 0)) {
		t.Fatalf("from 11:59:59.999999999 = %v, want 12:00 same day", got)
	}
	if got := s.Next(hiddenUTC(2026, 1, 1, 11, 59), time.UTC); !got.Equal(hiddenUTC(2026, 1, 1, 12, 0)) {
		t.Fatalf("from 11:59 = %v, want 12:00 same day", got)
	}
}

func TestHiddenMacros(t *testing.T) {
	base := hiddenUTC(2026, 3, 15, 10, 30) // a Sunday
	cases := map[string]time.Time{
		"@hourly":   hiddenUTC(2026, 3, 15, 11, 0),
		"@daily":    hiddenUTC(2026, 3, 16, 0, 0),
		"@midnight": hiddenUTC(2026, 3, 16, 0, 0),
		"@weekly":   hiddenUTC(2026, 3, 22, 0, 0),
		"@monthly":  hiddenUTC(2026, 4, 1, 0, 0),
		"@yearly":   hiddenUTC(2027, 1, 1, 0, 0),
		"@annually": hiddenUTC(2027, 1, 1, 0, 0),
	}
	for expr, want := range cases {
		s := hiddenMustParse(t, expr)
		if got := s.Next(base, time.UTC); !got.Equal(want) {
			t.Fatalf("%s: Next = %v, want %v", expr, got, want)
		}
	}
}

func TestHiddenImpossibleAndLeapDates(t *testing.T) {
	s := hiddenMustParse(t, "0 0 31 2 *")
	start := time.Now()
	if got := s.Next(hiddenUTC(2026, 1, 1, 0, 0), time.UTC); !got.IsZero() {
		t.Fatalf("Next for Feb 31 = %v, want zero time", got)
	}
	if d := time.Since(start); d > time.Second {
		t.Fatalf("Next for an impossible date took %v, want < 1s", d)
	}
	s = hiddenMustParse(t, "0 0 29 2 *")
	if got := s.Next(hiddenUTC(2096, 3, 1, 0, 0), time.UTC); !got.Equal(hiddenUTC(2104, 2, 29, 0, 0)) {
		t.Fatalf("leap across 2100: %v, want 2104-02-29", got)
	}
	if got := s.Next(hiddenUTC(2024, 2, 29, 0, 0), time.UTC); !got.Equal(hiddenUTC(2028, 2, 29, 0, 0)) {
		t.Fatalf("from exact leap day = %v, want 2028-02-29", got)
	}
}

func TestHiddenPerfManyOccurrences(t *testing.T) {
	s := hiddenMustParse(t, "59 23 31 12 *")
	cur := hiddenUTC(2000, 1, 1, 0, 0)
	start := time.Now()
	for i := 0; i < 1000; i++ {
		next := s.Next(cur, time.UTC)
		if !next.After(cur) {
			t.Fatalf("occurrence %d = %v is not strictly after %v", i, next, cur)
		}
		cur = next
	}
	if d := time.Since(start); d > time.Second {
		t.Fatalf("1000 yearly occurrences took %v, want < 1s", d)
	}
	if !cur.Equal(hiddenUTC(2999, 12, 31, 23, 59)) {
		t.Fatalf("1000th occurrence = %v, want 2999-12-31 23:59", cur)
	}
}
