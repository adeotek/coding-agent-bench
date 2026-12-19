package perm

// winVerdict returns the Windows command classifier: command matching is
// case-insensitive, as on a Windows shell.
func winVerdict(rules []Rule) func(cmd string) Verdict {
	index := make(map[string]Rule, len(rules))
	for _, r := range rules {
		index[foldWindows(r.Command)] = r
	}
	return func(cmd string) Verdict {
		rule, ok := index[foldWindows(cmd)]
		if !ok {
			return Verdict{Allowed: false, Reason: "no rule for " + cmd}
		}
		if rule.Allow {
			return Verdict{Allowed: true, Reason: "matched " + rule.Command}
		}
		return Verdict{Allowed: false, Reason: "denied by " + rule.Command}
	}
}

// foldWindows lowercases ASCII letters for case-insensitive matching.
func foldWindows(s string) string {
	b := []byte(s)
	for i := 0; i < len(b); i++ {
		if b[i] >= 'A' && b[i] <= 'Z' {
			b[i] += 'a' - 'A'
		}
	}
	return string(b)
}
