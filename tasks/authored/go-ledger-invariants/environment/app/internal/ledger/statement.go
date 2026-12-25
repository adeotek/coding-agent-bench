package ledger

import (
	"sort"
	"time"

	"example.test/ledger/internal/money"
)

// Statement returns the postings of id inside [from, to). See SPEC.md invariants 2-4.
func (l *Ledger) Statement(id AccountID, from, to time.Time) ([]StatementLine, error) {
	if !l.HasAccount(id) {
		return nil, ErrUnknownAccount
	}
	var lines []StatementLine
	for i, tx := range l.txns {
		if tx.Date.Before(from) || tx.Date.After(to) {
			continue
		}
		for _, p := range tx.Postings {
			if p.Account != id {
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
	sort.Slice(lines, func(i, j int) bool {
		if !lines[i].Date.Equal(lines[j].Date) {
			return lines[i].Date.Before(lines[j].Date)
		}
		return lines[i].TxnID < lines[j].TxnID
	})
	var running money.Cents
	for i := range lines {
		running += lines[i].Amount
		lines[i].Running = running
	}
	return lines, nil
}
