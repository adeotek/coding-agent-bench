# Pre-registration — core-v1 instrument and moca release gate (2026-12-19)

Status: pre-registered before the first `core-v1` paid trial. Once a core run starts, nothing above
the `Outcome` section changes; a change means a new version file (`docs/tb2-core-v2.txt`,
`docs/prereg-core-v2.md`).

## Purpose

Goals 1 and 3 of the bench: a fast instrument that tracks **moca** release-to-release and gates a
release against the last accepted baseline. `core` answers "did anything regress at all?"; it does
not try to establish whether moca is better/worse than the other agents (that is `full`).

## Instrument

- **Task list:** `docs/tb2-core-v1.txt` — 12 cells, frozen 2026-12-19: 5 **anchors** (every arm
  passed ≥ 2/3 today) and 7 **signal** cells (cross-arm spread ≥ 1/3 today), spanning all 8
  categories in `docs/tb2-meta.json`. No cell on `docs/tb2-watch.txt` or in
  `docs/task-side.json`. File sha256 `c33875e7…3857`; rendered list sha256 `df4ce271…1671`.
- **Attempts:** k = 3 per cell (`N_ATTEMPTS` default for the `core` profile).
- **Arms:** `AGENTS=moca` per release; all arms on demand as a cheap cross-check.
- **Command:** `AGENTS=moca JOB_LABEL=v<version> ./scripts/bench.sh run core -y --max-retries 1`.
- **Unit:** a cell's rate is solved / scored attempts (a no-verdict trial leaves the denominator,
  never scores 0); the score is the mean of the 12 per-cell rates.
- **Resolution statement:** at k = 3 on 12 cells the task-bootstrap 95 % CI half-width is roughly
  ±11 pts; `core` cannot resolve swings below ~20 pts. That is its declared limit — a flat core
  means "no regression detected at core-v1 resolution", not "no change".

## Decision rule (shared with the bench's `verdict()`)

- **better / worse:** CI excludes 0 **and** exact McNemar on majority flips has p < 0.10.
- **on par:** 95 % CI inside ±5 pts (δ = 0.05, pre-registered here).
- **undetermined:** anything else.
- **Secondary axes** (token ratio, median-time ratio): a difference needs a CI excluding 1.0 **and**
  ≥ 20 % separation; otherwise "no difference detected at this power". Cost is displayed, not scored.
- **Per-cell rule of thumb:** an anchor cell below 2/3 is a red flag, read it against the baseline.

## Regression gate (`scripts/regress.py`, thresholds fixed here)

Candidate = a finished `core` job for a moca release; baseline = `docs/moca-baseline.json`.

| level | rule (any → level) |
|---|---|
| **FAIL** (exit 1) | candidate job not a finished `core` run, or core list mismatch vs baseline; any anchor cell rate < 2/3 when the baseline is ≥ 2/3; any cell drops ≥ 2 of 3 attempts vs baseline; any new exception class > 10 % of trials; score drop CI upper ≤ 0 with McNemar p < 0.10; tokens/solved > 1.25× baseline; p90 agent time > 1.5× baseline |
| **WARN** (exit 0) | one-attempt slip on an anchor; score Δ in (−4, 0) pts with CI not excluding 0; tokens/solved or median time ratio 1.10–1.25× |
| **PASS** (exit 0) | none of the above — print "no regression detected at core-v1 resolution (~20 pts)" |
| **refusal** (exit 2) | baseline core list ≠ candidate's, or the baseline manifest is not comparable on repo/dataset/agents |

`--update-baseline` is explicit and commits a new `docs/moca-baseline.json` entry in the same PR as
the accepted release; it is never implicit.

## Outcome

**Accepted baseline: moca v0.9.5** (set 2026-12-20, `docs/moca-baseline.json`; core TB2 88.9 %, authored 100.0 %, overall 92.6 %).

**Candidates v0.9.6 and v0.9.7 — gated 2026-12-24** on pins commit `9a5c799`
(branch `chore/pin-latest-agents`), Harbor 0.25.0, Python 3.14.11, model
`opencode-go/deepseek-v4.1-flash`, `AGENTS=moca`, k=3; each candidate is one `core`
(36 trials) + one `authored` (18 trials) job, all four jobs rc=0, 108 trials total
(driver 21:10:11–23:13:03 EET, 2 h 03 m). **Both candidates FAIL; baseline unchanged.**

- **v0.9.6** — core `cab-core-v0.9.6-20261224-211012-666900`: 36/36 trials, 28
  solved, 7 zero, 1 no-verdict (`torch-tensor-parallelism` `VerifierTimeoutError`
  after 900 s; excluded from the denominator), $0.4087; authored
  `cab-authored-v0.9.6-20261224-220709-780916`: 18/18 solved, $0.0333.
  TB2 **80.6 %** (Δ −8.3 pts, CI [−25.0, +5.6], McNemar p = 0.500); authored
  **100.0 %**; overall **87.0 %** (Δ −5.6 pts, CI [−16.7, +3.7], p = 0.500).
  Findings: **FAIL** `dna-assembly` 2/3 → 0/3; **FAIL** `pytorch-model-cli`
  2/3 → 0/3; **WARN** tokens/solved 1.20× baseline; **WARN** overall Δ not
  significant → **gate FAIL (2 FAIL / 2 WARN)**.
- **v0.9.7** — core `cab-core-v0.9.7-20261224-221718-870768`: 36/36 trials, 31
  solved, 5 zero, 0 no-verdict, 0 exceptions, $0.4312; authored
  `cab-authored-v0.9.7-20261224-230300-984155`: 18/18 solved, $0.0360.
  TB2 **86.1 %** (Δ −2.8 pts, CI [−16.7, +11.1], McNemar p = 1.000); authored
  **100.0 %**; overall **90.7 %** (Δ −1.9 pts, CI [−11.1, +7.4], p = 1.000).
  Findings: **FAIL** `extract-elf` 3/3 → 1/3; **WARN** `overfull-hbox` 3/3 → 2/3;
  **WARN** TB2 Δ not significant; **WARN** tokens/solved 1.15× baseline; **WARN**
  overall Δ not significant → **gate FAIL (1 FAIL / 4 WARN)**.

Reported spend: $0.4420 (v0.9.6) + $0.4672 (v0.9.7) = $0.9092. Both rows are on
`site/history.html`; `docs/moca-baseline.json` was not modified.
