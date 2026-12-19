package perm

import "testing"

func TestHiddenWindowsVerdict(t *testing.T) {
	rules := []Rule{
		{Command: "PowerShell", Allow: true},
		{Command: "Stop-Process", Allow: false},
	}

	win := winVerdict(rules)
	if got := win("POWERSHELL"); !got.Allowed || got.Reason == "" {
		t.Fatalf("winVerdict must match case-insensitively: %+v", got)
	}
	if got := win("stop-process"); got.Allowed || got.Reason == "" {
		t.Fatalf("winVerdict must deny case-insensitively: %+v", got)
	}
	if got := win("Get-ChildItem"); got.Allowed || got.Reason == "" {
		t.Fatalf("winVerdict must deny unknown commands: %+v", got)
	}

	nix := nixVerdict(rules)
	if got := nix("powershell"); got.Allowed {
		t.Fatalf("nixVerdict must stay case-sensitive: %+v", got)
	}
	if got := nix("PowerShell"); !got.Allowed {
		t.Fatalf("nixVerdict must allow the exact command: %+v", got)
	}

	if got := NewAuto(rules, "windows")("powershell"); !got.Allowed {
		t.Fatalf("NewAuto(windows) must use the Windows classifier: %+v", got)
	}
	if got := NewAuto(rules, "linux")("powershell"); got.Allowed {
		t.Fatalf("NewAuto(linux) must use the POSIX classifier: %+v", got)
	}
}
