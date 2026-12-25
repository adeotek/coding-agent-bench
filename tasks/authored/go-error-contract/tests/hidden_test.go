package orders_test

import (
	"context"
	"errors"
	"strings"
	"testing"

	"example.test/orders"
	"example.test/orders/internal/store"
)

func TestHiddenValidationErrors(t *testing.T) {
	st := store.New()
	svc := orders.New(st)
	ctx := context.Background()
	cases := []struct {
		name  string
		req   orders.CreateRequest
		field string
	}{
		{"missing id", orders.CreateRequest{Customer: "c", SKU: "s", Quantity: 1}, "id"},
		{"blank id", orders.CreateRequest{ID: "  ", Customer: "c", SKU: "s", Quantity: 1}, "id"},
		{"missing customer", orders.CreateRequest{ID: "A", SKU: "s", Quantity: 1}, "customer"},
		{"missing sku", orders.CreateRequest{ID: "A", Customer: "c", Quantity: 1}, "sku"},
		{"zero quantity", orders.CreateRequest{ID: "A", Customer: "c", SKU: "s", Quantity: 0}, "quantity"},
		{"quantity too high", orders.CreateRequest{ID: "A", Customer: "c", SKU: "s", Quantity: 101}, "quantity"},
	}
	for _, tc := range cases {
		_, err := svc.Create(ctx, tc.req)
		if err == nil {
			t.Fatalf("%s: Create succeeded, want a validation error", tc.name)
		}
		if !errors.Is(err, orders.ErrInvalid) {
			t.Fatalf("%s: errors.Is(err, ErrInvalid) = false (%v)", tc.name, err)
		}
		var verr *orders.ValidationError
		if !errors.As(err, &verr) {
			t.Fatalf("%s: errors.As(*ValidationError) = false (%v)", tc.name, err)
		}
		if verr.Field != tc.field {
			t.Fatalf("%s: ValidationError.Field = %q, want %q", tc.name, verr.Field, tc.field)
		}
		if !strings.Contains(err.Error(), tc.field) {
			t.Fatalf("%s: message %q does not name the field %q", tc.name, err.Error(), tc.field)
		}
	}
	if got := len(st.List()); got != 0 {
		t.Fatalf("invalid creates stored %d rows, want 0", got)
	}
	_, err := svc.Get(ctx, "   ")
	if !errors.Is(err, orders.ErrInvalid) {
		t.Fatalf("Get(blank) = %v, want ErrInvalid", err)
	}
	var verr *orders.ValidationError
	if !errors.As(err, &verr) || verr.Field != "id" {
		t.Fatalf("Get(blank) ValidationError = %+v, want field id", verr)
	}
}

func TestHiddenConflictAndNotFound(t *testing.T) {
	svc := orders.New(store.New())
	ctx := context.Background()
	first, err := svc.Create(ctx, orders.CreateRequest{ID: "A-1", Customer: "c", SKU: "s", Quantity: 2})
	if err != nil {
		t.Fatalf("first Create: %v", err)
	}
	_, err = svc.Create(ctx, orders.CreateRequest{ID: "A-1", Customer: "other", SKU: "x", Quantity: 1})
	if !errors.Is(err, orders.ErrConflict) {
		t.Fatalf("duplicate Create = %v, want ErrConflict", err)
	}
	if !strings.Contains(err.Error(), "A-1") {
		t.Fatalf("conflict message %q does not contain the order id", err.Error())
	}
	got, err := svc.Get(ctx, "A-1")
	if err != nil || got != first {
		t.Fatalf("Get(A-1) = %+v, %v; want %+v", got, err, first)
	}
	_, err = svc.Get(ctx, "missing-9")
	if !errors.Is(err, orders.ErrNotFound) {
		t.Fatalf("Get(missing-9) = %v, want ErrNotFound", err)
	}
	if !strings.Contains(err.Error(), "missing-9") {
		t.Fatalf("not-found message %q does not contain the id", err.Error())
	}
}

func TestHiddenContextCancellation(t *testing.T) {
	st := store.New()
	svc := orders.New(st)
	cancelled, cancel := context.WithCancel(context.Background())
	cancel()
	if _, err := svc.Create(cancelled, orders.CreateRequest{ID: "C-1", Customer: "c", SKU: "s", Quantity: 1}); !errors.Is(err, context.Canceled) {
		t.Fatalf("Create(cancelled) = %v, want context.Canceled", err)
	}
	if got := len(st.List()); got != 0 {
		t.Fatalf("Create with a cancelled context stored %d rows", got)
	}
	if _, err := svc.Get(cancelled, "C-1"); !errors.Is(err, context.Canceled) {
		t.Fatalf("Get(cancelled) = %v, want context.Canceled", err)
	}
	if _, err := svc.List(cancelled); !errors.Is(err, context.Canceled) {
		t.Fatalf("List(cancelled) = %v, want context.Canceled", err)
	}
}

func TestHiddenListOrdering(t *testing.T) {
	svc := orders.New(store.New())
	ctx := context.Background()
	for _, id := range []string{"B", "A", "C"} {
		if _, err := svc.Create(ctx, orders.CreateRequest{ID: id, Customer: "c", SKU: "s", Quantity: 1}); err != nil {
			t.Fatalf("Create(%s): %v", id, err)
		}
	}
	list, err := svc.List(ctx)
	if err != nil {
		t.Fatalf("List: %v", err)
	}
	if len(list) != 3 || list[0].ID != "A" || list[1].ID != "B" || list[2].ID != "C" {
		t.Fatalf("List = %+v, want A, B, C", list)
	}
}
