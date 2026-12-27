#!/bin/bash
set -euo pipefail

# Full 5-field cron parser (lists, ranges with wrap, steps, names, 7=Sunday,
# macros) plus a field-wise next-occurrence search with explicit wall-clock
# resolution for DST gaps and ambiguous times.
cat > /app/cronsched/parse.go <<'EOF'
// Package cronsched parses 5-field cron expressions and computes their next fire times.
package cronsched

import (
	"errors"
	"fmt"
	"strconv"
	"strings"
)

// ErrInvalid marks an expression that is not a valid cron schedule.
var ErrInvalid = errors.New("cronsched: invalid expression")

var macros = map[string]string{
	"@yearly":   "0 0 1 1 *",
	"@annually": "0 0 1 1 *",
	"@monthly":  "0 0 1 * *",
	"@weekly":   "0 0 * * 0",
	"@daily":    "0 0 * * *",
	"@midnight": "0 0 * * *",
	"@hourly":   "0 * * * *",
}

var monthNames = map[string]int{
	"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
	"JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

var dowNames = map[string]int{
	"SUN": 0, "MON": 1, "TUE": 2, "WED": 3, "THU": 4, "FRI": 5, "SAT": 6,
}

// Schedule is a parsed 5-field cron expression.
type Schedule struct {
	minute  uint64
	hour    uint64
	dom     uint64
	month   uint64
	dow     uint64
	domStar bool
	dowStar bool
}

// Parse parses a 5-field cron expression or a supported @macro.
func Parse(expr string) (*Schedule, error) {
	text := strings.TrimSpace(expr)
	if text == "" {
		return nil, fmt.Errorf("%w: empty expression", ErrInvalid)
	}
	if strings.HasPrefix(text, "@") {
		expanded, ok := macros[strings.ToLower(text)]
		if !ok {
			return nil, fmt.Errorf("%w: unknown macro %q", ErrInvalid, text)
		}
		text = expanded
	}
	fields := strings.Fields(text)
	if len(fields) != 5 {
		return nil, fmt.Errorf("%w: need 5 fields, got %d", ErrInvalid, len(fields))
	}
	s := &Schedule{
		domStar: strings.HasPrefix(fields[2], "*"),
		dowStar: strings.HasPrefix(fields[4], "*"),
	}
	var err error
	if s.minute, err = parseField(fields[0], 0, 59, nil); err != nil {
		return nil, err
	}
	if s.hour, err = parseField(fields[1], 0, 23, nil); err != nil {
		return nil, err
	}
	if s.dom, err = parseField(fields[2], 1, 31, nil); err != nil {
		return nil, err
	}
	if s.month, err = parseField(fields[3], 1, 12, monthNames); err != nil {
		return nil, err
	}
	if s.dow, err = parseField(fields[4], 0, 7, dowNames); err != nil {
		return nil, err
	}
	// 7 is an alias for Sunday.
	if s.dow&(1<<7) != 0 {
		s.dow |= 1
		s.dow &^= 1 << 7
	}
	return s, nil
}

func parseField(field string, min, max int, names map[string]int) (uint64, error) {
	var mask uint64
	for _, part := range strings.Split(field, ",") {
		part = strings.TrimSpace(part)
		if part == "" {
			return 0, fmt.Errorf("%w: empty list item in %q", ErrInvalid, field)
		}
		base := part
		step := 1
		hasStep := false
		if strings.Contains(part, "/") {
			pieces := strings.Split(part, "/")
			if len(pieces) != 2 {
				return 0, fmt.Errorf("%w: bad step %q", ErrInvalid, part)
			}
			base = pieces[0]
			v, err := strconv.Atoi(pieces[1])
			if err != nil || v < 1 {
				return 0, fmt.Errorf("%w: bad step %q", ErrInvalid, part)
			}
			step = v
			hasStep = true
		}
		var lo, hi int
		switch {
		case base == "*":
			lo, hi = min, max
		case strings.Contains(base, "-"):
			bounds := strings.SplitN(base, "-", 2)
			a, err1 := parseValue(bounds[0], names)
			b, err2 := parseValue(bounds[1], names)
			if err1 != nil || err2 != nil || a < min || a > max || b < min || b > max {
				return 0, fmt.Errorf("%w: bad range %q", ErrInvalid, part)
			}
			lo, hi = a, b
		default:
			a, err := parseValue(base, names)
			if err != nil || a < min || a > max {
				return 0, fmt.Errorf("%w: bad value %q", ErrInvalid, part)
			}
			lo, hi = a, max
			if !hasStep {
				hi = a
			}
		}
		span := hi - lo
		if span < 0 {
			span += max - min + 1
		}
		for i := 0; i <= span; i += step {
			v := lo + i
			if v > max {
				v = min + (v - max - 1)
			}
			mask |= 1 << uint(v)
		}
	}
	return mask, nil
}

func parseValue(text string, names map[string]int) (int, error) {
	if names != nil {
		if v, ok := names[strings.ToUpper(text)]; ok {
			return v, nil
		}
	}
	return strconv.Atoi(text)
}
EOF

cat > /app/cronsched/schedule.go <<'EOF'
package cronsched

import "time"

// Next returns the earliest fire time strictly after `after`, resolved on the
// wall clock of loc. Nonexistent local times (DST gap) are skipped; ambiguous
// local times (DST repeat) fire once at the earlier instant.
func (s *Schedule) Next(after time.Time, loc *time.Location) time.Time {
	if loc == nil {
		loc = time.UTC
	}
	local := after.In(loc)
	y, m, d := local.Date()
	start := time.Date(y, m, d, 0, 0, 0, 0, time.UTC)
	const maxDays = 366*400 + 1
	for offset := 0; offset < maxDays; offset++ {
		day := start.AddDate(0, 0, offset)
		mm := int(day.Month())
		if s.month&(1<<uint(mm)) == 0 {
			continue
		}
		dd := day.Day()
		if !s.dayMatches(day.Weekday(), dd) {
			continue
		}
		for h := 0; h < 24; h++ {
			if s.hour&(1<<uint(h)) == 0 {
				continue
			}
			for mi := 0; mi < 60; mi++ {
				if s.minute&(1<<uint(mi)) == 0 {
					continue
				}
				inst, ok := localInstant(day.Year(), mm, dd, h, mi, loc)
				if !ok || !inst.After(after) {
					continue
				}
				return inst.In(loc)
			}
		}
	}
	return time.Time{}
}

func (s *Schedule) dayMatches(weekday time.Weekday, day int) bool {
	domOK := s.dom&(1<<uint(day)) != 0
	dowOK := s.dow&(1<<uint(int(weekday))) != 0
	if s.domStar || s.dowStar {
		return domOK && dowOK
	}
	return domOK || dowOK
}

// localInstant resolves a local wall-clock time in loc. It returns every zone
// offset in effect around the wall time, keeps the candidates whose local wall
// time actually equals the target, and returns the earliest instant; ok is false
// for a wall time that does not exist (DST spring-forward gap).
func localInstant(y, m, d, h, min int, loc *time.Location) (time.Time, bool) {
	wallUTC := time.Date(y, time.Month(m), d, h, min, 0, 0, time.UTC)
	var offsets []int
	addOffset := func(t time.Time) {
		_, off := t.In(loc).Zone()
		for _, o := range offsets {
			if o == off {
				return
			}
		}
		offsets = append(offsets, off)
	}
	addOffset(wallUTC.Add(-72 * time.Hour))
	addOffset(wallUTC)
	addOffset(wallUTC.Add(72 * time.Hour))
	for _, off := range append([]int{}, offsets...) {
		guess := wallUTC.Add(-time.Duration(off) * time.Second)
		addOffset(guess.Add(-2 * time.Hour))
		addOffset(guess.Add(2 * time.Hour))
	}
	var best time.Time
	found := false
	for _, off := range offsets {
		inst := wallUTC.Add(-time.Duration(off) * time.Second)
		ly, lm, ld := inst.In(loc).Date()
		lh, lmin, ls := inst.In(loc).Clock()
		if ly == y && int(lm) == m && ld == d && lh == h && lmin == min && ls == 0 {
			if !found || inst.Before(best) {
				best = inst
				found = true
			}
		}
	}
	return best, found
}
EOF

cd /app/cronsched
go test ./...
