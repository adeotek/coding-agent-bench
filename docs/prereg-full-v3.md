# Pre-registration — full-v3 comparison instrument (2026-12-27)

Status: **task list, arm configuration, statistics and decision rules FROZEN 2026-12-27**
(before the first paid trial). Once the first full-v3 trial starts, nothing above the `Outcome`
section changes; a change means a new version file (`docs/tb2-full-v4.txt`,
`docs/prereg-full-v4.md`). Scores are Terminal-Bench 2.0 only — the authored arm was dropped
2026-12-26 (D13).

## Purpose

Goal 2 of the bench: a powered instrument that says whether **moca** is **better, worse, or on
par** with OpenCode, Pi and Hermes on Terminal-Bench 2.0 — correctness primary; tokens, time and
reliability secondary. `full-v3` replaces `full-v2` as the comparison set (release that claims a
material change, or quarterly), with two changes: a **de-saturated task list** and **higher-power
paired statistics**. `full-v1` (stock) and `full-v2` results stay published as frozen history;
they are not rewritten by full-v3 and are not pooled with it.

## Instrument

- **Task list:** `docs/tb2-full-v3.txt`, frozen 2026-12-27, **28 cells → 28 scoreable** (no
  watch-list or task-side cell in the list). Composition from the full-v2 pooled reading
  (`docs/bench-2026-12-22-full-v2.md`, 32 jobs in `results/jobs/`): of full-v2's 39 scoreable
  cells, 17 were 100 % on all four arms (saturated) and 22 carried cross-arm spread ≥ 0.10
  (discriminating). full-v3 keeps **all 22 discriminating cells** plus **6 saturated anchors**
  (one per category: `fix-git`, `mailman`, `password-recovery`, `multi-source-data-merger`,
  `custom-memory-heap-crash`, `bn-fit-modify`) and drops the other **11 saturated cells**
  (they cannot move a pairwise verdict). Signal density 22/28 = 79 % vs 22/39 = 56 % in full-v2.
  No new cells are added: the replacement pool outside full-v2 is thin — 37 measurable cells
  remain in `docs/tb2-all.txt`, 35 screened out in the 2026-12-20 2-arm screen (moca + OpenCode,
  k=3; mostly 0 %/100 % both) and 2 unscreened (`cancel-async-tasks`, `merge-diff-arc-agi-task`);
  a 4-arm screen of that pool (to catch Pi/Hermes-only gaps) is an option for a future v4, not
  part of this freeze. File sha256 `a1d36bbdb3c2f5d91b903f41f162494d90c0d0e240f5d9bc34a7fffe9ba92aa9`;
  sorted-list sha256 `964940e4c270e6f3d045ab4cbd367e38947deb1081876fbb8c6b037ab4ffe7f7`.
- **Attempts:** base k = 3 per cell per arm; adaptive top-up to total k = 10 (§Adaptive top-up).
- **Arms:** the four agents — moca, OpenCode, Pi, Hermes Agent — all on
  `opencode-go/deepseek-v4.1-flash`, one Docker sandbox, each task's own verifier; versions pinned
  as in `README.md` at run time (**moca v0.9.8**, **OpenCode 2.6.7**, **Pi 1.11.0**,
  **Hermes Agent v1.1.0**), `ZEN_EFFORT=low`, 250 cap, permissive modes, no optional
  packages/plugins/MCP/skills.
- **Web policy (changed vs full-v2):** `WEB_POLICY=disabled` is the default and now reaches
  **all four arms**: OpenCode/Hermes via Harbor's `disable_web_search` (permission denies /
  `agent.disabled_toolsets`), **moca v0.9.8 via `disable_web_search` → `"web": {"enabled": false}`
  in config.jsonc** (D14, `docs/decision-2026-12-27-web-parity-complete.md`), Pi has no native
  web tool. full-v2's moca-residual (live web) is gone. Detection stays as defense in depth:
  `scripts/audit_contamination.py` on every job.
- **Run shape:** the 28 rendered cells are split into four contiguous shards of 7 cells
  (`SHARD=k/4`), executed **interleaved across arms** (`INTERLEAVE_ARMS=1`): shard 1 across all
  four arms (rotating arm order `moca,opencode,pi,hermes` → `opencode,pi,hermes,moca` →
  `pi,hermes,moca,opencode` → `hermes,moca,opencode,pi`), prune images, then shard 2 across all
  four arms, etc. Same total wall time and image-prune cadence as a per-arm sweep, but every
  shard compares all four arms within the same window (removes a multi-day arm-order confound:
  gateway latency, rate limits, silent model changes). Jobs are
  `cab-full-s<k>of4-full-v3-<arm>-<stamp>-<pid>` (each with
  `manifest.shard.parent_task_list_sha256` = the frozen task list), pooled per arm as
  `full-v3-<arm>=<s1>+<s2>+<s3>+<s4>` in `compare_arms.py`. The heavy images
  (`pytorch-model-recovery`, `mteb-retrieve`, `torch-pipeline-parallelism`) land in different
  shards. Base round: 28 × 3 × 4 = **336 trials**. Run shape only — the task list, k, contract
  and decision rules are unchanged.
- **Adaptive top-up (priority-ranked, changed vs full-v2):** after the base round, a cell is
  **eligible** when any arm's cell rate is mixed (0 < rate < 1), or two arms sit on opposite
  sides of 0.5, or the cell had a no-verdict trial (no-verdict cells are always topped up). If
  more than **12** cells are eligible (budget cap, pre-registered), rank by
  `priority = cross-arm spread + Σ_arms p(1−p)` on the base pooled rates and top up the top 12;
  top-up attempts are 7 per cell per arm (k = 3 → 10), pooled into the arm
  (`label=<arm>=<base>+<topup>`). Tool: `scripts/topup_cells.py --max-cells 12`. Top-up leg
  ≤ 12 × 7 × 4 = **336 trials**.
- **Unit:** score = mean of the per-cell pass rates over the scoreable cells; a no-verdict trial
  leaves its cell's denominator and never scores 0. Task-side cells are excluded from every
  score. Contamination: any trial flagged by `audit_contamination.py` is excluded from the pool
  and reported; > 2 % of trials flagged ⇒ the round is flagged for review before any verdict is
  read.

## Configuration (frozen 2026-12-27, before the first paid trial)

- **Common contract** — unchanged from full-v2 (`docs/prereg-full-v2.md`): model
  `opencode-go/deepseek-v4.1-flash` (`ZEN_MODEL`), same key path (`OPENCODE_API_KEY`), one
  Docker sandbox, each task's own verifier, base k = 3; `ZEN_EFFORT=low` pinned in every arm;
  full permissions, no approval prompts; step/turn cap 250 (`MOCA_MAX_STEPS=250`) wherever the
  adapter exposes one; all built-in code tools exposed; no optional packages/plugins/extensions,
  no MCP servers, no skills/AGENTS pack provisioned; `codemode` off on all arms.
- **Web policy** — `WEB_POLICY=disabled` on all four arms (above).
- **Per-arm rendering** — as full-v2, at the current pins: moca v0.9.8 (`agents.moca:Moca`;
  `effort=low` → `modelEffort`, `max_steps=250` → `context.maxSteps`, `mode=yolo`,
  `disable_web_search=true` → `web.enabled=false`); OpenCode 2.6.7 (`agents.opencode_v2:OpenCodeV2`;
  `opencode_config` overlay `{"agent":{"build":{"reasoningEffort":"low","steps":250}}}`,
  `disable_web_search=true` → permission denies); Pi 1.11.0 (`agents.pi:Pi`; `default_tools` = the
  seven built-ins, `reasoning_effort=low`, `max_turns=250`); Hermes v1.1.0 (`agents.hermes:Hermes`;
  `reasoning_effort=low`, `max_turns=250`, `disable_web_search=true` →
  `agent.disabled_toolsets: [web, browser]`).
- **Declared residuals (never claimed as equalized):** system prompts and agent loops/compaction
  differ by product; native skill catalogs differ; cap semantics differ (moca tool-batch budget,
  OpenCode `steps`, Pi `max_turns` extension, Hermes `max_turns` tool-calling iterations); native
  extras (Hermes memory/delegation, OpenCode subagent/LSP paths) remain as shipped. `web` is no
  longer a residual at the current pins.
- **Pre-run verification:** `make test`; `make dry-run ARGS=full` (validates Harbor
  kwargs/imports/credentials, 336 trials configured, zero spend); runtime audit of each arm's
  effective tool list/effort/cap surface with the first paid trial.

## Statistics and decision rule (`verdict()` v2, shared with the site)

- **Primary test (changed vs full-v2):** **paired sign-flip permutation test on the per-cell
  rate differences** `r_B(t) − r_A(t)` (Monte-Carlo, 20,000 sign-flip resamples, deterministic
  seed 20261217; statistic = |mean task difference|). At k = 10 continuous per-cell differences
  preserve full resolution that the binary majority-flip rule threw away.
- **better / worse:** 95 % task-bootstrap CI (paired per cell, 2000 resamples, seed 20261217)
  excludes 0 **and** the permutation test has p < 0.10.
- **on par:** 95 % CI inside ±5 pts (δ = 0.05).
- **undetermined:** anything else — report as "no difference detected at this power", never as a
  tie or a ranking.
- **Secondary diagnostics (not verdict inputs):** exact McNemar on majority-flip cells (kept so
  full-v1/full-v2 stay comparable); hierarchical two-level bootstrap (tasks, then attempts within
  each task; 2000 resamples) for the Δ CI as a sensitivity check.
- **Secondary axes** (tokens ratio, median-time ratio): a difference needs a CI excluding 1.0
  **and** ≥ 20 % separation. Cost is displayed, not scored.
- **Never loosen δ after seeing the data.** If the instrument cannot resolve ±5 pts, the honest
  verdict is `undetermined`.
- **Site (v2):** when the baseline comparison's correctness verdict is `undetermined`, the
  100-point composite is shown greyed with an explicit "correctness undetermined" badge and the
  axis badges (Correctness / Speed / Token efficiency / Reliability) carry the reading; a
  reliability strip (timeouts, exception trials, mixed/flaky cells) sits beside the score table.

## Pooling and reporting

- Per-arm pooling: base job plus its top-up job (`+` in `compare_arms.py`), single agent, single
  version, single model.
- Reports: correctness table with CI + pairwise Δ / CI / permutation p / McNemar (secondary);
  speed table; tokens and cost table; per-cell matrix; four charts; contamination audit per job.
  Task-side cells excluded from every score and never a failure.
- Any deviation (lost job, no-verdict pool, top-up, configuration residual) is recorded with the
  results. `full-v1` (stock) and `full-v2` results stay published separately and are never pooled
  with full-v3.

## Budget

Cap: 336 base + ≤ 336 top-up = **≤ 672 trials**; estimated spend ceiling **≈ $15** (full-v2
reported ≈ $11 for moca + Pi over 1,108 trials; OpenCode/Hermes do not report cost). The paid
round starts only after explicit spend approval; nothing in this prereg authorises the spend.

## Outcome

**Complete (2026-12-28/29).** List, configuration, statistics and rules frozen 2026-12-27;
base leg 16 jobs interleaved (336 trials, 20 h 44 m) + priority top-up on the 12 selected
cells ([`topup-full-v3.txt`](topup-full-v3.txt), 4 jobs, 336 trials, 24 h 22 m); 672 raw
trials, 661 with a verifier verdict, 0 contaminated. Final pooled (12 cells at k=10, 16 at
k=3): moca 64.4 % (52.3–76.6), OpenCode 68.5 % (57.6–79.3), Pi 63.7 % (51.3–76.5), Hermes
63.8 % (51.0–77.3); all six pairwise correctness verdicts **undetermined** (CI includes 0
and permutation p ≥ 0.296). Recorded deviations: one aborted first launch (removed before
trials counted), 11 no-verdict trials (Pi 10 — 9 npm-registry install failures at
19:54–19:56 EET 2026-12-29 + 1 verifier timeout; OpenCode 1 verifier timeout), top-up run
per arm. Write-up: [`bench-2026-12-29-full-v3.md`](bench-2026-12-29-full-v3.md).
