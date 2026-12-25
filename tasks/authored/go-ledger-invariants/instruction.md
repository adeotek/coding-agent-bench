`/app/ledger` is a multi-package Go module (`example.test/ledger`) implementing a small double-entry
ledger. `SPEC.md` is the contract; `docs/ARCHITECTURE.md` describes the package layout:

- `internal/money` — `Cents`, `Parse`, `String`, `Split`
- `internal/ledger` — `Ledger`, accounts, transactions, statements
- `internal/report` — `FormatStatement` (CSV)
- `internal/api` — context-aware `Service` facade (`OpenAccount`, `Post`, `Balance`, `Statement`,
  `AllocateAndPost`)
- `internal/store` — JSON snapshot save/load
- `internal/audit` — plain-text journal
- `cmd/ledgerctl` — demo CLI

The happy-path unit tests pass, but real usage breaks `SPEC.md` in several places: splitting an
amount loses cents; a statement ends on the wrong day, orders same-day transactions wrongly and
its running balance does not reconcile with the account; posting accepts transactions that do not
balance and duplicate references; the CSV is not valid once a description contains a separator;
`Balance` gets slow as the journal grows; and using one ledger from several goroutines breaks under
`go test -race`.

Make the implementation satisfy every requirement in `SPEC.md` across the packages (money, ledger,
report, api, store, audit). Keep every exported API and signature exactly as it is; you may add
unexported helpers and files. Do not add dependencies (standard library only, no network).
`go build ./...`, `go vet ./...` and `go test ./...` must pass. Visible tests are restored from
pristine copies before grading, so editing tests does not help.
