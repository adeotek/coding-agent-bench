// Package audit renders a plain-text journal of accepted transactions.
package audit

import (
	"fmt"
	"io"
	"strings"

	"example.test/ledger/internal/ledger"
)

// WriteJournal writes one line per transaction: "<date> <id> <desc> (<postings>)".
func WriteJournal(w io.Writer, l *ledger.Ledger) error {
	for _, tx := range l.Transactions() {
		desc := strings.ReplaceAll(tx.Desc, "\n", " ")
		if _, err := fmt.Fprintf(w, "%s %s %s (%d)\n",
			tx.Date.Format("2006-01-02"), tx.ID, desc, len(tx.Postings)); err != nil {
			return err
		}
	}
	return nil
}

// Journal returns the journal text for l.
func Journal(l *ledger.Ledger) string {
	var b strings.Builder
	_ = WriteJournal(&b, l)
	return b.String()
}
