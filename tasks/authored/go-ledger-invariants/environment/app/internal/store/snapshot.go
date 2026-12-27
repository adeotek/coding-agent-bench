// Package store persists ledger snapshots as JSON.
package store

import (
	"encoding/json"
	"errors"
	"os"

	"example.test/ledger/internal/ledger"
)

type snapshot struct {
	Accounts     []ledger.Account     `json:"accounts"`
	Transactions []ledger.Transaction `json:"transactions"`
}

// Save writes the ledger's accounts and transactions to path as JSON.
func Save(l *ledger.Ledger, path string) error {
	snap := snapshot{Accounts: l.Accounts(), Transactions: l.Transactions()}
	data, err := json.MarshalIndent(snap, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(path, append(data, '\n'), 0o644)
}

// Load rebuilds a ledger from path; a missing file yields an empty ledger.
func Load(path string) (*ledger.Ledger, error) {
	l := ledger.New()
	data, err := os.ReadFile(path)
	if errors.Is(err, os.ErrNotExist) {
		return l, nil
	}
	if err != nil {
		return nil, err
	}
	if len(data) == 0 {
		return l, nil
	}
	var snap snapshot
	if err := json.Unmarshal(data, &snap); err != nil {
		return nil, err
	}
	for _, a := range snap.Accounts {
		if err := l.OpenAccount(a.ID, a.Name); err != nil {
			return nil, err
		}
	}
	for _, tx := range snap.Transactions {
		if err := l.Post(tx); err != nil {
			return nil, err
		}
	}
	return l, nil
}
