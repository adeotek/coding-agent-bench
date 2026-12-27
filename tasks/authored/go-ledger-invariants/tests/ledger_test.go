package ledger_test

import (
	"testing"
	"time"

	"example.test/ledger/internal/ledger"
)

func day(y int, m time.Month, d int) time.Time {
	return time.Date(y, m, d, 0, 0, 0, 0, time.UTC)
}

func TestOpenPostBalanceStatement(t *testing.T) {
	l := ledger.New()
	if err := l.OpenAccount("A", "Cash"); err != nil {
		t.Fatalf("OpenAccount A: %v", err)
	}
	if err := l.OpenAccount("B", "Revenue"); err != nil {
		t.Fatalf("OpenAccount B: %v", err)
	}
	tx1 := ledger.Transaction{
		ID: "T-1", Date: day(2026, 1, 10), Ref: "r1", Desc: "sale",
		Postings: []ledger.Posting{{Account: "A", Amount: 1000}, {Account: "B", Amount: -1000}},
	}
	if err := l.Post(tx1); err != nil {
		t.Fatalf("Post T-1: %v", err)
	}
	tx2 := ledger.Transaction{
		ID: "T-2", Date: day(2026, 1, 12), Ref: "r2", Desc: "refund",
		Postings: []ledger.Posting{{Account: "A", Amount: -200}, {Account: "B", Amount: 200}},
	}
	if err := l.Post(tx2); err != nil {
		t.Fatalf("Post T-2: %v", err)
	}

	balA, err := l.Balance("A")
	if err != nil || balA != 800 {
		t.Fatalf("Balance(A) = %d, %v; want 800", balA, err)
	}
	balB, err := l.Balance("B")
	if err != nil || balB != -800 {
		t.Fatalf("Balance(B) = %d, %v; want -800", balB, err)
	}

	lines, err := l.Statement("A", day(2026, 1, 1), day(2026, 1, 13))
	if err != nil {
		t.Fatalf("Statement: %v", err)
	}
	if len(lines) != 2 {
		t.Fatalf("statement lines = %d, want 2", len(lines))
	}
	if lines[0].Amount != 1000 || lines[0].Running != 1000 {
		t.Fatalf("line 0 = {amount:%d running:%d}, want {1000 1000}", lines[0].Amount, lines[0].Running)
	}
	if lines[1].Amount != -200 || lines[1].Running != 800 {
		t.Fatalf("line 1 = {amount:%d running:%d}, want {-200 800}", lines[1].Amount, lines[1].Running)
	}
}
