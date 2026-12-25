package audit_test

import (
	"strings"
	"testing"
	"time"

	"example.test/ledger/internal/audit"
	"example.test/ledger/internal/ledger"
)

func TestJournalRendersAcceptedTransactions(t *testing.T) {
	l := ledger.New()
	if err := l.OpenAccount("A", "Cash"); err != nil {
		t.Fatalf("OpenAccount A: %v", err)
	}
	if err := l.OpenAccount("B", "Revenue"); err != nil {
		t.Fatalf("OpenAccount B: %v", err)
	}
	if err := l.Post(ledger.Transaction{
		ID: "T-1", Date: time.Date(2026, 2, 1, 0, 0, 0, 0, time.UTC), Desc: "opening",
		Postings: []ledger.Posting{{Account: "A", Amount: 100}, {Account: "B", Amount: -100}},
	}); err != nil {
		t.Fatalf("Post: %v", err)
	}
	out := audit.Journal(l)
	if !strings.Contains(out, "2026-02-01 T-1 opening (2)") {
		t.Fatalf("Journal = %q, want a line for T-1", out)
	}
}
