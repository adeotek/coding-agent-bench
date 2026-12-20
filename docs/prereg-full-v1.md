# Pre-registration — full-v1 comparison instrument (2026-12-19)

Status: pre-registered before the first `full-v1` paid trial. Once a full run starts, nothing above
the `Outcome` section changes; a change means a new version file (`docs/tb2-full-v2.txt`,
`docs/prereg-full-v2.md`).

## Purpose

Goal 2 of the bench: a powered instrument that says whether **moca** is **better, worse, or on par**
with OpenCode, Pi and Hermes — per axis (correctness primary; tokens and time secondary).
`full` is a milestone run (a release that claims a material change, or a quarterly check), not a
per-release run.

## Instrument

- **Task list:** `docs/tb2-full-v1.txt`, frozen 2026-12-19 — content-identical to
  `docs/tb2-comparison-27.txt` (the 2026-12-17 round's list): 28 names; `build-cython-ext` is
  dropped by `docs/tb2-watch.txt` at render → 27 rendered cells; `docs/task-side.json` excludes
  `configure-git-webserver` and `filter-js-from-html` → **25 scoreable cells**.
  File sha256 `d298c769…3573`; rendered-list sha256 `2316a497…1dbd`.
- **Attempts:** base k = 3 per cell per arm.
- **Arms** (one Harbor job per arm, then pooled): moca `v0.9.2` codemode **off** (baseline),
  moca codemode **on**, **OpenCode** 2.5.1, **Pi** 1.10.0, **Hermes Agent** v1.0.7 — all on
  `opencode-go/deepseek-v4.1-flash`, one Docker sandbox, each task's own verifier.
- **Adaptive top-up:** after the base round, a cell is topped up to total k = 10 when **any** arm's
  cell rate is mixed (0 < rate < 1), or two arms sit on opposite sides of 0.5, or the cell had a
  no-verdict trial. Top-up attempts are pooled into the arm (`label=<arm>=<base>+<topup>`).
- **Unit:** score = mean of the per-cell pass rates over the scoreable cells; a no-verdict trial
  leaves its cell's denominator and never scores 0.

## Decision rule (shared with the bench's `verdict()`)

- **better / worse:** 95 % task-bootstrap CI (paired per cell, 2000 resamples, seed 20261217)
  excludes 0 **and** exact McNemar on majority-flip cells has p < 0.10.
- **on par:** 95 % CI inside ±5 pts (δ = 0.05, pre-registered).
- **undetermined:** anything else — report as "no difference detected at this power", never as a tie
  or a ranking.
- **Secondary axes** (tokens ratio, median-time ratio): a difference needs a CI excluding 1.0 **and**
  ≥ 20 % separation. Cost is displayed, not scored.
- **Never loosen δ after seeing the data.** If 25 cells cannot reach ±5 pts, the honest verdict is
  `undetermined`.

## Pooling and reporting

- Per-arm pooling: the base job plus its top-up job (`+` in `compare_arms.py`), single agent,
  single version, single model.
- Reports: correctness table with CI + pairwise Δ/CI/discordant/McNemar; speed table (median, mean,
  p90, agent-minutes/solved); tokens and cost table (input incl. cache, cache, output,
  tokens/solved, output/solved, $/solved); per-cell matrix; four charts. Task-side cells excluded
  from every score and never a failure.
- All arms receive the same model, task set, sandbox and permissive modes (`moca --mode yolo`,
  OpenCode `--auto`, Pi headless, Hermes `--yolo`).
- Any deviation from the above (a lost job, a no-verdict pool, a top-up) is recorded with the
  results.

## Outcome

_(to be appended after the first `full-v1` run)_
