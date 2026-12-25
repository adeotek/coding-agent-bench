package report_test

import (
	"strings"
	"testing"
	"time"

	"example.test/ledger/internal/ledger"
	"example.test/ledger/internal/report"
)

func TestHiddenCSVMoneyFormatting(t *testing.T) {
	lines := []ledger.StatementLine{
		{
			Date:    time.Date(2026, 2, 1, 0, 0, 0, 0, time.UTC),
			TxnID:   "T-1",
			Seq:     1,
			Desc:    "opening",
			Amount:  1234,
			Running: 1000,
		},
		{
			Date:    time.Date(2026, 2, 3, 0, 0, 0, 0, time.UTC),
			TxnID:   "A-9",
			Seq:     3,
			Desc:    "fee",
			Amount:  -5,
			Running: 999,
		},
	}
	out := report.FormatStatement(lines)
	rows := strings.Split(strings.TrimSpace(out), "\n")
	if len(rows) != 3 {
		t.Fatalf("rows = %d, want 3: %q", len(rows), out)
	}
	if rows[0] != "date,txn,seq,desc,amount,running" {
		t.Fatalf("header = %q", rows[0])
	}
	if rows[1] != "2026-02-01,T-1,1,opening,12.34,10.00" {
		t.Fatalf("row 1 = %q, want 2026-02-01,T-1,1,opening,12.34,10.00", rows[1])
	}
	if rows[2] != "2026-02-03,A-9,3,fee,-0.05,9.99" {
		t.Fatalf("row 2 = %q, want 2026-02-03,A-9,3,fee,-0.05,9.99", rows[2])
	}
}
