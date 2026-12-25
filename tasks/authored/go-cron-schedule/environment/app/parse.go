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

// Schedule is a parsed 5-field cron expression.
type Schedule struct {
	minute map[int]bool
	hour   map[int]bool
	dom    map[int]bool
	month  map[int]bool
	dow    map[int]bool
}

// Parse parses a 5-field cron expression.
func Parse(expr string) (*Schedule, error) {
	fields := strings.Fields(expr)
	if len(fields) != 5 {
		return nil, fmt.Errorf("%w: need 5 fields, got %d", ErrInvalid, len(fields))
	}
	s := &Schedule{}
	var err error
	if s.minute, err = parseSimple(fields[0], 0, 59); err != nil {
		return nil, err
	}
	if s.hour, err = parseSimple(fields[1], 0, 23); err != nil {
		return nil, err
	}
	if s.dom, err = parseSimple(fields[2], 1, 31); err != nil {
		return nil, err
	}
	if s.month, err = parseSimple(fields[3], 1, 12); err != nil {
		return nil, err
	}
	if s.dow, err = parseSimple(fields[4], 0, 6); err != nil {
		return nil, err
	}
	return s, nil
}

func parseSimple(field string, min, max int) (map[int]bool, error) {
	set := map[int]bool{}
	for _, part := range strings.Split(field, ",") {
		if part == "*" {
			for v := min; v <= max; v++ {
				set[v] = true
			}
			continue
		}
		if strings.Contains(part, "-") {
			bounds := strings.SplitN(part, "-", 2)
			lo, err1 := strconv.Atoi(bounds[0])
			hi, err2 := strconv.Atoi(bounds[1])
			if err1 != nil || err2 != nil || lo < min || hi > max || lo > hi {
				return nil, fmt.Errorf("%w: bad range %q", ErrInvalid, part)
			}
			for v := lo; v <= hi; v++ {
				set[v] = true
			}
			continue
		}
		v, err := strconv.Atoi(part)
		if err != nil || v < min || v > max {
			return nil, fmt.Errorf("%w: bad value %q", ErrInvalid, part)
		}
		set[v] = true
	}
	return set, nil
}
