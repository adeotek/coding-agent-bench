package orders_test

import (
	"context"
	"testing"

	"example.test/orders"
	"example.test/orders/internal/store"
)

func TestCreateGetList(t *testing.T) {
	st := store.New()
	svc := orders.New(st)
	ctx := context.Background()

	created, err := svc.Create(ctx, orders.CreateRequest{
		ID: "A-1", Customer: "acme", SKU: "widget", Quantity: 3,
	})
	if err != nil {
		t.Fatalf("Create: %v", err)
	}
	if created.ID != "A-1" || created.Customer != "acme" || created.Quantity != 3 {
		t.Fatalf("Create returned %+v", created)
	}

	got, err := svc.Get(ctx, "A-1")
	if err != nil {
		t.Fatalf("Get: %v", err)
	}
	if got != created {
		t.Fatalf("Get = %+v, want %+v", got, created)
	}

	if _, err := svc.Create(ctx, orders.CreateRequest{
		ID: "A-2", Customer: "globex", SKU: "gadget", Quantity: 1,
	}); err != nil {
		t.Fatalf("Create A-2: %v", err)
	}
	list, err := svc.List(ctx)
	if err != nil {
		t.Fatalf("List: %v", err)
	}
	if len(list) != 2 || list[0].ID != "A-1" || list[1].ID != "A-2" {
		t.Fatalf("List = %+v, want A-1, A-2", list)
	}
}
