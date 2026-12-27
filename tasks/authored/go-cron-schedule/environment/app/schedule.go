package cronsched

import "time"

// Next returns the next fire time after `after` on the wall clock of loc.
func (s *Schedule) Next(after time.Time, loc *time.Location) time.Time {
	if loc == nil {
		loc = time.UTC
	}
	t := after.In(loc).Truncate(time.Minute).Add(time.Minute)
	limit := t.AddDate(5, 0, 0)
	for t.Before(limit) {
		if s.month[int(t.Month())] && s.dom[t.Day()] && s.dow[int(t.Weekday())] &&
			s.hour[t.Hour()] && s.minute[t.Minute()] {
			return t
		}
		t = t.Add(time.Minute)
	}
	return time.Time{}
}
