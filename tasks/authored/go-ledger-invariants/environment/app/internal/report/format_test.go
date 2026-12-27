package report_test

import (
	"strings"
	"testing"
	"time"

	"example.test/ledger/internal/ledger"
	"example.test/ledger/internal/report"
)

func TestFormatStatementRows(t *testing.T) {
	lines := []ledger.StatementLine{
		{
			Date:   time.Date(2026, 2, 1, 0, 0, 0, 0, time.UTC),
			TxnID:  "T-1",
			Seq:    1,
			Desc:   "opening",
			Amount: 1000,
			Running: 1000,
		},
	}
	out := report.FormatStatement(lines)
	rows := strings.Split(strings.TrimSpace(out), "\n")
	if len(rows) != 2 {
		t.Fatalf("rows = %d, want 2: %q", len(rows), out)
	}
	if rows[0] != report.Header {
		t.Fatalf("header = %q, want %q", rows[0], report.Header)
	}
	if !strings.Contains(rows[1], "2026-02-01,T-1,1,opening") {
		t.Fatalf("row = %q, want the date/txn/seq/desc columns", rows[1])
	}
}
