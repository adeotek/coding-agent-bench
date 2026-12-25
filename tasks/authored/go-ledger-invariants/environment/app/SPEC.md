# Ledger specification

The ledger is a small double-entry bookkeeping module used by `cmd/ledgerctl`. This file is the
contract; the tests in `internal/*/hidden` (not visible here) check it directly.

## Invariants

### 1. Exact split allocation

`money.Split(amount Cents, weights []int) ([]Cents, error)` divides `amount` across `weights`
proportionally:

- `sum(parts) == amount` — never lose or gain a cent;
- every part is the floor or the ceiling of its exact quota `amount * w_i / total` (so equal
  weights differ by at most one cent);
- leftover cents (the gap between `amount` and the sum of the floors) go to the largest fractional
  remainders (`amount * w_i mod total`), ties broken by the earlier index;
- a negative `amount` splits symmetrically and every part carries the sign;
- no weights, all-zero weights or any negative weight return `money.ErrInvalidWeights` (no panic).

### 2. Posting order

A transaction gets the next posting sequence (`Seq`, starting at 1) when `Post` accepts it.
`Ledger.Statement` orders lines by `Date` ascending and, for equal dates, by `Seq` ascending.

### 3. Half-open period

`Ledger.Statement(id, from, to)` selects postings with `from <= Date < to`. A posting dated exactly
`to` is excluded; one dated exactly `from` is included.

### 4. Running balance

Each `StatementLine.Running` is the account's balance after that line, starting from the balance
of all postings dated strictly before `from` (the opening balance).

### 5. Strict posting and account validation

- `Ledger.Post` rejects a transaction whose postings do not sum to zero (`ledger.ErrUnbalanced`),
  that uses an account that was never opened (`ledger.ErrUnknownAccount`), that has a blank `ID` or
  fewer than two postings (`ledger.ErrInvalid`), or whose non-empty `Ref` was already used
  (`ledger.ErrDuplicateRef`, errors.Is must match).
- A rejected `Post` changes no state: no balance, no statement line, no consumed `Seq`, no recorded
  `Ref`.
- `Ledger.OpenAccount` rejects a duplicate id (`ledger.ErrDuplicateAccount`) and a blank id
  (`ledger.ErrInvalid`).
- An empty `Ref` is allowed and never counts as a duplicate.

### 6. Statement CSV

`report.FormatStatement` writes the header

```
date,txn,seq,desc,amount,running
```

and one row per line with `date` as `YYYY-MM-DD`, `seq` decimal, and `amount`/`running` rendered by
`money.Cents.String()` (`12.34`, `-0.05`).

## Example

Posting two transactions on account `A` (opening 10.00 before the period, then 2.00 in the period)
yields a statement whose first in-period line has `Running = 12.00`.
