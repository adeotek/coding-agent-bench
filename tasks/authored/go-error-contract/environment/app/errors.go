package orders

import (
	"errors"
	"fmt"
)

// Sentinel errors of the public contract.
var (
	// ErrInvalid marks a validation failure; see ValidationError for the field.
	ErrInvalid = errors.New("orders: invalid")
	// ErrConflict marks a duplicate order id.
	ErrConflict = errors.New("orders: conflict")
	// ErrNotFound marks a missing order.
	ErrNotFound = errors.New("orders: not found")
)

// ValidationError reports which request field failed validation.
type ValidationError struct {
	Field string
	Msg   string
}

func (e *ValidationError) Error() string {
	return fmt.Sprintf("validation: %s: %s", e.Field, e.Msg)
}

// Unwrap makes errors.Is(err, ErrInvalid) true for every ValidationError.
func (e *ValidationError) Unwrap() error { return ErrInvalid }
