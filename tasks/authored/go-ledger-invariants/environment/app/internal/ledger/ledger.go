package ledger

import (
	"fmt"
	"sort"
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
	for _, p := range tx.Postings {
		if !l.HasAccount(p.Account) {
			return fmt.Errorf("transaction %s: %w", tx.ID, ErrUnknownAccount)
		}
	}
	seq := l.nextSeq
	l.nextSeq++
	l.txns = append(l.txns, tx)
	l.seqs = append(l.seqs, seq)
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

// Accounts returns the opened accounts ordered by id.
func (l *Ledger) Accounts() []Account {
	out := make([]Account, 0, len(l.accounts))
	for _, a := range l.accounts {
		out = append(out, a)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ID < out[j].ID })
	return out
}

// Transactions returns the accepted transactions in acceptance order.
func (l *Ledger) Transactions() []Transaction {
	out := make([]Transaction, len(l.txns))
	copy(out, l.txns)
	return out
}
