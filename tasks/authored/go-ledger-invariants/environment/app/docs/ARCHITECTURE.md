# Architecture

```
cmd/ledgerctl          demo CLI over api.Service
internal/api           Service: thin context-aware facade + AllocateAndPost
internal/report        statement CSV rendering
internal/ledger        double-entry domain: accounts, transactions, statements
internal/money         Cents, Parse, String, Split
docs/                  design notes
SPEC.md                the contract (six invariants)
```

Dependencies point downwards only: `cmd -> api -> ledger -> money`, `api -> money`,
`report -> ledger -> money`. There is no storage layer: `Ledger` keeps transactions in memory in
posting order and assigns each accepted transaction the next sequence number.

`Service` is a context-aware facade: every method checks `ctx.Err()` first and then delegates.
`AllocateAndPost` builds one balanced transaction: a negative posting of the full `amount` on the
source account and one positive posting per target carrying `money.Split`'s parts.
