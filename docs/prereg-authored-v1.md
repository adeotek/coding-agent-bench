# Pre-registration — authored-v1 Go/.NET suite (2026-12-19)

Status: pre-registered before the first `authored-v1` paid trial. Once an authored run starts,
nothing above the `Outcome` section changes; a change means a new version file
(`docs/authored-v2.txt`, `docs/prereg-authored-v2.md`).

## Purpose

A small authored suite of coding/debugging cells in **Go** and **.NET** (3 each) for failure classes
the project's measured history hit and Terminal-Bench 2.0 does not cover. The fixtures are synthetic
and generic — no repository, package or private identifier names; provenance records only the
failure class (`docs/authored-tasks.json`).

## Instrument

- **Task list:** `docs/authored-v1.txt` — 6 synthetic cells, frozen 2026-12-19:
  - Go (3): `goos-suffix-trap`, `lockfile-single-writer`, `casefold-relative-path`
  - .NET 11 (3): `dotnet-pack-staticwebassets`, `dotnet-culture-invariant-report`,
    `dotnet-stale-test-gate`
- **Dataset:** local only — `tasks/authored`, rendered by the `authored` profile as
  `{path: tasks/authored, task_names: docs/authored-v1.txt}`. Never merged into a
  `terminal-bench@2.0` job (D12). File sha256 `7cb341f2…6881`; rendered-list
  sha256 `4322b637…9a91`.
- **Attempts:** k = 3 per cell (`DEFAULT_ATTEMPTS["authored"] = 3`).
- **Arms:** moca per release for the core release gate (`AGENTS=moca`); all arms (moca, OpenCode,
  Pi, Hermes) for a full milestone round.
- **Command:** `AGENTS=moca JOB_LABEL=v<version> ./scripts/bench.sh run authored -y --max-retries 1`
  (core release gate), or `./scripts/bench.sh run authored -y --max-retries 1` for all arms (full).
- **Unit:** score = mean of the 6 per-cell pass rates; a no-verdict trial leaves its cell's
  denominator and never scores 0.
- **Resolution statement:** 6 cells at k = 3 is a small instrument — it cannot resolve small swings
  on its own; its job is to cover the Go/.NET failure classes and enter the overall score.

## Composite arrangement (D11, decided 2026-12-19)

- The **overall score** for an arm is the mean of the per-cell pass rates over the **union** of
  scoreable cells from its TB2 job and its authored job (`tb2:<task>` / `authored:<task>`, equal
  weight per cell). Both components — `TB2-only` and `authored-only` — are always shown next to the
  overall; the overall is never presented as a Terminal-Bench number.
- Authored share of the overall: **6/(N+6)** — 33.3 % in `core-v1` (12+6), 18.2 % in `full-v1`
  (27+6), ≈13.6 % in a 38-cell `full-v2`. Weights are fixed by the frozen lists and never re-weighted
  after seeing outcomes.
- The 100-pt bench score (`SCORE_POINTS`) is computed on the combined arm stats (correctness limb
  = the same union score; median/tokens over the union trials).
- An arm with no authored job for its version shows `authored run missing`, never a TB2-only
  overall.

## Decision rule

- Same shared `verdict()` as the bench: **better / worse** = 95 % paired task-bootstrap CI
  (2000 resamples, seed 20261217) excludes 0 **and** exact McNemar on majority flips has p < 0.10;
  **on par** = CI inside ±5 pts (δ = 0.05); otherwise **undetermined**. Never loosen δ after
  seeing the data.
- Secondary axes (tokens ratio, median-time ratio): a difference needs a CI excluding 1.0 and
  ≥ 20 % separation. Cost displayed, not scored.

## Adaptive top-up (full milestones)

After the base authored round, a cell is topped up to total k = 10 when any arm's cell rate is
mixed (0 < rate < 1), or two arms sit on opposite sides of 0.5, or the cell had a no-verdict trial.
Top-up attempts are pooled into the arm (`label=<arm>=<base>+<topup>`), same rule as `full-v1`.
The core release gate does **not** top up.

## Audit and provenance

Each cell passes the local oracle/nop audit before its commit (`oracle = 1.0`, `nop = 0.0`,
zero model tokens): `./scripts/audit-local.sh tasks/authored/<cell>`. Audit jobs and base-image
digests (`.NET SDK 11.0` resolved digest pinned) are recorded in `docs/authored-tasks.json`.
Mutated-solution checks fail each verifier (recorded per task there). Verifiers restore pristine
visible tests and inject hidden tests/assertions; each verifier tests the task, not the reference
solution's private choices, the verifier's own network access, or a leftover smoke artifact.

## Outcome

**All-arm base round complete 2026-12-24 20:14 EET** (start 18:44 EET, 1 h 30 m wall;
driver rc=0; job `cab-authored-20261224-184408-94245`, Harbor 0.25.0, repo `4423d86`,
local dataset `tasks/authored`, list sha256 `4322b637…9a91`). Four arms × six cells ×
k=3: **72/72 trials**, **72 solved**, 0 failed, 0 no-verdict, **no exceptions**.
Reported cost $0.1052 (moca $0.0394, OpenCode $0.0386, Pi $0.0272; Hermes reports
none); 3,262,601 input / 80,552 output tokens.

| arm | version | authored score | 95 % CI | trials |
|---|---|---:|---|---:|
| moca | v0.9.5 | 100.0 % | 100.0–100.0 % | 18/18 |
| OpenCode | 2.5.1 | 100.0 % | 100.0–100.0 % | 18/18 |
| Pi | 1.10.0 | 100.0 % | 100.0–100.0 % | 18/18 |
| Hermes | v1.0.7 | 100.0 % | 100.0–100.0 % | 18/18 |

Every cell passed 3/3 for every arm. `scripts/topup_cells.py` selected **0/6 cells**
(no mixed rate, no arms on opposite sides of 0.5, no no-verdict trial), so the
pre-registered adaptive top-up was not triggered and no second leg was run.

**Outcome:** authored-v1 is **saturated at 100 % across all four arms** at k=3 — the
six cells cover their intended Go/.NET failure classes but do not separate these
agents. The D11 overall score now carries an authored component for all four arms:
moca **79.3 %** (TB2 76.2 %, authored 100.0 %), OpenCode **82.6 %** (TB2 79.9 %,
authored 100.0 %), Pi **77.4 %** (TB2 73.9 %, authored 100.0 %), Hermes **77.6 %**
(TB2 74.2 %, authored 100.0 %); pairwise correctness verdicts remain undetermined
(smallest McNemar p = 0.250). The older moca-only authored-v0.9.5 release-gate job
`cab-authored-v0.9.5-20261220-025249-1739476` remains in the store and contributes
its own 18/18 passes to the site's pooled moca authored column (36/36).
