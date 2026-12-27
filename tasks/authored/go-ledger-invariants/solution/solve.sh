#!/bin/bash
set -euo pipefail

# Fix SPEC.md across the packages: strict Parse bounds, exact largest-remainder
# Split, mutex-protected Ledger with an O(1) balance index, atomic post
# validation (ref + sequence), half-open ordered statements with opening balance
# and posting-order tie breaks, and RFC 4180 CSV quoting.

cat > /app/ledger/internal/money/money.go <<'EOF'
// Package money holds signed integer-cent amounts and split allocation.
package money

import (
	"errors"
	"fmt"
	"math"
	"strconv"
	"strings"
)

// Cents is an amount in minor units.
type Cents int64

// ErrInvalid marks an unparseable amount.
var ErrInvalid = errors.New("money: invalid amount")

// String renders the amount with two decimals ("12.34", "-0.05").
func (c Cents) String() string {
	sign := ""
	v := int64(c)
	if v < 0 {
		sign = "-"
		v = -v
	}
	return fmt.Sprintf("%s%d.%02d", sign, v/100, v%100)
}

// Parse reads a two-decimal amount ("12.34", "-0.05", "7.00").
func Parse(s string) (Cents, error) {
	t := strings.TrimSpace(s)
	if t == "" {
		return 0, fmt.Errorf("parse %q: %w", s, ErrInvalid)
	}
	neg := false
	if strings.HasPrefix(t, "-") {
		neg = true
		t = t[1:]
	}
	parts := strings.Split(t, ".")
	if len(parts) > 2 || parts[0] == "" || (len(parts) == 2 && len(parts[1]) != 2) {
		return 0, fmt.Errorf("parse %q: %w", s, ErrInvalid)
	}
	if !allDigits(parts[0]) || (len(parts) == 2 && !allDigits(parts[1])) {
		return 0, fmt.Errorf("parse %q: %w", s, ErrInvalid)
	}
	whole, err := strconv.ParseInt(parts[0], 10, 64)
	if err != nil || whole < 0 {
		return 0, fmt.Errorf("parse %q: %w", s, ErrInvalid)
	}
	var frac int64
	if len(parts) == 2 {
		frac, err = strconv.ParseInt(parts[1], 10, 64)
		if err != nil || frac < 0 || frac > 99 {
			return 0, fmt.Errorf("parse %q: %w", s, ErrInvalid)
		}
	}
	if whole > (math.MaxInt64-frac)/100 {
		return 0, fmt.Errorf("parse %q: %w", s, ErrInvalid)
	}
	cents := whole*100 + frac
	if neg {
		cents = -cents
	}
	return Cents(cents), nil
}

func allDigits(s string) bool {
	if s == "" {
		return false
	}
	for i := 0; i < len(s); i++ {
		if s[i] < '0' || s[i] > '9' {
			return false
		}
	}
	return true
}
EOF

cat > /app/ledger/internal/money/split.go <<'EOF'
package money

import (
	"errors"
	"sort"
)

// ErrInvalidWeights marks a weights slice that cannot be split across.
var ErrInvalidWeights = errors.New("money: invalid weights")

// Split divides amount across weights with the largest-remainder method so the
// parts sum exactly to amount; leftover cents go to the largest fractional
// remainders (ties to the earlier index). Negative amounts carry the sign.
func Split(amount Cents, weights []int) ([]Cents, error) {
	if len(weights) == 0 {
		return nil, ErrInvalidWeights
	}
	total := 0
	for _, w := range weights {
		if w < 0 {
			return nil, ErrInvalidWeights
		}
		total += w
	}
	if total == 0 {
		return nil, ErrInvalidWeights
	}
	neg := amount < 0
	mag := int64(amount)
	if neg {
		mag = -mag
	}
	parts := make([]int64, len(weights))
	rems := make([]int64, len(weights))
	var assigned int64
	for i, w := range weights {
		num := mag * int64(w)
		parts[i] = num / int64(total)
		rems[i] = num % int64(total)
		assigned += parts[i]
	}
	left := mag - assigned
	order := make([]int, len(weights))
	for i := range order {
		order[i] = i
	}
	sort.SliceStable(order, func(a, b int) bool {
		ia, ib := order[a], order[b]
		if rems[ia] != rems[ib] {
			return rems[ia] > rems[ib]
		}
		return ia < ib
	})
	for k := 0; k < int(left); k++ {
		parts[order[k]]++
	}
	out := make([]Cents, len(weights))
	for i, p := range parts {
		if neg {
			p = -p
		}
		out[i] = Cents(p)
	}
	return out, nil
}
EOF

cat > /app/ledger/internal/ledger/ledger.go <<'EOF'
package ledger

import (
	"fmt"
	"sort"
	"strings"
	"sync"

	"example.test/ledger/internal/money"
)

// Ledger is an in-memory double-entry ledger, safe for concurrent use.
type Ledger struct {
	mu       sync.Mutex
	accounts map[AccountID]Account
	txns     []Transaction
	seqs     []int
	refs     map[string]bool
	balances map[AccountID]money.Cents
	nextSeq  int
}

// New returns an empty ledger.
func New() *Ledger {
	return &Ledger{
		accounts: map[AccountID]Account{},
		refs:     map[string]bool{},
		balances: map[AccountID]money.Cents{},
		nextSeq:  1,
	}
}

// OpenAccount registers an account under id.
func (l *Ledger) OpenAccount(id AccountID, name string) error {
	if strings.TrimSpace(string(id)) == "" {
		return fmt.Errorf("account id: %w", ErrInvalid)
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	if _, exists := l.accounts[id]; exists {
		return fmt.Errorf("account %s: %w", id, ErrDuplicateAccount)
	}
	l.accounts[id] = Account{ID: id, Name: name}
	l.balances[id] = 0
	return nil
}

// HasAccount reports whether id is open.
func (l *Ledger) HasAccount(id AccountID) bool {
	l.mu.Lock()
	defer l.mu.Unlock()
	_, ok := l.accounts[id]
	return ok
}

// Post records a transaction.
func (l *Ledger) Post(tx Transaction) error {
	if strings.TrimSpace(tx.ID) == "" || len(tx.Postings) < 2 {
		return fmt.Errorf("transaction %q: %w", tx.ID, ErrInvalid)
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	var net money.Cents
	for _, p := range tx.Postings {
		if _, ok := l.accounts[p.Account]; !ok {
			return fmt.Errorf("transaction %s: %w", tx.ID, ErrUnknownAccount)
		}
		net += p.Amount
	}
	if net != 0 {
		return fmt.Errorf("transaction %s: postings sum to %s: %w", tx.ID, net.String(), ErrUnbalanced)
	}
	if tx.Ref != "" && l.refs[tx.Ref] {
		return fmt.Errorf("transaction %s: ref %q: %w", tx.ID, tx.Ref, ErrDuplicateRef)
	}
	postings := make([]Posting, len(tx.Postings))
	copy(postings, tx.Postings)
	stored := tx
	stored.Postings = postings

	seq := l.nextSeq
	l.nextSeq++
	l.txns = append(l.txns, stored)
	l.seqs = append(l.seqs, seq)
	if tx.Ref != "" {
		l.refs[tx.Ref] = true
	}
	for _, p := range stored.Postings {
		l.balances[p.Account] += p.Amount
	}
	return nil
}

// Balance returns the sum of all postings on id.
func (l *Ledger) Balance(id AccountID) (money.Cents, error) {
	l.mu.Lock()
	defer l.mu.Unlock()
	bal, ok := l.balances[id]
	if !ok {
		return 0, fmt.Errorf("account %s: %w", id, ErrUnknownAccount)
	}
	return bal, nil
}

// Accounts returns the opened accounts ordered by id.
func (l *Ledger) Accounts() []Account {
	l.mu.Lock()
	defer l.mu.Unlock()
	out := make([]Account, 0, len(l.accounts))
	for _, a := range l.accounts {
		out = append(out, a)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ID < out[j].ID })
	return out
}

// Transactions returns the accepted transactions in acceptance order.
func (l *Ledger) Transactions() []Transaction {
	l.mu.Lock()
	defer l.mu.Unlock()
	out := make([]Transaction, len(l.txns))
	for i, tx := range l.txns {
		cp := tx
		cp.Postings = append([]Posting(nil), tx.Postings...)
		out[i] = cp
	}
	return out
}
EOF

cat > /app/ledger/internal/ledger/statement.go <<'EOF'
package ledger

import (
	"fmt"
	"sort"
	"time"

	"example.test/ledger/internal/money"
)

// Statement returns the postings of id inside [from, to). See SPEC.md section 3.
func (l *Ledger) Statement(id AccountID, from, to time.Time) ([]StatementLine, error) {
	l.mu.Lock()
	defer l.mu.Unlock()
	if _, ok := l.accounts[id]; !ok {
		return nil, fmt.Errorf("account %s: %w", id, ErrUnknownAccount)
	}
	var opening money.Cents
	var lines []StatementLine
	for i, tx := range l.txns {
		for _, p := range tx.Postings {
			if p.Account != id {
				continue
			}
			if tx.Date.Before(from) {
				opening += p.Amount
				continue
			}
			if !tx.Date.Before(to) {
				continue
			}
			lines = append(lines, StatementLine{
				Date:   tx.Date,
				TxnID:  tx.ID,
				Seq:    l.seqs[i],
				Desc:   tx.Desc,
				Amount: p.Amount,
			})
		}
	}
	sort.SliceStable(lines, func(i, j int) bool {
		if !lines[i].Date.Equal(lines[j].Date) {
			return lines[i].Date.Before(lines[j].Date)
		}
		return lines[i].Seq < lines[j].Seq
	})
	running := opening
	for i := range lines {
		running += lines[i].Amount
		lines[i].Running = running
	}
	return lines, nil
}
EOF

cat > /app/ledger/internal/report/format.go <<'EOF'
// Package report renders statement lines.
package report

import (
	"encoding/csv"
	"strconv"
	"strings"

	"example.test/ledger/internal/ledger"
)

// Header is the CSV header of a formatted statement.
const Header = "date,txn,seq,desc,amount,running"

// FormatStatement renders statement lines as RFC 4180 CSV. See SPEC.md section 4.
func FormatStatement(lines []ledger.StatementLine) string {
	var b strings.Builder
	w := csv.NewWriter(&b)
	_ = w.Write([]string{"date", "txn", "seq", "desc", "amount", "running"})
	for _, ln := range lines {
		_ = w.Write([]string{
			ln.Date.Format("2006-01-02"),
			ln.TxnID,
			strconv.Itoa(ln.Seq),
			ln.Desc,
			ln.Amount.String(),
			ln.Running.String(),
		})
	}
	w.Flush()
	return b.String()
}
EOF

cd /app/ledger
go test ./...
