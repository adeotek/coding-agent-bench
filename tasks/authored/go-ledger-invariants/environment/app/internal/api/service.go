// Package api is the context-aware facade over the ledger used by the CLI.
package api

import (
	"context"
	"fmt"
	"time"

	"example.test/ledger/internal/ledger"
	"example.test/ledger/internal/money"
)

// Service wraps a Ledger.
type Service struct {
	ledger *ledger.Ledger
}

// New builds a service over l.
func New(l *ledger.Ledger) *Service { return &Service{ledger: l} }

// Ledger exposes the underlying ledger.
func (s *Service) Ledger() *ledger.Ledger { return s.ledger }

// OpenAccount registers an account.
func (s *Service) OpenAccount(ctx context.Context, id ledger.AccountID, name string) error {
	if err := ctx.Err(); err != nil {
		return err
	}
	return s.ledger.OpenAccount(id, name)
}

// Post records a transaction.
func (s *Service) Post(ctx context.Context, tx ledger.Transaction) error {
	if err := ctx.Err(); err != nil {
		return err
	}
	return s.ledger.Post(tx)
}

// Balance returns the account balance.
func (s *Service) Balance(ctx context.Context, id ledger.AccountID) (money.Cents, error) {
	if err := ctx.Err(); err != nil {
		return 0, err
	}
	return s.ledger.Balance(id)
}

// Statement returns the account statement for [from, to).
func (s *Service) Statement(ctx context.Context, id ledger.AccountID, from, to time.Time) ([]ledger.StatementLine, error) {
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	return s.ledger.Statement(id, from, to)
}

// AllocateAndPost moves amount from `from` to the target accounts proportionally
// to weights, in one balanced transaction.
func (s *Service) AllocateAndPost(ctx context.Context, txID string, date time.Time, ref, desc string,
	from ledger.AccountID, targets []ledger.AccountID, weights []int, amount money.Cents) (ledger.Transaction, error) {
	if err := ctx.Err(); err != nil {
		return ledger.Transaction{}, err
	}
	if amount <= 0 {
		return ledger.Transaction{}, fmt.Errorf("amount %s: %w", amount.String(), ledger.ErrInvalid)
	}
	if len(targets) == 0 || len(targets) != len(weights) {
		return ledger.Transaction{}, fmt.Errorf("targets (%d) and weights (%d): %w", len(targets), len(weights), ledger.ErrInvalid)
	}
	parts, err := money.Split(amount, weights)
	if err != nil {
		return ledger.Transaction{}, err
	}
	postings := []ledger.Posting{{Account: from, Amount: -amount}}
	for i, target := range targets {
		postings = append(postings, ledger.Posting{Account: target, Amount: parts[i]})
	}
	tx := ledger.Transaction{ID: txID, Date: date, Ref: ref, Desc: desc, Postings: postings}
	if err := s.ledger.Post(tx); err != nil {
		return ledger.Transaction{}, err
	}
	return tx, nil
}
