// Command ledgerctl is a small demo CLI over api.Service.
package main

import (
	"context"
	"fmt"
	"os"
	"time"

	"example.test/ledger/internal/api"
	"example.test/ledger/internal/ledger"
	"example.test/ledger/internal/money"
	"example.test/ledger/internal/report"
)

func main() {
	ctx := context.Background()
	svc := api.New(ledger.New())
	for _, id := range []string{"cash", "rent", "food"} {
		if err := svc.OpenAccount(ctx, ledger.AccountID(id), id); err != nil {
			fmt.Fprintln(os.Stderr, "open account:", err)
			os.Exit(1)
		}
	}
	date := time.Date(2026, 2, 1, 0, 0, 0, 0, time.UTC)
	amount, err := money.Parse("100.00")
	if err != nil {
		fmt.Fprintln(os.Stderr, "parse:", err)
		os.Exit(1)
	}
	if _, err := svc.AllocateAndPost(ctx, "T-1", date, "rent-feb", "february budget",
		"cash", []ledger.AccountID{"rent", "food"}, []int{2, 1}, amount); err != nil {
		fmt.Fprintln(os.Stderr, "allocate:", err)
		os.Exit(1)
	}
	lines, err := svc.Statement(ctx, "cash", date, date.AddDate(0, 1, 0))
	if err != nil {
		fmt.Fprintln(os.Stderr, "statement:", err)
		os.Exit(1)
	}
	fmt.Print(report.FormatStatement(lines))
}
