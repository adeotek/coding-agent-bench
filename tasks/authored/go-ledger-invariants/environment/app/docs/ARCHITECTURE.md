# Architecture

```
cmd/ledgerctl          demo CLI over api.Service
internal/api           Service: context-aware facade + AllocateAndPost
internal/audit         plain-text journal of accepted transactions
internal/report        statement CSV rendering
internal/ledger        double-entry domain: accounts, transactions, statements
internal/money         Cents, Parse, String, Split
internal/store         JSON snapshot save/load
docs/                  design notes
SPEC.md                the contract
```

Dependencies point downwards only: `cmd -> api -> ledger -> money`, `api -> money`,
`report -> ledger -> money`, `store -> ledger`, `audit -> ledger`. There is no external storage:
`Ledger` keeps transactions in memory in acceptance order, assigns each accepted transaction the
next sequence number, and maintains per-account balances.

`Service` is a context-aware facade: every method checks `ctx.Err()` first and then delegates.
`AllocateAndPost` builds one balanced transaction: a negative posting of the full `amount` on the
source account and one positive posting per target carrying `money.Split`'s parts.

`Ledger` is shared by concurrent callers; every exported method must be safe to call
concurrently and observe a consistent state.
