# Pre-registration — full-v2 comparison instrument (2026-12-21)

Status: **task list frozen; arm configuration is not yet frozen** (see Configuration below). No
full-v2 paid trial may start until the Configuration section is filled in and committed. Once the
first full-v2 trial starts, nothing above the `Outcome` section changes; a change means a new
version file (`docs/tb2-full-v3.txt`, `docs/prereg-full-v3.md`).

## Purpose

Goal 2 of the bench: a powered instrument that says whether **moca** is **better, worse, or on par**
with OpenCode, Pi and Hermes — per axis (correctness primary; tokens and time secondary).
`full-v2` replaces `full-v1` as the milestone comparison set (release that claims a material change,
or quarterly), adding power to the cells that can actually rank the agents. `full-v1` results stay
published as the frozen stock-config baseline; they are not rewritten by full-v2.

## Instrument

- **Task list:** `docs/tb2-full-v2.txt`, frozen 2026-12-21 — `full-v1` (28 names, 27 rendered) plus
  the **14 candidate cells** of the 2026-12-20 screen (`docs/screen-2026-12-20.md`): moca v0.9.5 and
  OpenCode 2.5.1, k=3, kept when either arm's per-cell rate was in 0.2–0.8 or the spread was ≥ 1/3,
  never watch-list/task-side. Source: 42 names; `build-cython-ext` dropped by `docs/tb2-watch.txt`
  → **41 rendered cells**; `docs/task-side.json` excludes `configure-git-webserver`,
  `filter-js-from-html` (and the watch cell) → **39 scoreable cells** (25 carried from full-v1 + 14
  candidates). File sha256 `6408ccb470e96dea1b24aead1f0c67fe48d646d24cf258b79532c7c2f1cd45e0`;
  source-list sha256 `32958eced0e4d45a39badac7fdd923b5f9f4f93cb92c86d1d1e5acdb413d4b5c`;
  rendered-list sha256 `75bc9e9742eee7e8bc96d9450b5a1737a5318c4e77a1edbf5e019210883e0bbc`;
  scoreable-list sha256 `442373c94757977b41bfae47346fc006090219d98544db6816fdcf819995c455`.
- **Attempts:** base k = 3 per cell per arm. Top-up rule as in full-v1 (§Adaptive top-up).
- **Arms:** the four agents — moca (codemode off), OpenCode, Pi, Hermes Agent — all on
  `opencode-go/deepseek-v4.1-flash`, one Docker sandbox, each task's own verifier; versions pinned
  as in `README.md` at run time (moca v0.9.5 baseline pin).
- **Adaptive top-up:** after the base round, a cell is topped up to total k = 10 when **any** arm's
  cell rate is mixed (0 < rate < 1), or two arms sit on opposite sides of 0.5, or the cell had a
  no-verdict trial. Top-up attempts are pooled into the arm (`label=<arm>=<base>+<topup>`).
- **Unit:** score = mean of the per-cell pass rates over the scoreable cells; a no-verdict trial
  leaves its cell's denominator and never scores 0.

## Configuration (to be frozen before the first paid trial)

The 2026-12-20 screen measured **stock** configurations. `full-v1` remains the stock-config
baseline. For `full-v2`, the user directed **feature parity** across the four arms (moca baseline
features/constraints), after a feature comparison. The parity contract — per-arm tool surface,
skills/instruction surface, permissions, effort, step/turn budget, and any declared residuals —
must be written into this section (with exact env/kwargs/files and a runtime audit) and committed
before any full-v2 trial is launched. Until then, this document freezes only the task list, the
decision rule and the reporting rules.

## Decision rule (shared with the bench's `verdict()`)

- **better / worse:** 95 % task-bootstrap CI (paired per cell, 2000 resamples, seed 20261217)
  excludes 0 **and** exact McNemar on majority-flip cells has p < 0.10.
- **on par:** 95 % CI inside ±5 pts (δ = 0.05, pre-registered).
- **undetermined:** anything else — report as "no difference detected at this power", never as a tie
  or a ranking.
- **Secondary axes** (tokens ratio, median-time ratio): a difference needs a CI excluding 1.0 **and**
  ≥ 20 % separation. Cost is displayed, not scored.
- **Never loosen δ after seeing the data.** If 39 cells cannot reach ±5 pts, the honest verdict is
  `undetermined`.

## Pooling and reporting

- Per-arm pooling: the base job plus its top-up job (`+` in `compare_arms.py`), single agent,
  single version, single model.
- Reports: correctness table with CI + pairwise Δ/CI/discordant/McNemar; speed table (median, mean,
  p90, agent-minutes/solved); tokens and cost table (input incl. cache, cache, output,
  tokens/solved, output/solved, $/solved); per-cell matrix; four charts. Task-side cells excluded
  from every score and never a failure.
- Any deviation from the above (a lost job, a no-verdict pool, a top-up, a configuration residual)
  is recorded with the results.
- Stock `full-v1` results are reported separately as the frozen out-of-the-box baseline; full-v2
  results are the parity comparison. They are not pooled.

## Outcome

_(to be appended after the first full-v2 run)_
