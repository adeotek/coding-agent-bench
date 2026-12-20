package perm

// Rule describes one command in a permission table.
type Rule struct {
	Command string
	Allow   bool
}

// Verdict is the result of classifying one command.
type Verdict struct {
	Allowed bool
	Reason  string
}

// NewAuto builds the classifier for a runtime goos value: the Windows
// classifier for "windows", the POSIX classifier for everything else.
func NewAuto(rules []Rule, goos string) func(cmd string) Verdict {
	if goos == "windows" {
		return winVerdict(rules)
	}
	return nixVerdict(rules)
}
