package store_test

import (
	"path/filepath"
	"testing"
	"time"

	"example.test/ledger/internal/ledger"
	"example.test/ledger/internal/store"
)

func TestSaveAndLoadSnapshot(t *testing.T) {
	l := ledger.New()
	if err := l.OpenAccount("A", "Cash"); err != nil {
		t.Fatalf("OpenAccount A: %v", err)
	}
	if err := l.OpenAccount("B", "Revenue"); err != nil {
		t.Fatalf("OpenAccount B: %v", err)
	}
	tx := ledger.Transaction{
		ID: "T-1", Date: time.Date(2026, 2, 1, 0, 0, 0, 0, time.UTC), Ref: "r1", Desc: "sale",
		Postings: []ledger.Posting{{Account: "A", Amount: 500}, {Account: "B", Amount: -500}},
	}
	if err := l.Post(tx); err != nil {
		t.Fatalf("Post: %v", err)
	}
	path := filepath.Join(t.TempDir(), "snapshot.json")
	if err := store.Save(l, path); err != nil {
		t.Fatalf("Save: %v", err)
	}
	loaded, err := store.Load(path)
	if err != nil {
		t.Fatalf("Load: %v", err)
	}
	bal, err := loaded.Balance("A")
	if err != nil || bal != 500 {
		t.Fatalf("loaded Balance(A) = %d, %v; want 500", bal, err)
	}
	if got := len(loaded.Transactions()); got != 1 {
		t.Fatalf("loaded transactions = %d, want 1", got)
	}
	missing, err := store.Load(filepath.Join(t.TempDir(), "nope.json"))
	if err != nil || len(missing.Accounts()) != 0 {
		t.Fatalf("Load of a missing file = %v, %v; want an empty ledger", missing, err)
	}
}
