# Design notes

- Amounts are signed integer cents (`money.Cents`); positive means inflow to the account.
- A transaction is a set of postings whose amounts sum to zero. The ledger does not classify
  debit/credit; the sign carries it.
- `Ref` is an optional idempotency key for callers that retry a post. The ledger rejects a second
  transaction with the same non-empty `Ref`.
- The statement period is half-open so consecutive periods can be chained without duplicating a
  boundary posting.
- The sequence number is assigned at `Post` time and never reused; it is the tie-break for
  same-day postings in a statement.
- CSV money values are rendered with `money.Cents.String()` so spreadsheets parse them as decimals.
