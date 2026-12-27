#!/bin/bash
set -euo pipefail

# Fix the six SPEC.md invariants across the packages: exact largest-remainder
# splits (money), strict post/account validation with duplicate-ref refusing and
# no state change on rejection (ledger), half-open ordered statements with the
# opening balance carried into Running (ledger), and decimal money in the CSV
# (report).

cat > /app/ledger/internal/money/split.go <<'EOF'
package money

import (
	"errors"
	"sort"
)

// ErrInvalidWeights marks a weights slice that cannot be split across.
var ErrInvalidWeights = errors.New("money: invalid weights")

// Split divides amount across weights with the largest-remainder method so the
// parts sum exactly to amount and differ by at most one cent; leftover cents go
// to the largest fractional remainders (ties to the earlier index). Negative
// amounts split symmetrically and carry the sign.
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
	"strings"

	"example.test/ledger/internal/money"
)

// Ledger is an in-memory double-entry ledger.
type Ledger struct {
	accounts map[AccountID]Account
	txns     []Transaction
	seqs     []int
	refs     map[string]bool
	nextSeq  int
}

// New returns an empty ledger.
func New() *Ledger {
	return &Ledger{
		accounts: map[AccountID]Account{},
		refs:     map[string]bool{},
		nextSeq:  1,
	}
}

// OpenAccount registers an account under id.
func (l *Ledger) OpenAccount(id AccountID, name string) error {
	if strings.TrimSpace(string(id)) == "" {
		return fmt.Errorf("account id: %w", ErrInvalid)
	}
	if _, exists := l.accounts[id]; exists {
		return fmt.Errorf("account %s: %w", id, ErrDuplicateAccount)
	}
	l.accounts[id] = Account{ID: id, Name: name}
	return nil
}

// HasAccount reports whether id is open.
func (l *Ledger) HasAccount(id AccountID) bool {
	_, ok := l.accounts[id]
	return ok
}

// Post records a transaction.
func (l *Ledger) Post(tx Transaction) error {
	if strings.TrimSpace(tx.ID) == "" || len(tx.Postings) < 2 {
		return fmt.Errorf("transaction %q: %w", tx.ID, ErrInvalid)
	}
	var net money.Cents
	for _, p := range tx.Postings {
		if !l.HasAccount(p.Account) {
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
	seq := l.nextSeq
	l.nextSeq++
	l.txns = append(l.txns, tx)
	l.seqs = append(l.seqs, seq)
	if tx.Ref != "" {
		l.refs[tx.Ref] = true
	}
	return nil
}

// Balance returns the sum of all postings on id.
func (l *Ledger) Balance(id AccountID) (money.Cents, error) {
	if !l.HasAccount(id) {
		return 0, fmt.Errorf("account %s: %w", id, ErrUnknownAccount)
	}
	var total money.Cents
	for _, tx := range l.txns {
		for _, p := range tx.Postings {
			if p.Account == id {
				total += p.Amount
			}
		}
	}
	return total, nil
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

// Statement returns the postings of id inside [from, to). See SPEC.md invariants 2-4.
func (l *Ledger) Statement(id AccountID, from, to time.Time) ([]StatementLine, error) {
	if !l.HasAccount(id) {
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
	"fmt"
	"strings"

	"example.test/ledger/internal/ledger"
)

// Header is the CSV header of a formatted statement.
const Header = "date,txn,seq,desc,amount,running"

// FormatStatement renders statement lines as CSV. See SPEC.md invariant 6.
func FormatStatement(lines []ledger.StatementLine) string {
	var b strings.Builder
	b.WriteString(Header)
	b.WriteByte('\n')
	for _, ln := range lines {
		fmt.Fprintf(&b, "%s,%s,%d,%s,%s,%s\n",
			ln.Date.Format("2006-01-02"), ln.TxnID, ln.Seq, ln.Desc,
			ln.Amount.String(), ln.Running.String())
	}
	return b.String()
}
EOF

cd /app/ledger
go test ./...
