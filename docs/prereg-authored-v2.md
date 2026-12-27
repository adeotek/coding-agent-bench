# authored-v2 — pre-registration (SHELVED 2026-12-26; never frozen)

**Status: SHELVED 2026-12-26 — the authored arm was dropped.** The seven new `authored-v2` cells are authored and have passed the
zero-spend gates (`./scripts/audit-local.sh` oracle 1.0 / nop 0.0 and a mutated-solution negative
control each — § Calibration). The list is **not frozen** until the pre-freeze difficulty screen
below has been run and passed; the `authored` profile still renders `docs/authored-v1.txt`, and
`docs/moca-baseline.json` (schema 1, core-v1) is untouched.

## Why authored-v2

`authored-v1` (6 Go/.NET cells, frozen 2026-12-19) saturated in its all-arm round: 72/72 solved
across moca v0.9.5, OpenCode 2.5.1, Pi 1.10.0 and Hermes v1.0.7
(`cab-authored-20261224-184408-94245`, `docs/prereg-authored-v1.md`). Saturated cells still anchor
the overall score but cannot rank arms, so the authored component needs harder cells to carry
signal. `authored-v2` keeps the six v1 cells as anchors and adds seven new cells in the three
failure families the plan calls for: multi-file Go concurrency, multi-project .NET engineering, and
large-repo specification adherence.

## Task list

`docs/authored-v2.txt` — 13 cells (6 anchors + 7 new), same schema as v1 (first token per line,
annotations in comments). Local-only, never quoted as Terminal-Bench numbers (D11/D12).

| cell | lang | difficulty | failure class (no repo/package names) | files |
|---|---|---|---|---|
| `go-shutdown-leak` | Go | medium | worker pool ignores the run context: goroutines block on the queue after cancel, `Results()` never closes, `Run` returns before workers exit, `Close` is not idempotent and races `Submit` | 4 |
| `go-race-cache` | Go | medium | TTL cache reads `Get`/`Stats` off the mutex and increments plain counters: `-race` flags the map + counters drift under concurrent access; expiry/delete counters wrong | 4 |
| `go-error-contract` | Go | medium | store → service → CLI seam builds fresh `errors.New` strings, never `*ValidationError`, ignores the context; CLI maps exit codes by substring: `errors.Is/As` identity lost across packages | 7 |
| `go-ledger-invariants` | Go | hard | 19-file, five-package (money, ledger, report, api, cmd) double-entry ledger violating six `SPEC.md` invariants: exact largest-remainder `Split`, `(Date, Seq)` statement order, half-open `[from, to)`, opening balance in `Running`, strict post/ref validation with no state change on rejection, decimal CSV money | 19 |
| `dotnet-di-captive-dependency` | .NET 11 | medium | three-project composition root registers the request context + order service as singletons: every DI scope shares one context, a singleton captures a scoped service, `ValidateScopes` fails | 10 |
| `dotnet-cancellation-propagation` | .NET 11 | medium | async batch importer drops the caller's token at every stage and swallows `OperationCanceledException`; work continues and the writer is called after cancellation | 5 |
| `dotnet-msbuild-incremental-target` | .NET 11 | medium | MSBuild code-generation target is conditioned on the generated file not existing instead of `Inputs`/`Outputs`: editing `routes.json` and rebuilding incrementally leaves stale generated code | 7 |

Anchors (frozen, unchanged): `goos-suffix-trap`, `lockfile-single-writer`, `casefold-relative-path`,
`dotnet-pack-staticwebassets`, `dotnet-culture-invariant-report`, `dotnet-stale-test-gate`.

## Calibration (zero spend, done 2026-12-25)

Every new cell passed, in its own task dir:

- `./scripts/audit-local.sh tasks/authored/<cell>` → **oracle 1.0, nop 0.0** (zero model tokens;
  audit jobs `cab-local-audit-<cell>`; recorded in `docs/authored-tasks.json`).
- A **mutated-solution negative control**: a plausible partial fix must still fail the verifier.
  - `go-shutdown-leak`: drop the `sync.Once` idempotency guard from `Close` → hidden
    double-`Close` panics (rc 1).
  - `go-race-cache`: fixed cache but `Stats()` without the lock → `-race` DATA RACE (rc 1).
  - `go-error-contract`: fixed service but `Get` wraps `ErrNotFound` with `%v` → hidden
    `errors.Is` check fails (rc 1).
  - `go-ledger-invariants`: fixed split except leftover cents all go to the last index → hidden
    `[34, 33, 33]` expectation fails (rc 1).
  - `dotnet-di-captive-dependency`: scoped context fixed, `IOrderService` left singleton → 5/8
    tests fail including the captive-dependency resolve (rc 1).
  - `dotnet-cancellation-propagation`: token forwarded everywhere but the enrichment swallow kept
    → hidden cancellation test fails on `writer.Calls == 1` (rc 1).
  - `dotnet-msbuild-incremental-target`: fixed target but `Inputs` points at the generated file →
    after editing `routes.json` the incremental build stays stale (no `POST /metrics`) (rc 1).

The visible tests pass on every starter (the bug is invisible to them) and the hidden tests fail on
every starter (`nop = 0.0`).

## Pre-freeze difficulty screen (PAID — not yet run; needs spend approval)

Run the whole `authored-v2` list once at k = 3 across the four arms (13 × 3 × 4 = 156 trials; the
cells are short, estimate ≤ $1.00 at the pinned model), then freeze or adjust:

```bash
TASK_FILE=docs/authored-v2.txt N_ATTEMPTS=3 JOB_LABEL=authored-v2-screen \
  ./scripts/bench.sh run authored -y --max-retries 1
make site
```

**Pass criteria (fixed before the run):**

- For each of the **7 new cells**: at least one arm's pass rate lies in **[0.30, 0.80]** (the cell
  discriminates; neither saturated nor unsolvable). A cell whose best arm is > 0.80 on every arm is
  hardened or demoted (anchor); a cell whose best arm is < 0.30 is hardened or dropped.
- The **6 anchors** stay ≥ 2/3 on every arm (sanity: the suite itself still works).
- **Zero** `make contamination` hits in the screen job.
- No exception class > 10 % of scored trials in the screen job.
- No mutation-control regressions (the seven controls above stay failing).

On pass: flip `docs/authored-v2.txt` + this file to FROZEN 2026-12-25 (with the file and rendered
list sha256), switch `AUTHORED_TASK_LIST`/`authored` to `docs/authored-v2.txt`, and record the
outcome here. If a cell fails the band it is reworked and re-audited before any second screen; the
screen is never repeated on an unchanged list to fish for a better draw.

## Relationship to the release gate / full-v3

- `core-v2` gates stay two-slot (`cab-core-*` + `cab-authored-*`); while `authored-v2` is not frozen
  the authored slot renders authored-v1 (6 cells) as before.
- Once frozen, authored-v2 becomes the authored instrument for `full-v3` and the next `core-v2`
  baseline seed; `docs/authored-tasks.json` keeps per-cell provenance and this prereg.

## Outcome

**Shelved 2026-12-26.** Two paid pre-freeze screens (13 cells × 3 attempts × 4 arms) were run on
this list and its hardened rework: screen #1 saturated 156/156 (0 exceptions, 0 contamination);
screen #2 came back 145/156, and triage showed all 11 failures were two verifier defects (a hidden
helper-name collision and a submit/Close race), not difficulty — after fixing the verifiers the
cells read 3/3 per arm. None landed in the 30–80 % band.

**Decision (2026-12-26):** the authored arm was dropped from the instrument altogether — see
`docs/decision-2026-12-26-drop-authored-arm.md` (D13). The authored-v2 cells stay in
`tasks/authored/` as local audit/regression material; this list is never frozen and never rendered.
