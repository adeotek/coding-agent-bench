package ledger_test

import (
	"errors"
	"testing"
	"time"

	"example.test/ledger/internal/ledger"
	"example.test/ledger/internal/money"
)

func dayH(y int, m time.Month, d int) time.Time {
	return time.Date(y, m, d, 0, 0, 0, 0, time.UTC)
}

func openAB(t *testing.T) *ledger.Ledger {
	t.Helper()
	l := ledger.New()
	if err := l.OpenAccount("A", "Cash"); err != nil {
		t.Fatalf("open A: %v", err)
	}
	if err := l.OpenAccount("B", "Revenue"); err != nil {
		t.Fatalf("open B: %v", err)
	}
	return l
}

func TestHiddenPostRejections(t *testing.T) {
	l := openAB(t)
	if err := l.OpenAccount("A", "Duplicate"); !errors.Is(err, ledger.ErrDuplicateAccount) {
		t.Fatalf("duplicate OpenAccount = %v, want ErrDuplicateAccount", err)
	}
	if err := l.OpenAccount("  ", "Blank"); !errors.Is(err, ledger.ErrInvalid) {
		t.Fatalf("blank OpenAccount = %v, want ErrInvalid", err)
	}
	if err := l.Post(ledger.Transaction{ID: "U-1", Date: dayH(2026, 2, 1),
		Postings: []ledger.Posting{{Account: "A", Amount: 100}, {Account: "B", Amount: -99}}}); !errors.Is(err, ledger.ErrUnbalanced) {
		t.Fatalf("unbalanced Post = %v, want ErrUnbalanced", err)
	}
	if err := l.Post(ledger.Transaction{ID: "U-2", Date: dayH(2026, 2, 1),
		Postings: []ledger.Posting{{Account: "A", Amount: 100}, {Account: "Z", Amount: -100}}}); !errors.Is(err, ledger.ErrUnknownAccount) {
		t.Fatalf("unknown-account Post = %v, want ErrUnknownAccount", err)
	}
	if err := l.Post(ledger.Transaction{ID: "U-3", Date: dayH(2026, 2, 1),
		Postings: []ledger.Posting{{Account: "A", Amount: 0}}}); !errors.Is(err, ledger.ErrInvalid) {
		t.Fatalf("one-posting Post = %v, want ErrInvalid", err)
	}
	if err := l.Post(ledger.Transaction{ID: "", Date: dayH(2026, 2, 1),
		Postings: []ledger.Posting{{Account: "A", Amount: 0}, {Account: "B", Amount: 0}}}); !errors.Is(err, ledger.ErrInvalid) {
		t.Fatalf("blank-id Post = %v, want ErrInvalid", err)
	}
	for _, id := range []ledger.AccountID{"A", "B"} {
		bal, err := l.Balance(id)
		if err != nil || bal != 0 {
			t.Fatalf("Balance(%s) after rejected posts = %d, %v; want 0", id, bal, err)
		}
	}
	ok := ledger.Transaction{ID: "T-1", Date: dayH(2026, 2, 2), Ref: "r1", Desc: "base",
		Postings: []ledger.Posting{{Account: "A", Amount: 500}, {Account: "B", Amount: -500}}}
	if err := l.Post(ok); err != nil {
		t.Fatalf("valid Post: %v", err)
	}
	lines, err := l.Statement("A", dayH(2026, 2, 1), dayH(2026, 3, 1))
	if err != nil || len(lines) != 1 || lines[0].Seq != 1 {
		t.Fatalf("Statement after rejected posts = %+v, %v; want one line with Seq 1", lines, err)
	}
	dup := ledger.Transaction{ID: "T-2", Date: dayH(2026, 2, 3), Ref: "r1", Desc: "retry",
		Postings: []ledger.Posting{{Account: "A", Amount: 900}, {Account: "B", Amount: -900}}}
	if err := l.Post(dup); !errors.Is(err, ledger.ErrDuplicateRef) {
		t.Fatalf("duplicate-ref Post = %v, want ErrDuplicateRef", err)
	}
	if bal, _ := l.Balance("A"); bal != 500 {
		t.Fatalf("Balance(A) after duplicate ref = %d, want 500", bal)
	}
	for _, id := range []string{"N-1", "N-2"} {
		if err := l.Post(ledger.Transaction{ID: id, Date: dayH(2026, 2, 4), Desc: "no ref",
			Postings: []ledger.Posting{{Account: "A", Amount: 0}, {Account: "B", Amount: 0}}}); err != nil {
			t.Fatalf("empty-ref Post %s: %v", id, err)
		}
	}
}

func TestHiddenStatementOrderBoundaryAndOpening(t *testing.T) {
	l := openAB(t)
	post := func(tx ledger.Transaction) {
		t.Helper()
		if err := l.Post(tx); err != nil {
			t.Fatalf("Post(%s): %v", tx.ID, err)
		}
	}
	d1 := dayH(2026, 2, 1)
	d2 := dayH(2026, 2, 3)
	d3 := dayH(2026, 2, 5)
	post(ledger.Transaction{ID: "T-1", Date: d1, Desc: "open",
		Postings: []ledger.Posting{{Account: "A", Amount: 10000}, {Account: "B", Amount: -10000}}})
	post(ledger.Transaction{ID: "Z-9", Date: d2, Desc: "second",
		Postings: []ledger.Posting{{Account: "A", Amount: 2000}, {Account: "B", Amount: -2000}}})
	post(ledger.Transaction{ID: "A-9", Date: d2, Desc: "third",
		Postings: []ledger.Posting{{Account: "A", Amount: -500}, {Account: "B", Amount: 500}}})
	post(ledger.Transaction{ID: "T-4", Date: d3, Desc: "boundary",
		Postings: []ledger.Posting{{Account: "A", Amount: 700}, {Account: "B", Amount: -700}}})

	lines, err := l.Statement("A", d1, d3)
	if err != nil {
		t.Fatalf("Statement: %v", err)
	}
	if len(lines) != 3 {
		t.Fatalf("Statement [d1,d3) len = %d, want 3 (d3 excluded): %+v", len(lines), lines)
	}
	want := []struct {
		txn     string
		seq     int
		amount  money.Cents
		running money.Cents
	}{
		{"T-1", 1, 10000, 10000},
		{"Z-9", 2, 2000, 12000},
		{"A-9", 3, -500, 11500},
	}
	for i, w := range want {
		ln := lines[i]
		if ln.TxnID != w.txn || ln.Seq != w.seq || ln.Amount != w.amount || ln.Running != w.running {
			t.Fatalf("line %d = {txn:%s seq:%d amount:%d running:%d}, want {txn:%s seq:%d amount:%d running:%d}",
				i, ln.TxnID, ln.Seq, ln.Amount, ln.Running, w.txn, w.seq, w.amount, w.running)
		}
	}

	lines2, err := l.Statement("A", d2, d3)
	if err != nil {
		t.Fatalf("Statement [d2,d3): %v", err)
	}
	if len(lines2) != 2 {
		t.Fatalf("Statement [d2,d3) len = %d, want 2: %+v", len(lines2), lines2)
	}
	if lines2[0].TxnID != "Z-9" || lines2[0].Running != 12000 {
		t.Fatalf("first in-period line = {txn:%s running:%d}, want Z-9 / 12000 (opening carried)",
			lines2[0].TxnID, lines2[0].Running)
	}
	if lines2[1].TxnID != "A-9" || lines2[1].Running != 11500 {
		t.Fatalf("second in-period line = {txn:%s running:%d}, want A-9 / 11500",
			lines2[1].TxnID, lines2[1].Running)
	}
	empty, err := l.Statement("A", d2, d2)
	if err != nil || len(empty) != 0 {
		t.Fatalf("Statement [d2,d2) = %+v, %v; want none", empty, err)
	}
}
