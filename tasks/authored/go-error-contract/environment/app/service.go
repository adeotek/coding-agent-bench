package orders

import (
	"context"
	"errors"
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
	if strings.TrimSpace(req.Customer) == "" {
		return Order{}, errors.New("bad request: customer is required")
	}
	if strings.TrimSpace(req.SKU) == "" {
		return Order{}, errors.New("bad request: sku is required")
	}
	if req.Quantity < 1 || req.Quantity > 100 {
		return Order{}, errors.New("bad request: quantity must be between 1 and 100")
	}
	row := store.Row{ID: req.ID, Customer: req.Customer, SKU: req.SKU, Quantity: req.Quantity}
	if err := s.store.Insert(row); err != nil {
		return Order{}, errors.New("order already exists: " + req.ID)
	}
	return toOrder(row), nil
}

// Get returns one order by id.
func (s *Service) Get(ctx context.Context, id string) (Order, error) {
	if strings.TrimSpace(id) == "" {
		return Order{}, errors.New("bad request: id is required")
	}
	row, err := s.store.Get(id)
	if err != nil {
		return Order{}, errors.New("no such order: " + id)
	}
	return toOrder(row), nil
}

// List returns every order.
func (s *Service) List(ctx context.Context) ([]Order, error) {
	rows := s.store.List()
	out := make([]Order, 0, len(rows))
	for _, row := range rows {
		out = append(out, toOrder(row))
	}
	return out, nil
}

func toOrder(row store.Row) Order {
	return Order{ID: row.ID, Customer: row.Customer, SKU: row.SKU, Quantity: row.Quantity}
}
