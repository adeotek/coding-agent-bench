`/app/cronsched` is a Go module (`example.test/cronsched`) with a cron schedule calculator:

```go
var ErrInvalid error

type Schedule struct{ /* ... */ }

func Parse(expr string) (*Schedule, error)
func (s *Schedule) Next(after time.Time, loc *time.Location) time.Time
```

The basic tests pass, but the implementation only covers a tiny subset of cron syntax and gets
day matching, timezones and large gaps between occurrences wrong. Implement the full contract:

**Expression syntax** — standard 5-field cron (`minute hour day-of-month month day-of-week`),
whitespace-separated:

- A field is a comma-separated list of items. An item is `*`, a value `n`, a range `a-b`
  (inclusive; may wrap when `a > b`, e.g. `22-2` for hours or `FRI-MON` for weekday), an optional
  step suffix `/s` (`s >= 1`) on `*`, a range, or a value (`n/s` means `n..max` with step `s`).
  Steps count across the range in order, wrapping included (`50-10/5` → 50, 55, 0, 5, 10).
- Ranges: minute 0–59, hour 0–23, day-of-month 1–31, month 1–12, day-of-week 0–7.
- Month names `JAN`…`DEC` and weekday names `SUN`…`SAT` (case-insensitive) are accepted in place of
  numbers in the month and day-of-week fields, including range endpoints.
- Day-of-week `7` is an alias for Sunday (`0`).
- Macros: `@yearly` / `@annually` = `0 0 1 1 *`, `@monthly` = `0 0 1 * *`, `@weekly` =
  `0 0 * * 0`, `@daily` / `@midnight` = `0 0 * * *`, `@hourly` = `0 * * * *`.
- Anything else — wrong field count, out-of-range value, step `0`, malformed list/range/name, an
  unknown macro such as `@reboot` — returns an error wrapping `ErrInvalid`.

**Day matching (Vixie cron):** if the day-of-month field text or the day-of-week field text starts
with `*`, the day matches when the day-of-month restriction **and** the day-of-week restriction
both match; when neither field starts with `*`, the day matches when **either** restriction
matches.

**`Next(after, loc)`** returns the earliest instant strictly after `after` whose local wall clock
(minute precision) matches the schedule in `loc` (nil `loc` means UTC):

- Wall-clock semantics: the matching time is resolved in `loc`. A local time that does not exist
  (a daylight-saving spring-forward gap) never fires. A local time that occurs twice (a
  daylight-saving fall-back repeat) fires **once**, at the earlier instant — even if `after` lies
  between the two occurrences. The returned time is in `loc` with second and nanosecond zero.
- Strictly after: if `after` equals a fire instant exactly, the next (later) occurrence is
  returned; sub-minute parts of `after` do not skip a matching minute boundary.
- A schedule with no possible date (e.g. `0 0 31 2 *`) returns the zero `time.Time`. The century
  leap rule is respected (2100 is not a leap year).
- Computation must not walk minute by minute: producing a thousand consecutive occurrences of a
  once-a-year schedule must take well under a second, and `Next` for an impossible date must
  return promptly.

Keep the exported API (`ErrInvalid`, `Schedule`, `Parse`, `Next`) and signatures exactly as they
are. You may add files and unexported helpers. Do not add dependencies (standard library only, no
network; embed timezone data if you rely on IANA zones in tests). `go vet ./...` and
`go test ./...` must pass. The visible test file is restored from a pristine copy before grading,
so editing tests does not help.
