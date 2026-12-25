# Design notes

- Amounts are signed integer cents (`money.Cents`); positive means inflow to the account.
- A transaction is a set of postings whose amounts sum to zero. The ledger does not classify
  debit/credit; the sign carries it.
- `Ref` is an optional idempotency key for callers that retry a post. A rejected post must be
  completely invisible: no sequence number consumed, no balance change, no recorded reference.
- The statement period is half-open so consecutive periods can be chained without duplicating a
  boundary posting; a statement's running balance starts from the opening balance before the
  period, so it always reconciles with `Balance`.
- The sequence number is assigned at `Post` time and never reused; together with posting order it
  is the tie-break for same-day postings in a statement.
- CSV output follows RFC 4180: descriptions are free text and may contain commas, quotes or line
  breaks. Money values are rendered with `money.Cents.String()`.
- Balances are read far more often than written, so `Balance` should not scan the journal.
- Snapshots (`internal/store`) serialize accounts and transactions as JSON; the journal
  (`internal/audit`) is a plain-text listing for operators.
