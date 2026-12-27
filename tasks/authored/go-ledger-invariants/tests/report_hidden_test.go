package report_test

import (
	"testing"
	"time"

	"example.test/ledger/internal/ledger"
	"example.test/ledger/internal/report"
)

func TestHiddenCSVMoneyAndEscaping(t *testing.T) {
	lines := []ledger.StatementLine{
		{
			Date:    time.Date(2026, 2, 1, 0, 0, 0, 0, time.UTC),
			TxnID:   "T-1",
			Seq:     1,
			Desc:    "rent, february",
			Amount:  1234,
			Running: 1234,
		},
		{
			Date:    time.Date(2026, 2, 2, 0, 0, 0, 0, time.UTC),
			TxnID:   "T-2",
			Seq:     2,
			Desc:    `say "hi"`,
			Amount:  -5,
			Running: 1229,
		},
		{
			Date:    time.Date(2026, 2, 3, 0, 0, 0, 0, time.UTC),
			TxnID:   "T-3",
			Seq:     3,
			Desc:    "line1\nline2",
			Amount:  0,
			Running: 1229,
		},
	}
	out := report.FormatStatement(lines)
	want := "date,txn,seq,desc,amount,running\n" +
		"2026-02-01,T-1,1,\"rent, february\",12.34,12.34\n" +
		"2026-02-02,T-2,2,\"say \"\"hi\"\"\",-0.05,12.29\n" +
		"2026-02-03,T-3,3,\"line1\nline2\",0.00,12.29\n"
	if out != want {
		t.Fatalf("FormatStatement = %q\nwant                   %q", out, want)
	}
	if got := report.FormatStatement(nil); got != report.Header+"\n" {
		t.Fatalf("FormatStatement(nil) = %q, want the header only", got)
	}
}
