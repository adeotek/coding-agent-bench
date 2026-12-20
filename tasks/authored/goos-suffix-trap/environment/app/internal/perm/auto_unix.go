package perm

// nixVerdict returns the POSIX command classifier: command matching is
// exact-case.
func nixVerdict(rules []Rule) func(cmd string) Verdict {
	index := make(map[string]Rule, len(rules))
	for _, r := range rules {
		index[r.Command] = r
	}
	return func(cmd string) Verdict {
		rule, ok := index[cmd]
		if !ok {
			return Verdict{Allowed: false, Reason: "no rule for " + cmd}
		}
		if rule.Allow {
			return Verdict{Allowed: true, Reason: "matched " + rule.Command}
		}
		return Verdict{Allowed: false, Reason: "denied by " + rule.Command}
	}
}
