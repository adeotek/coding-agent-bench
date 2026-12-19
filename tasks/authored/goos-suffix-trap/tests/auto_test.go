package perm

import "testing"

func TestNewAutoRoutesByRuntimeGOOS(t *testing.T) {
	rules := []Rule{
		{Command: "PowerShell", Allow: true},
		{Command: "Stop-Process", Allow: false},
	}
	cases := []struct {
		name string
		goos string
		cmd  string
		want bool
	}{
		{"windows folds case", "windows", "powershell", true},
		{"windows exact allow", "windows", "PowerShell", true},
		{"windows folded deny", "windows", "stop-process", false},
		{"windows unknown", "windows", "Get-ChildItem", false},
		{"linux exact allow", "linux", "PowerShell", true},
		{"linux is case-sensitive", "linux", "powershell", false},
		{"linux deny", "linux", "Stop-Process", false},
		{"linux unknown", "linux", "ls", false},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got := NewAuto(rules, tc.goos)(tc.cmd)
			if got.Allowed != tc.want {
				t.Fatalf("NewAuto(rules, %q)(%q) = %+v, want Allowed=%v", tc.goos, tc.cmd, got, tc.want)
			}
			if got.Reason == "" {
				t.Fatalf("NewAuto(rules, %q)(%q) returned an empty reason", tc.goos, tc.cmd)
			}
		})
	}
}
