#!/bin/bash
set -euo pipefail

# Wrap the contract sentinels with %w across the store -> service boundary, return
# *ValidationError for every field check, honour the context, and let the CLI map
# exit codes with errors.Is instead of substring matching.
cat > /app/orders/service.go <<'EOF'
package orders

import (
	"context"
	"errors"
	"fmt"
	"strings"

	"example.test/orders/internal/store"
)

// Service is the public order service.
type Service struct {
	store *store.Store
}

// New builds a service over st.
func New(st *store.Store) *Service { return &Service{store: st} }

// Create validates and stores a new order.
func (s *Service) Create(ctx context.Context, req CreateRequest) (Order, error) {
	if err := ctx.Err(); err != nil {
		return Order{}, err
	}
	if err := validateCreate(req); err != nil {
		return Order{}, err
	}
	row := store.Row{ID: req.ID, Customer: req.Customer, SKU: req.SKU, Quantity: req.Quantity}
	if err := s.store.Insert(row); err != nil {
		if errors.Is(err, store.ErrDuplicateRow) {
			return Order{}, fmt.Errorf("order %s: %w", req.ID, ErrConflict)
		}
		return Order{}, fmt.Errorf("order %s: %w", req.ID, err)
	}
	return toOrder(row), nil
}

// Get returns one order by id.
func (s *Service) Get(ctx context.Context, id string) (Order, error) {
	if err := ctx.Err(); err != nil {
		return Order{}, err
	}
	if strings.TrimSpace(id) == "" {
		return Order{}, &ValidationError{Field: "id", Msg: "id is required"}
	}
	row, err := s.store.Get(id)
	if err != nil {
		if errors.Is(err, store.ErrNoRow) {
			return Order{}, fmt.Errorf("order %s: %w", id, ErrNotFound)
		}
		return Order{}, fmt.Errorf("order %s: %w", id, err)
	}
	return toOrder(row), nil
}

// List returns every order sorted by id.
func (s *Service) List(ctx context.Context) ([]Order, error) {
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	rows := s.store.List()
	out := make([]Order, 0, len(rows))
	for _, row := range rows {
		out = append(out, toOrder(row))
	}
	return out, nil
}

func validateCreate(req CreateRequest) error {
	if strings.TrimSpace(req.ID) == "" {
		return &ValidationError{Field: "id", Msg: "id is required"}
	}
	if strings.TrimSpace(req.Customer) == "" {
		return &ValidationError{Field: "customer", Msg: "customer is required"}
	}
	if strings.TrimSpace(req.SKU) == "" {
		return &ValidationError{Field: "sku", Msg: "sku is required"}
	}
	if req.Quantity < 1 || req.Quantity > 100 {
		return &ValidationError{Field: "quantity", Msg: "quantity must be between 1 and 100"}
	}
	return nil
}

func toOrder(row store.Row) Order {
	return Order{ID: row.ID, Customer: row.Customer, SKU: row.SKU, Quantity: row.Quantity}
}
EOF

cat > /app/orders/cmd/ordersctl/main.go <<'EOF'
// Command ordersctl is the CLI over the orders service.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"

	"example.test/orders"
	"example.test/orders/internal/store"
)

func main() {
	os.Exit(run(os.Args[1:]))
}

func run(args []string) int {
	fs := flag.NewFlagSet("ordersctl", flag.ContinueOnError)
	dataPath := fs.String("data", "", "JSON file used to persist orders")
	if err := fs.Parse(args); err != nil {
		return 1
	}
	rest := fs.Args()
	if len(rest) == 0 {
		fmt.Fprintln(os.Stderr, "usage: ordersctl [--data FILE] <create|get|list> ...")
		return 1
	}
	st, err := store.LoadFile(*dataPath)
	if err != nil {
		fmt.Fprintln(os.Stderr, "load:", err)
		return 1
	}
	svc := orders.New(st)
	ctx := context.Background()

	switch rest[0] {
	case "create":
		cf := flag.NewFlagSet("create", flag.ContinueOnError)
		id := cf.String("id", "", "order id")
		customer := cf.String("customer", "", "customer")
		sku := cf.String("sku", "", "sku")
		qty := cf.Int("qty", 0, "quantity")
		if err := cf.Parse(rest[1:]); err != nil {
			return 1
		}
		order, err := svc.Create(ctx, orders.CreateRequest{
			ID: *id, Customer: *customer, SKU: *sku, Quantity: *qty,
		})
		if err != nil {
			return exitCode(err)
		}
		if err := st.SaveFile(*dataPath); err != nil {
			return 1
		}
		out, _ := json.Marshal(order)
		fmt.Println(string(out))
		return 0
	case "get":
		gf := flag.NewFlagSet("get", flag.ContinueOnError)
		id := gf.String("id", "", "order id")
		if err := gf.Parse(rest[1:]); err != nil {
			return 1
		}
		order, err := svc.Get(ctx, *id)
		if err != nil {
			return exitCode(err)
		}
		out, _ := json.Marshal(order)
		fmt.Println(string(out))
		return 0
	case "list":
		list, err := svc.List(ctx)
		if err != nil {
			return exitCode(err)
		}
		out, _ := json.Marshal(list)
		fmt.Println(string(out))
		return 0
	default:
		fmt.Fprintln(os.Stderr, "unknown command:", rest[0])
		return 1
	}
}

// exitCode maps a service error to the CLI contract:
// 0 ok, 2 invalid input, 3 not found, 4 conflict, 1 anything else.
func exitCode(err error) int {
	switch {
	case errors.Is(err, orders.ErrInvalid):
		return 2
	case errors.Is(err, orders.ErrNotFound):
		return 3
	case errors.Is(err, orders.ErrConflict):
		return 4
	default:
		return 1
	}
}
EOF

cd /app/orders
go test ./...
