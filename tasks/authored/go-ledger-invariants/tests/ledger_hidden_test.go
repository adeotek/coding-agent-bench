package ledger_test

import (
	"errors"
	"fmt"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"example.test/ledger/internal/ledger"
	"example.test/ledger/internal/money"
)

func hiddenDay(y int, m time.Month, d int) time.Time {
	return time.Date(y, m, d, 0, 0, 0, 0, time.UTC)
}

func hiddenOpenAB(t *testing.T) *ledger.Ledger {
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
	l := hiddenOpenAB(t)
	d1 := hiddenDay(2026, 2, 1)
	if err := l.OpenAccount("A", "Duplicate"); !errors.Is(err, ledger.ErrDuplicateAccount) {
		t.Fatalf("duplicate OpenAccount = %v, want ErrDuplicateAccount", err)
	}
	if err := l.OpenAccount("  ", "Blank"); !errors.Is(err, ledger.ErrInvalid) {
		t.Fatalf("blank OpenAccount = %v, want ErrInvalid", err)
	}
	if err := l.Post(ledger.Transaction{ID: "U-1", Date: d1, Ref: "r-u",
		Postings: []ledger.Posting{{Account: "A", Amount: 100}, {Account: "B", Amount: -99}}}); !errors.Is(err, ledger.ErrUnbalanced) {
		t.Fatalf("unbalanced Post = %v, want ErrUnbalanced", err)
	}
	// The rejected attempt recorded neither its ref nor a sequence number.
	if err := l.Post(ledger.Transaction{ID: "T-1", Date: d1, Ref: "r-u", Desc: "base",
		Postings: []ledger.Posting{{Account: "A", Amount: 500}, {Account: "B", Amount: -500}}}); err != nil {
		t.Fatalf("valid Post reusing the rejected attempt's ref: %v", err)
	}
	if err := l.Post(ledger.Transaction{ID: "U-2", Date: d1,
		Postings: []ledger.Posting{{Account: "A", Amount: 100}, {Account: "Z", Amount: -100}}}); !errors.Is(err, ledger.ErrUnknownAccount) {
		t.Fatalf("unknown-account Post = %v, want ErrUnknownAccount", err)
	}
	if err := l.Post(ledger.Transaction{ID: "U-3", Date: d1,
		Postings: []ledger.Posting{{Account: "A", Amount: 0}}}); !errors.Is(err, ledger.ErrInvalid) {
		t.Fatalf("one-posting Post = %v, want ErrInvalid", err)
	}
	if err := l.Post(ledger.Transaction{ID: "", Date: d1,
		Postings: []ledger.Posting{{Account: "A", Amount: 0}, {Account: "B", Amount: 0}}}); !errors.Is(err, ledger.ErrInvalid) {
		t.Fatalf("blank-id Post = %v, want ErrInvalid", err)
	}
	if err := l.Post(ledger.Transaction{ID: "U-4", Date: d1, Ref: "r-u",
		Postings: []ledger.Posting{{Account: "A", Amount: 900}, {Account: "B", Amount: -900}}}); !errors.Is(err, ledger.ErrDuplicateRef) {
		t.Fatalf("duplicate-ref Post = %v, want ErrDuplicateRef", err)
	}
	if bal, err := l.Balance("A"); err != nil || bal != 500 {
		t.Fatalf("Balance(A) after rejected posts = %d, %v; want 500", bal, err)
	}
	for i, id := range []string{"N-1", "N-2"} {
		if err := l.Post(ledger.Transaction{ID: id, Date: d1, Desc: "no ref",
			Postings: []ledger.Posting{{Account: "A", Amount: 0}, {Account: "B", Amount: 0}}}); err != nil {
			t.Fatalf("empty-ref Post %d: %v", i, err)
		}
	}
	lines, err := l.Statement("A", hiddenDay(2026, 2, 1), hiddenDay(2026, 2, 2))
	if err != nil {
		t.Fatalf("Statement: %v", err)
	}
	if len(lines) != 3 || lines[0].Seq != 1 || lines[1].Seq != 2 || lines[2].Seq != 3 {
		t.Fatalf("Statement seqs = %+v, want exactly seq 1, 2, 3 (rejections must not consume sequences)", lines)
	}
}

func TestHiddenStatementOrderBoundaryAndOpening(t *testing.T) {
	l := hiddenOpenAB(t)
	post := func(tx ledger.Transaction) {
		t.Helper()
		if err := l.Post(tx); err != nil {
			t.Fatalf("Post(%s): %v", tx.ID, err)
		}
	}
	d1 := hiddenDay(2026, 2, 1)
	d2 := hiddenDay(2026, 2, 3)
	d3 := hiddenDay(2026, 2, 5)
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

func TestHiddenSameTransactionDoublePostingOrder(t *testing.T) {
	l := hiddenOpenAB(t)
	d2 := hiddenDay(2026, 2, 3)
	post := func(tx ledger.Transaction) {
		t.Helper()
		if err := l.Post(tx); err != nil {
			t.Fatalf("Post(%s): %v", tx.ID, err)
		}
	}
	post(ledger.Transaction{ID: "T-1", Date: d2, Desc: "first",
		Postings: []ledger.Posting{{Account: "A", Amount: 700}, {Account: "B", Amount: -700}}})
	post(ledger.Transaction{ID: "T-2", Date: d2, Desc: "multi",
		Postings: []ledger.Posting{
			{Account: "A", Amount: 100}, {Account: "A", Amount: -40}, {Account: "B", Amount: -60}}})
	post(ledger.Transaction{ID: "T-0", Date: d2, Desc: "last",
		Postings: []ledger.Posting{{Account: "A", Amount: 5}, {Account: "B", Amount: -5}}})

	lines, err := l.Statement("A", hiddenDay(2026, 2, 1), hiddenDay(2026, 2, 4))
	if err != nil {
		t.Fatalf("Statement: %v", err)
	}
	want := []struct {
		txn string
		seq int
		amt money.Cents
		run money.Cents
	}{
		{"T-1", 1, 700, 700},
		{"T-2", 2, 100, 800},
		{"T-2", 2, -40, 760},
		{"T-0", 3, 5, 765},
	}
	if len(lines) != len(want) {
		t.Fatalf("lines = %d, want %d: %+v", len(lines), len(want), lines)
	}
	for i, w := range want {
		ln := lines[i]
		if ln.TxnID != w.txn || ln.Seq != w.seq || ln.Amount != w.amt || ln.Running != w.run {
			t.Fatalf("line %d = {txn:%s seq:%d amt:%d run:%d}, want {txn:%s seq:%d amt:%d run:%d}",
				i, ln.TxnID, ln.Seq, ln.Amount, ln.Running, w.txn, w.seq, w.amt, w.run)
		}
	}
}

func TestHiddenConcurrentUseIsRaceFree(t *testing.T) {
	l := ledger.New()
	accounts := []ledger.AccountID{"A", "B", "C", "D"}
	for _, a := range accounts {
		if err := l.OpenAccount(a, string(a)); err != nil {
			t.Fatalf("OpenAccount(%s): %v", a, err)
		}
	}
	var linesByAccount [4]int64
	var accepted int64
	const workers = 8
	const per = 100
	start := make(chan struct{})
	var wg sync.WaitGroup
	for g := 0; g < workers; g++ {
		wg.Add(1)
		go func(g int) {
			defer wg.Done()
			<-start
			fi := g % 4
			ti := (g + 1) % 4
			for i := 0; i < per; i++ {
				tx := ledger.Transaction{
					ID:   fmt.Sprintf("T-%d-%d", g, i),
					Date: time.Date(2026, 2, 1+(i%27), 0, 0, 0, 0, time.UTC),
					Desc: "c",
					Postings: []ledger.Posting{
						{Account: accounts[fi], Amount: 10},
						{Account: accounts[ti], Amount: -10},
					},
				}
				if err := l.Post(tx); err != nil {
					t.Errorf("Post: %v", err)
					return
				}
				atomic.AddInt64(&accepted, 1)
				atomic.AddInt64(&linesByAccount[fi], 1)
				atomic.AddInt64(&linesByAccount[ti], 1)
				if _, err := l.Balance(accounts[fi]); err != nil {
					t.Errorf("Balance: %v", err)
					return
				}
				if _, err := l.Statement(accounts[ti], hiddenDay(2026, 2, 1), hiddenDay(2026, 3, 1)); err != nil {
					t.Errorf("Statement: %v", err)
					return
				}
				if i%10 == 0 {
					_ = l.Accounts()
					_ = l.Transactions()
				}
				if i%20 == 0 {
					bad := ledger.Transaction{
						ID:   fmt.Sprintf("D-%d-%d", g, i),
						Date: tx.Date,
						Ref:  fmt.Sprintf("r-%d-%d", g, i),
						Postings: []ledger.Posting{
							{Account: accounts[fi], Amount: 99999},
							{Account: accounts[ti], Amount: -99999},
						},
					}
					if err := l.Post(bad); err != nil {
						t.Errorf("first Post with a fresh ref: %v", err)
						return
					}
					atomic.AddInt64(&accepted, 1)
					atomic.AddInt64(&linesByAccount[fi], 1)
					atomic.AddInt64(&linesByAccount[ti], 1)
					if err := l.Post(bad); !errors.Is(err, ledger.ErrDuplicateRef) {
						t.Errorf("duplicate-ref Post = %v, want ErrDuplicateRef", err)
						return
					}
				}
			}
		}(g)
	}
	close(start)
	wg.Wait()

	var total money.Cents
	for _, a := range accounts {
		b, err := l.Balance(a)
		if err != nil {
			t.Fatalf("Balance(%s): %v", a, err)
		}
		total += b
	}
	if total != 0 {
		t.Fatalf("sum of all balances = %d, want 0 (double entry)", total)
	}
	from := hiddenDay(2000, 1, 1)
	to := hiddenDay(2100, 1, 1)
	for i, a := range accounts {
		lines, err := l.Statement(a, from, to)
		if err != nil {
			t.Fatalf("Statement(%s): %v", a, err)
		}
		if want := atomic.LoadInt64(&linesByAccount[i]); int64(len(lines)) != want {
			t.Fatalf("Statement(%s) lines = %d, want %d", a, len(lines), want)
		}
		var sum money.Cents
		for j := range lines {
			if j > 0 {
				prev, cur := lines[j-1], lines[j]
				if cur.Date.Before(prev.Date) {
					t.Fatalf("Statement(%s) date order broken at line %d", a, j)
				}
				if cur.Date.Equal(prev.Date) && cur.Seq < prev.Seq {
					t.Fatalf("Statement(%s) seq order broken within %v at line %d", a, prev.Date, j)
				}
			}
			sum += lines[j].Amount
			if lines[j].Running != sum {
				t.Fatalf("Statement(%s) running = %d at line %d, want %d", a, lines[j].Running, j, sum)
			}
		}
		if bal, _ := l.Balance(a); sum != bal {
			t.Fatalf("Statement(%s) total %d != Balance %d", a, sum, bal)
		}
	}

	before := atomic.LoadInt64(&accepted)
	final := ledger.Transaction{ID: "FINAL", Date: hiddenDay(2026, 2, 28), Desc: "final",
		Postings: []ledger.Posting{{Account: "A", Amount: 1}, {Account: "B", Amount: -1}}}
	if err := l.Post(final); err != nil {
		t.Fatalf("final Post: %v", err)
	}
	lines, err := l.Statement("A", from, to)
	if err != nil {
		t.Fatalf("Statement(final): %v", err)
	}
	last := lines[len(lines)-1]
	if last.TxnID != "FINAL" || last.Seq != int(before)+1 {
		t.Fatalf("FINAL line = {txn:%s seq:%d}, want seq %d (rejected posts must not consume sequences)",
			last.TxnID, last.Seq, before+1)
	}
}

func TestHiddenBalanceIsConstantTime(t *testing.T) {
	l := hiddenOpenAB(t)
	const n = 15000
	date := hiddenDay(2026, 1, 1)
	for i := 0; i < n; i++ {
		if err := l.Post(ledger.Transaction{
			ID: fmt.Sprintf("T-%d", i), Date: date, Desc: "x",
			Postings: []ledger.Posting{{Account: "A", Amount: 1}, {Account: "B", Amount: -1}},
		}); err != nil {
			t.Fatalf("Post %d: %v", i, err)
		}
	}
	const calls = 60000
	start := time.Now()
	var last money.Cents
	for i := 0; i < calls; i++ {
		b, err := l.Balance("A")
		if err != nil {
			t.Fatalf("Balance: %v", err)
		}
		last = b
	}
	if d := time.Since(start); d > time.Second {
		t.Fatalf("%d Balance calls over %d transactions took %v (> 1s): Balance must be O(1)", calls, n, d)
	}
	if last != money.Cents(n) {
		t.Fatalf("Balance(A) = %d, want %d", last, n)
	}
}
