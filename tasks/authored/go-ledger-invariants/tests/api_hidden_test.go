package api_test

import (
	"context"
	"errors"
	"testing"
	"time"

	"example.test/ledger/internal/api"
	"example.test/ledger/internal/ledger"
	"example.test/ledger/internal/money"
)

func TestHiddenAllocateAndPostInvariants(t *testing.T) {
	ctx := context.Background()
	svc := api.New(ledger.New())
	for _, id := range []ledger.AccountID{"cash", "rent", "food", "misc"} {
		if err := svc.OpenAccount(ctx, id, string(id)); err != nil {
			t.Fatalf("OpenAccount(%s): %v", id, err)
		}
	}
	date := time.Date(2026, 2, 1, 0, 0, 0, 0, time.UTC)
	tx, err := svc.AllocateAndPost(ctx, "T-1", date, "budget-1", "split",
		"cash", []ledger.AccountID{"rent", "food", "misc"}, []int{1, 1, 1}, money.Cents(100))
	if err != nil {
		t.Fatalf("AllocateAndPost: %v", err)
	}
	var net money.Cents
	for _, p := range tx.Postings {
		net += p.Amount
	}
	if net != 0 {
		t.Fatalf("transaction does not balance: postings %+v sum to %d", tx.Postings, net)
	}
	if len(tx.Postings) != 4 {
		t.Fatalf("postings = %d, want 4", len(tx.Postings))
	}
	if tx.Postings[0].Account != "cash" || tx.Postings[0].Amount != -100 {
		t.Fatalf("source posting = %+v, want cash -100", tx.Postings[0])
	}
	for i, want := range []money.Cents{34, 33, 33} {
		if got := tx.Postings[i+1].Amount; got != want {
			t.Fatalf("part %d = %d, want %d (largest remainder)", i, got, want)
		}
	}
	if bal, err := svc.Balance(ctx, "cash"); err != nil || bal != -100 {
		t.Fatalf("cash balance = %d, %v; want -100", bal, err)
	}
	if bal, err := svc.Balance(ctx, "rent"); err != nil || bal != 34 {
		t.Fatalf("rent balance = %d, %v; want 34", bal, err)
	}
	if _, err := svc.AllocateAndPost(ctx, "T-2", date, "budget-2", "bad",
		"cash", []ledger.AccountID{"rent", "ghost"}, []int{1, 1}, money.Cents(50)); !errors.Is(err, ledger.ErrUnknownAccount) {
		t.Fatalf("AllocateAndPost with unknown target = %v, want ErrUnknownAccount", err)
	}
	if bal, _ := svc.Balance(ctx, "cash"); bal != -100 {
		t.Fatalf("cash balance after failed allocation = %d, want -100", bal)
	}
	if _, err := svc.AllocateAndPost(ctx, "T-3", date, "budget-3", "zero",
		"cash", []ledger.AccountID{"rent"}, []int{1}, money.Cents(0)); !errors.Is(err, ledger.ErrInvalid) {
		t.Fatalf("AllocateAndPost with zero amount = %v, want ErrInvalid", err)
	}
	cancelled, cancel := context.WithCancel(ctx)
	cancel()
	if _, err := svc.AllocateAndPost(cancelled, "T-4", date, "budget-4", "cancelled",
		"cash", []ledger.AccountID{"rent"}, []int{1}, money.Cents(10)); !errors.Is(err, context.Canceled) {
		t.Fatalf("AllocateAndPost(cancelled) = %v, want context.Canceled", err)
	}
}
