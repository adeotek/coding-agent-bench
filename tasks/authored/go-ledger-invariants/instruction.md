`/app/ledger` is a multi-package Go module (`example.test/ledger`) implementing a small double-entry
ledger. Read `SPEC.md` first — it states the five invariants the module must satisfy — then
`docs/ARCHITECTURE.md` for the package layout:

- `internal/money` — `Cents`, `Parse`, `String`, `Split`
- `internal/ledger` — `Ledger`, `OpenAccount`, `Post`, `Balance`, `Statement`
- `internal/report` — `FormatStatement` (CSV)
- `internal/api` — `Service` (`OpenAccount`, `Post`, `Balance`, `Statement`, `AllocateAndPost`)
- `cmd/ledgerctl` — a demo CLI

The happy-path tests pass, but the module violates every invariant in `SPEC.md`:

1. **Exact split allocation.** `money.Split(amount, weights)` must return parts that sum exactly to
   `amount`; each part is the floor or the ceiling of its exact quota `amount × w_i / total`; and
   the leftover cents (the difference between `amount` and the sum of the floors) go to the
   largest fractional remainders, ties to the earlier index. Negative amounts split symmetrically
   with the sign applied to each part. Zero-length weights, all-zero weights or a negative weight
   return an error (`money.ErrInvalidWeights`); they must not panic.
2. **Posting ordering.** `Statement` sorts lines by date ascending and, for equal dates, by the
   transaction's posting sequence (`Seq`) ascending — never by transaction id.
3. **Half-open period.** A statement period `[from, to)` includes a posting dated `from` and
   excludes one dated exactly `to`.
4. **Running balance includes the opening.** `Statement`'s `Running` starts from the account's
   balance of all postings dated strictly before `from`, then accumulates the lines in order.
5. **Strict posting validation and idempotent references.** `Post` rejects a transaction whose
   postings do not sum to zero (`ledger.ErrUnbalanced`), that references an unknown account
   (`ledger.ErrUnknownAccount`), with fewer than two postings or a blank id (`ledger.ErrInvalid`),
   or whose non-empty `Ref` was already used (`ledger.ErrDuplicateRef`). A rejected `Post` must not
   change any balance, statement or sequence state. `OpenAccount` rejects duplicate accounts
   (`ledger.ErrDuplicateAccount`) and a blank id (`ledger.ErrInvalid`).
6. **Statement CSV.** `report.FormatStatement` writes `amount` and `running` with two decimals
   through `money.Cents.String()` (e.g. `10.00`, `-0.05`), not raw cents.

Make all six hold across the packages (`internal/money`, `internal/ledger`, `internal/report`,
`internal/api`). Keep every exported API and signature exactly as it is; you may add unexported
helpers and files. Do not add dependencies (standard library only, no network). `go vet ./...` and
`go test ./...` must pass. Visible tests are restored from pristine copies before grading.
