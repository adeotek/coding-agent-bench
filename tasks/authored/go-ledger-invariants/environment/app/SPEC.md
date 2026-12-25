# Ledger specification

This file is the contract for the `example.test/ledger` module. The hidden grading tests check it
directly, beyond the happy-path visible tests.

## 1. Money

`money.Cents` is a signed 64-bit cent amount.

- `Cents.String()` renders the amount with exactly two decimals and a leading `-` for negative
  values: `12.34`, `-0.05`, `0.00`. Zero never renders as `-0.00`.
- `money.Parse(text)` accepts, after trimming surrounding whitespace: an optional `-` sign, one or
  more decimal digits (leading zeros allowed), optionally followed by `.` and exactly two digits.
  No `+` sign, no grouping separators, no spaces inside the number. It returns `money.ErrInvalid`
  for anything else, and also when the value does not fit in an `int64` of cents.
  `Parse("-0.00")` returns `0`.
- `money.Split(amount Cents, weights []int) ([]Cents, error)` divides `amount` across `weights`:

  - `sum(parts) == amount` — never lose or gain a cent;
  - every part is the floor or the ceiling of its exact quota `amount * w_i / total` (so equal
    weights differ by at most one cent);
  - the leftover cents (the gap between `amount` and the sum of the floors) go to the largest
    fractional remainders (`amount * w_i mod total`), ties broken by the earlier index;
  - a negative `amount` splits symmetrically and every part carries the sign;
  - empty weights, all-zero weights or any negative weight return `money.ErrInvalidWeights`
    (never panic).

## 2. Accounts and posting

- `Ledger.OpenAccount(id, name)` rejects a blank id with `ErrInvalid` and a duplicate id with
  `ErrDuplicateAccount`.
- `Ledger.Post(tx)` validates in this order and rejects with the given sentinel (errors.Is must
  match):
  1. blank `ID` or fewer than two postings → `ErrInvalid`;
  2. any posting on an account that was never opened → `ErrUnknownAccount`;
  3. postings that do not sum to zero → `ErrUnbalanced`;
  4. a non-empty `Ref` that was already used by an accepted transaction → `ErrDuplicateRef`.
  An empty `Ref` is allowed and never counts as a duplicate.
- A rejected `Post` changes no state: no balance, no statement line, no consumed sequence number,
  no recorded reference.
- An accepted `Post` gets the next sequence number (`Seq`, starting at 1), stores a copy of the
  transaction, records its non-empty `Ref`, and updates balances.
- Multiple postings on the same account inside one transaction are allowed and keep their posting
  order.
- `Ledger.Balance(id)` returns the sum of all postings on the account, or `ErrUnknownAccount` for an
  unknown id. It must be fast with respect to the number of accepted transactions: tens of
  thousands of postings followed by tens of thousands of `Balance` calls complete in well under a
  second.
- `Ledger.Accounts()` returns the opened accounts ordered by id. `Ledger.Transactions()` returns the
  accepted transactions in acceptance order.

## 3. Statements

`Ledger.Statement(id, from, to)` returns the account's postings inside the **half-open** period
`[from, to)` — a posting dated exactly `to` is excluded, one dated exactly `from` is included — or
`ErrUnknownAccount` for an unknown id.

- Ordering: `Date` ascending, then `Seq` ascending, then posting order within a transaction (a
  transaction may contribute several lines for the same account on the same date).
- `Running` is the account balance after each line, starting from the **opening balance**: the sum
  of all postings on that account dated strictly before `from`.
- An empty period (or `from == to`) returns no lines without error.

## 4. Statement CSV

`report.FormatStatement(lines)` produces RFC 4180 CSV with a header row

```
date,txn,seq,desc,amount,running
```

and one row per line: `date` as `YYYY-MM-DD`, `seq` decimal, `amount` and `running` rendered by
`money.Cents.String()`. Any field containing a comma, a double quote, or a line break must be
quoted, and embedded double quotes doubled. Rows end with `\n`.

## 5. Concurrency

A `Ledger` is safe for concurrent use: `OpenAccount`, `Post`, `Balance`, `Statement`, `Accounts`
and `Transactions` may be called from many goroutines at once without data races, and each call
observes a consistent state. `go test -race ./...` must pass.

## 6. Adapters

`internal/api` (`Service`) is a context-aware facade over the ledger: every method first checks
`ctx.Err()` and returns it when done; `AllocateAndPost` builds one balanced transaction from
`money.Split` (a negative posting of the full amount on the source account and one positive posting
per target, in target order), posts it, and returns it — nothing is stored when posting fails.
`internal/store` saves and reloads a ledger snapshot as JSON; `internal/audit` renders a journal.
