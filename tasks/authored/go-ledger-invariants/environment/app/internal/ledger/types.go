package ledger

import (
	"time"

	"example.test/ledger/internal/money"
)

// AccountID identifies an account.
type AccountID string

// Posting is one signed movement on an account.
type Posting struct {
	Account AccountID
	Amount  money.Cents
}

// Transaction is a balanced set of postings.
type Transaction struct {
	ID       string
	Date     time.Time
	Ref      string
	Desc     string
	Postings []Posting
}

// Account is an opened account.
type Account struct {
	ID   AccountID
	Name string
}

// StatementLine is one posting of an account inside a statement period.
type StatementLine struct {
	Date    time.Time
	TxnID   string
	Seq     int
	Desc    string
	Amount  money.Cents
	Running money.Cents
}
