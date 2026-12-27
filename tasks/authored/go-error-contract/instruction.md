`/app/orders` is a Go module (`example.test/orders`) with a small order service:

- `internal/store` — an in-memory store (`Store` with `Insert`, `Get`, `List`, plus `LoadFile` /
  `SaveFile` for the CLI's JSON file). It reports `store.ErrDuplicateRow` and `store.ErrNoRow`.
- `orders` (module root) — the public API: `Order`, `CreateRequest`, `Service`, `New(*store.Store)`,
  and the error contract in `errors.go`:
  - `errors.Is(err, orders.ErrInvalid)` for validation failures, with a `*orders.ValidationError`
    carrying the offending `Field` (order of checks: `id`, `customer`, `sku`, `quantity`;
    `quantity` must be 1–100), and the message naming the field;
  - `errors.Is(err, orders.ErrConflict)` for a duplicate order id, with the id in the message;
  - `errors.Is(err, orders.ErrNotFound)` for `Get` of an unknown id, with the id in the message.
- `cmd/ordersctl` — a CLI over the service (`ordersctl [--data FILE] create|get|list ...`) whose
  exit codes are part of the contract: `0` ok, `2` invalid input, `3` not found, `4` conflict,
  `1` anything else.

The success-path tests pass, but error identity is lost: the service builds fresh `errors.New`
strings instead of wrapping the contract errors (so `errors.Is` / `errors.As` fail across the
service boundary), validation never returns a `*ValidationError`, the CLI maps exit codes by
substring matching instead of `errors.Is`, and the service methods ignore the context.

Make the contract hold:

- `Create(ctx, req)` validates the request and returns a `*ValidationError` (wrapping `ErrInvalid`)
  naming the first invalid field; a duplicate id returns an error wrapping `ErrConflict` that
  mentions the id; nothing is stored on failure.
- `Get(ctx, id)` returns a `*ValidationError` for a blank id and an error wrapping `ErrNotFound`
  (id in the message) for an unknown id.
- `List(ctx)` returns the orders sorted by id ascending.
- All three methods honour `ctx`: if it is already done they return an error wrapping `ctx.Err()`
  (`context.Canceled` / `context.DeadlineExceeded`) and perform no mutation.
- `cmd/ordersctl` derives its exit codes from `errors.Is` against the contract errors (2/3/4 above),
  so an invalid input exits 2, a missing order exits 3, and a duplicate exits 4.
- `go vet ./...` and `go test ./...` pass.

Keep the exported API (`orders.Order`, `orders.CreateRequest`, `orders.Service`, `orders.New`,
`orders.ErrInvalid`, `orders.ErrConflict`, `orders.ErrNotFound`, `orders.ValidationError`, the
`internal/store` API) and the CLI's flags/subcommands exactly as they are. You may add unexported
helpers and files. Do not add dependencies (standard library only, no network). The visible test
file is restored from a pristine copy before grading, so editing tests does not help.
