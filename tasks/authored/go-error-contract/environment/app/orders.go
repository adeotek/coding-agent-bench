// Package orders is a small order service over an in-memory store.
package orders

// Order is a stored order.
type Order struct {
	ID       string `json:"id"`
	Customer string `json:"customer"`
	SKU      string `json:"sku"`
	Quantity int    `json:"quantity"`
}

// CreateRequest is the input to Service.Create.
type CreateRequest struct {
	ID       string
	Customer string
	SKU      string
	Quantity int
}
