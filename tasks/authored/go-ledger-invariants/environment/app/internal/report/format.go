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
		fmt.Fprintf(&b, "%s,%s,%d,%s,%d,%d\n",
			ln.Date.Format("2006-01-02"), ln.TxnID, ln.Seq, ln.Desc,
			int64(ln.Amount), int64(ln.Running))
	}
	return b.String()
}
