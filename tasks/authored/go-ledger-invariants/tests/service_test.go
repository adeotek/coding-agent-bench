package api_test

import (
	"context"
	"testing"
	"time"

	"example.test/ledger/internal/api"
	"example.test/ledger/internal/ledger"
	"example.test/ledger/internal/money"
)

func TestAllocateAndPostEvenSplit(t *testing.T) {
	ctx := context.Background()
	svc := api.New(ledger.New())
	for _, id := range []ledger.AccountID{"cash", "rent", "food"} {
		if err := svc.OpenAccount(ctx, id, string(id)); err != nil {
			t.Fatalf("OpenAccount(%s): %v", id, err)
		}
	}
	tx, err := svc.AllocateAndPost(ctx, "T-1", time.Date(2026, 2, 1, 0, 0, 0, 0, time.UTC),
		"budget", "february", "cash", []ledger.AccountID{"rent", "food"}, []int{1, 1}, money.Cents(100))
	if err != nil {
		t.Fatalf("AllocateAndPost: %v", err)
	}
	if len(tx.Postings) != 3 {
		t.Fatalf("postings = %d, want 3", len(tx.Postings))
	}
	bal, err := svc.Balance(ctx, "rent")
	if err != nil || bal != 50 {
		t.Fatalf("rent balance = %d, %v; want 50", bal, err)
	}
	bal, err = svc.Balance(ctx, "food")
	if err != nil || bal != 50 {
		t.Fatalf("food balance = %d, %v; want 50", bal, err)
	}
	bal, err = svc.Balance(ctx, "cash")
	if err != nil || bal != -100 {
		t.Fatalf("cash balance = %d, %v; want -100", bal, err)
	}
}
