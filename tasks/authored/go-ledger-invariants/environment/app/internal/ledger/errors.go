package ledger

import "errors"

// Sentinel errors of the ledger contract.
var (
	ErrUnknownAccount   = errors.New("ledger: unknown account")
	ErrDuplicateAccount = errors.New("ledger: duplicate account")
	ErrUnbalanced       = errors.New("ledger: unbalanced transaction")
	ErrDuplicateRef     = errors.New("ledger: duplicate ref")
	ErrInvalid          = errors.New("ledger: invalid")
)
