# authored-v2 — pre-registration (SHELVED 2026-12-26; the authored arm was dropped; never frozen)

**Status: SHELVED 2026-12-26 and DROPPED from the instrument; never frozen.** The seven new
`authored-v2` cells were authored 2026-12-25 and hardened the same day after screen #1
saturated; screen #2 (2026-12-26, 145/156) reported every failure as a verifier defect (both
fixed, § Screen #2 outcome), so all seven hardened cells are 3/3 on every arm and **none meets
the 30–80 % band**. **Decision 2026-12-26 (D13, docs/decision-2026-12-26-drop-authored-arm.md):**
the authored arm was dropped from the instrument altogether — the seven hardened cells are
parked in `tasks/authored/` as audit-green regression assets (oracle 1.0 / nop 0.0, mutation
control each) and there is no authored profile, no authored score component on the site and no
authored release-gate slot any more: scores are TB2-only and the gate takes one `cab-core-*`
slot (schema-3 baseline). `authored-v1` (6 cells, frozen 2026-12-19) stays frozen as history;
`docs/authored-v2.txt` is never frozen; a future `authored-v3` may target genuinely harder
failure classes.

## Decision (2026-12-26): (b) drop from the instrument + (c) defer to authored-v3

**Superseded by D13 the same day:** the authored arm itself was dropped from the instrument —
no authored profile, score component or gate slot remains (scores TB2-only, gate schema 3).
The (b) and (c) reasoning below stays as the record of how the decision evolved.

- **(b)** The seven hardened cells leave the instrument: they are parked in `tasks/authored/` as
  audit-green regression assets (useful as a difficulty bench for weaker models), not part of
  `AUTHORED_TASK_LIST` or any gate slot. Freezing a list that is 100 % on every arm would buy no
  arm discrimination while doubling the authored gate slot (18 → 39 trials per release).
- **(c)** No authored instrument change now. A future `authored-v3` should open with failure
  classes these arms have not mastered (the screened families — ordered pool shutdown, cron+DST,
  multi-package ledger invariants, DI scopes, bounded-parallel cancellation, MSBuild
  incrementality — are solved by all four arms even in hardened form); it gets its own
  pre-registration and its own pre-freeze screen before any freeze.
- Unchanged: `docs/authored-v1.txt` is the authored instrument; `docs/authored-tasks.json` keeps
  the parked cells' provenance (audit 1.0/0.0, mutation control); the seeded schema-2 core-v2
  baseline and site are untouched by this decision.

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
| `go-shutdown-leak` | Go | medium | ordered worker pool: starter delivers results in completion order (no per-item `Err`), blocks workers on cancel, leaves `Results` open or double-closed, `Close` not idempotent/re-entrant; hardened contract adds submission-order delivery, per-item `Err`, cancel/close semantics and `Close` callable from inside `Work` | 11 |
| `go-race-cache` | Go | medium | bounded TTL+LRU cache: `Get`/`Stats` off the mutex, `container/list` recency missing, expiry counters wrong; hardened contract adds bounded LRU (`Peek` doesn't promote, `Cap`), injectable clock, exact `Stats` counters under `-race` and an O(1) hot loop | 11 |
| `go-cron-schedule` | Go | medium | 5-field cron engine: starter ignores steps/wrap/names/macros, always ANDs dom+dow, scans minute by minute; hardened contract adds Vixie dom-dow OR rule, DST gap skip + single fire on fall-back repeat, leap/century rules, field-wise search (perf gate) | 12 |
| `go-ledger-invariants` | Go | hard | 23-file, seven-package (money, ledger, report, api, store, audit, cmd) double-entry ledger violating `SPEC.md`: exact largest-remainder `Split`, atomic post/ref/sequence validation, mutex-safe ledger with O(1) `Balance`, ordered half-open statements with opening balance and posting-order tie-break, RFC 4180 CSV, concurrency-safe snapshot/journal adapters | 38 |
| `dotnet-di-captive-dependency` | .NET 11 | medium | four-project composition root + runtime: singleton request context/service (tenant bleed), never-disposed request scopes (audit created ≠ disposed), captive scoped resource behind a singleton (`ValidateScopes`/`ValidateOnBuild` fail), background pump without its own scope; contract requires per-scope isolation, always-disposed scopes (also on throw), per-batch pump scope and cancellation | 21 |
| `dotnet-cancellation-propagation` | .NET 11 | medium | bounded-parallel batch importer: token dropped at every stage (`CancellationToken.None`), `OperationCanceledException` swallowed, `parallelism` ignored; hardened contract adds forwarded token, bounded concurrent enrichment with input-order results, original-exception preservation, writer skipped on failure/cancel, no stray tasks | 12 |
| `dotnet-msbuild-incremental-target` | .NET 11 | medium | MSBuild code-generation wiring: target conditioned on file absence instead of `Inputs`/`Outputs`, generator CLI without `routes.d` fragment support, no stamp for added/removed inputs, prebuilt generator blob, unquoted spaced paths; hardened contract adds ordinal fragment merge, incremental skip (mtime stable), add/remove/edit tracking, generator project reference, spaced paths and per-configuration bookkeeping | 13 |

Anchors (frozen, unchanged): `goos-suffix-trap`, `lockfile-single-writer`, `casefold-relative-path`,
`dotnet-pack-staticwebassets`, `dotnet-culture-invariant-report`, `dotnet-stale-test-gate`.

## Calibration (zero spend, done 2026-12-25; re-run after the hardening round)

Every new cell passed, in its own task dir (the hardened contracts below; `go-error-contract`'s
original control is kept in `docs/authored-tasks.json` history only):

- `./scripts/audit-local.sh tasks/authored/<cell>` → **oracle 1.0, nop 0.0** (zero model tokens;
  audit jobs `cab-local-audit-<cell>`; recorded in `docs/authored-tasks.json`).
- A **mutated-solution negative control**: a plausible partial fix must still fail the verifier.
  - `go-shutdown-leak`: drop the `sync.Once` idempotency guard from `Close` → hidden
    double-`Close` panics (rc 1).
  - `go-race-cache`: fixed cache but `Stats()` without the lock → `-race` DATA RACE (rc 1).
  - `go-cron-schedule`: fixed parser/search but day matching always ANDs dom+dow (OR rule dropped)
    → hidden Vixie OR-rule test fails (rc 1).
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

## Screen #1 outcome (2026-12-25) — FAILED the band

Run: `TASK_FILE=docs/authored-v2.txt N_ATTEMPTS=3 JOB_LABEL=authored-v2-screen ./scripts/bench.sh run
authored -y --max-retries 1` → job `cab-authored-authored-v2-screen-20261225-194757-1683088`,
156 trials (13 cells × 3 attempts × 4 arms), repo `93cb411`, `WEB_POLICY=disabled`:

- **156/156 solved**, 0 failed, 0 exceptions — every arm passes every trial on every cell; no
  arm separated.
- `python3 scripts/audit_contamination.py <job>` → **0/156** trials flagged.
- Every new cell's top-arm pass rate is 1.00 > 0.80 → **all seven fail the band**; the list does
  not freeze. Nothing was dropped: all seven were hardened (§ Hardening round) because the failure
  mode is "too easy for every arm", not "unsolvable".

## Hardening round (2026-12-25)

The seven new cells were reworked in place (same names, harder contracts, except
`go-error-contract`, replaced by `go-cron-schedule` — the error-contract cell overlapped the
anchors' shared seam and was the easiest of the seven). Each hardened cell raises difficulty with stricter multi-invariant
contracts, extra packages/projects, concurrency/race requirements and explicit perf gates rather
than new bug types; the verifier restores pristine visible tests, runs hidden contract tests and
checks per-test outcomes. All seven are re-audited zero-spend after the rework (§ Calibration) and
take exactly **one** second screen on the hardened list (no repeat on an unchanged list to fish for
a better draw).

## Screen #2 outcome (2026-12-26) — no cell in the band

Run: `TASK_FILE=docs/authored-v2.txt N_ATTEMPTS=3 JOB_LABEL=authored-v2-screen2 ./scripts/bench.sh run
authored -y --max-retries 1` → job `cab-authored-authored-v2-screen2-20261226-115129-3741696`,
156 trials, 4 h 08 m, repo `8bbcb7d`:

- **145/156 solved, 0 exceptions, 0 contamination** (`audit_contamination.py` → 0/156).
- The 6 anchors: 3/3 on every arm (sanity ✓).
- Per-cell (moca / opencode / pi / hermes):
  `go-shutdown-leak` 2/3 / 0/3 / 1/3 / 0/3; `go-cron-schedule` 1/3 / 3/3 / 3/3 / 3/3;
  `go-race-cache`, `go-ledger-invariants`, `dotnet-di-captive-dependency`,
  `dotnet-cancellation-propagation`, `dotnet-msbuild-incremental-target`: 3/3 on every arm.
- **All 11 failures trace to two verifier defects, not agent failures** and were fixed after the
  screen:
  1. `go-cron-schedule` (2 moca fails): the agent's own extra test file declared a helper
     `mustParse`, colliding with the hidden test's `mustParse` → package build failure. Fix: hidden
     helpers renamed (`hiddenMustParse`, `hiddenUTC`, `hiddenDay`, `hiddenOpenAB`, `hiddenSumParts`)
     and every Go/.NET verifier now **deletes agent-supplied test files** (`find -name '*_test.go'
     -delete` / `rm -f tests/*/*.cs`) before restoring the pristine visible tests + hidden tests.
  2. `go-shutdown-leak` (9 fails across all four arms): hidden test
     `TestHiddenCloseFromWorkDoesNotDeadlock` submitted its jobs while a worker could already run
     `stop-here` and call `Close()` → `Submit(4): pool: closed` (timing-dependent; the same test
     passed on moca 2/3 and pi 1/3). Fix: the test gates the `stop-here` worker on a `picked` /
     `release` channel pair so every job is accepted before `Close` runs, then checks order/length.
- All six changed verifiers were re-audited zero-spend (**oracle 1.0 / nop 0.0**) and the two
  affected mutation controls re-run (both still fail). A noisy-agent test file (failing test +
  duplicate `mustParse`) no longer breaks grading.
- **Corrected reading:** once the two verifier defects are removed, no arm failed any new cell for
  a genuine reason — **all 7 hardened cells are 3/3 on all four arms**. So no new cell meets the
  30–80 % band; by the pre-registered rule ("a cell whose best arm is > 0.80 on every arm is
  hardened or demoted (anchor)") **all seven saturate**. The failure families (ordered pool
  shutdown, cron parsing+DST, multi-package ledger invariants, DI scopes, bounded-parallel
  cancellation, MSBuild incrementality) are solved by every arm even in hardened form.
- **No freeze.** The list stays PROPOSED; the freeze decision (demote all seven to anchors /
  drop them from the authored instrument / open an `authored-v3` with harder failure classes)
  belongs to the maintainer.

## Pre-freeze difficulty screen (PAID — screens #1 and #2 ran 2026-12-25/26; neither passed)

The pre-registered criteria below are kept as the record; the screens ran (§ Screen #1 / #2
outcome) and the list was shelved and then dropped (D13).

Run the hardened `authored-v2` list once at k = 3 across the four arms (13 × 3 × 4 = 156 trials;
the cells are short, estimate ≤ $1.00 at the pinned model), then freeze or adjust:

```bash
TASK_FILE=docs/authored-v2.txt N_ATTEMPTS=3 JOB_LABEL=authored-v2-screen2 \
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
- No mutation-control regressions (the seven controls in § Calibration stay failing).

On pass: flip `docs/authored-v2.txt` + this file to FROZEN 2026-12-25 (with the file and rendered
list sha256), switch `AUTHORED_TASK_LIST`/`authored` to `docs/authored-v2.txt`, and record the
outcome here. If a cell fails the band it is reworked and re-audited before any second screen; the
screen is never repeated on an unchanged list to fish for a better draw.

## Relationship to the release gate / full-v3

- At the time of this draft: `core-v2` gates were two-slot (`cab-core-*` + `cab-authored-*`).
- **Superseded by D13 (2026-12-26):** the authored arm was dropped — the release gate is a single
  `cab-core-*` slot against a schema-3 (TB2-only) baseline and `cab-authored-*` jobs are refused;
  there is no authored `full-v3` component. `docs/authored-tasks.json` keeps per-cell provenance
  and this prereg stays as the record.

## Outcome

**Shelved 2026-12-26 — never frozen; cells parked as audit-green assets.** Cells authored
2026-12-25; screen #1 (2026-12-25, job `cab-authored-authored-v2-screen-20261225-194757-1683088`)
sat 156/156 → FAILED the band; all seven new cells hardened 2026-12-25; screen #2 (2026-12-26,
job `cab-authored-authored-v2-screen2-20261226-115129-3741696`) scored 145/156 with **all 11
failures traced to two verifier defects** (helper-name collision, hidden-test submit/Close race),
both fixed (`6d1b66a`) and re-audited afterwards — corrected reading: all seven hardened cells are
3/3 on every arm, i.e. **no cell meets the 30–80 % band** (anchors 3/3, 0 contamination, 0
exceptions). Decision (b)+(c): the seven cells are dropped from the authored instrument and
parked in `tasks/authored/`; `authored-v1` remains the authored instrument;
`docs/authored-v2.txt` stays unfrozen and the `authored` profile keeps rendering
`docs/authored-v1.txt`; no baseline or instrument switched.

**D13 (2026-12-26) — the authored arm was dropped.** After (b)+(c), the decision went further:
no authored profile, no authored score component, no authored section on the site and no authored
gate slot; scores are Terminal-Bench-only and `docs/moca-baseline.json` is schema 3 (migrated from
the schema-2 seed's k=6 core job). The cells stay in `tasks/authored/` as local audit/regression
material; this list is never frozen and never rendered. See
`docs/decision-2026-12-26-drop-authored-arm.md`.
