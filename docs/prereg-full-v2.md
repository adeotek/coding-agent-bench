# Pre-registration — full-v2 comparison instrument (2026-12-21)

Status: task list, arm configuration and decision rules frozen 2026-12-21. No full-v2 paid trial
has run. Once the first full-v2 trial starts, nothing above the `Outcome` section changes; a
change means a new version file (`docs/tb2-full-v3.txt`, `docs/prereg-full-v3.md`).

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
  as in `README.md` at run time (moca v0.9.5 baseline pin; `ZEN_EFFORT=low`, 250 cap, permissive
  modes, `MOCA_CODEMODE=off`).
- **Run shape (pre-registered before the first paid trial):** the 41 rendered cells are split into
  four contiguous shards per arm (`SHARD=k/4`, 11/11/11/8 cells) so the 96 GB host's free space can
  hold one shard's images; shards 3 and 4 keep the 21.5 GB `mteb-retrieve` and 14.7 GB
  `pytorch-model-recovery` images in separate jobs. Each arm's base round is therefore four
  single-agent jobs `cab-full-s<k>of4-full-v2-<arm>-<stamp>-<pid>` (each with
  `manifest.shard.parent_task_list_sha256` = the frozen task list), pooled per arm as
  `full-v2-<arm>=<s1>+<s2>+<s3>+<s4>` in `compare_arms.py`. This is run shape only: the task list,
  k, contract and decision rules above are unchanged.
- **Adaptive top-up:** after the base round, a cell is topped up to total k = 10 when **any** arm's
  cell rate is mixed (0 < rate < 1), or two arms sit on opposite sides of 0.5, or the cell had a
  no-verdict trial. Top-up attempts are pooled into the arm (`label=<arm>=<base>+<topup>`).
- **Unit:** score = mean of the per-cell pass rates over the scoreable cells; a no-verdict trial
  leaves its cell's denominator and never scores 0.

## Configuration (frozen 2026-12-21, before the first paid trial)

`full-v1` stays the frozen **stock** baseline. `full-v2` is the **parity** comparison: the four
arms share the contract below and every native difference is a declared residual. The user
approved the recommended contract on 2026-12-21 (plan:
`docs/plans/2026-12-21-agent-parity.md`); implementation is `scripts/render_config.py` plus the
adapter changes listed here.

- **Common contract**
  - model `opencode-go/deepseek-v4.1-flash` (`ZEN_MODEL`), same key path (`OPENCODE_API_KEY`), one
    Docker sandbox, each task's own verifier, base k = 3;
  - reasoning effort **low** (`ZEN_EFFORT=low`), pinned in every arm;
  - full permissions, no approval prompts: moca `--mode yolo`, OpenCode `--auto`, Hermes `--yolo`,
    Pi with no permission extension (OS permissions);
  - step/turn cap **250** (`MOCA_MAX_STEPS=250`) wherever the adapter exposes one;
  - all built-in code tools exposed; **no** optional packages/plugins/extensions, **no** MCP
    servers, **no** skills/AGENTS pack provisioned, `codemode` off on all arms;
  - web and MCP are **outside the parity claim** (native extras); skills are **outside the parity
    claim** (native catalogs are not normalized).
- **Per-arm rendering**
  - moca v0.9.5: `agents.moca:Moca`; `effort=low` writes `modelEffort`, `max_steps=250` writes
    `context.maxSteps`, `mode=yolo`, `codemode=off` (config.jsonc key omitted);
  - OpenCode 2.5.1: `agents.opencode_v2:OpenCodeV2`; `opencode_config` overlay
    `{"agent":{"build":{"reasoningEffort":"low","steps":250}}}` (deep-merged into
    `opencode.json`); `--thinking --auto --standalone --format=json`;
  - Pi 1.10.0: `agents.pi:Pi` (subclass of Harbor's Pi adapter); `default_tools` =
    `["read","bash","edit","write","grep","find","ls"]` written to `~/.pi/agent/settings.json`
    at install; `reasoning_effort=low` (`--thinking low`); `max_turns=250` (Harbor's max-turns
    extension); no packages, no `@gotgenes/pi-permission-system`;
  - Hermes Agent v1.0.7: `agents.hermes:Hermes`; `reasoning_effort=low` appended as
    `agent.reasoning_effort` in `/tmp/hermes/config.yaml`; `max_turns=250` via Harbor's existing
    `agent.max_turns`; `--yolo --provider custom:runtime`, no MCP/skills supplied.
- **Declared residuals (never claimed as equalized)**
  - system prompts and agent loops/compaction differ by product;
  - native skill catalogs differ (moca's 6 built-ins + seeded `rtk`/`graphify` when their CLIs
    exist; Hermes's bundled skill catalog; OpenCode/Pi none provisioned);
  - `web`/MCP availability differs (moca built-in `web`+lazy `mcp`; OpenCode/Hermes web tools;
    Pi no built-in web tool, no MCP configured anywhere);
  - cap semantics differ: moca `maxSteps` tool-batch budget, OpenCode `steps` agentic iterations
    with a forced text-only response, Pi `max_turns` completed model turns via an extension that
    appends a budget sentence to its system prompt, Hermes `max_turns` tool-calling iterations;
  - native extras (e.g. Hermes memory/delegation, OpenCode subagent/LSP paths) remain as shipped;
  - stock `full-v1` results are reported separately and are not pooled with full-v2.
- **Pre-run verification:** `make test`; `make dry-run ARGS=full` (validates Harbor kwargs/imports/
  credentials, 492 trials configured, zero spend). A runtime audit of each arm's effective tool
  list/effort/cap/skills surface is required with the first paid trial.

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

**Base round complete 2026-12-22 19:35:35 EET** (start 2026-12-21 13:04:55 EET, 30 h 30 m
wall; driver rc=0). 16 jobs (4 shards × 4 arms), **492/492 trials**, **0 no-verdict**
trials; Harbor 0.25.0, repo `b50f7f7c` (all later shard manifests record `dirty=true`
only because `bench.sh` regenerated `site/` after each job; the bench path was
unchanged). Full write-up: [`bench-2026-12-22-full-v2.md`](bench-2026-12-22-full-v2.md).

Base-round score on the 39 scoreable cells (mean of per-cell pass rates; 95 %
task-bootstrap CI):

| arm | solved | score | 95 % CI | exceptions |
|---|---:|---:|---|---|
| moca v0.9.5 (codemode off) | 91/117 | 77.8 % | 66.7–87.2 % | AgentTimeoutError ×6 |
| OpenCode 2.5.1 | 97/117 | 82.9 % | 73.5–90.6 % | AgentTimeoutError ×5, NonZeroAgentExitCodeError ×4 |
| Pi 1.10.0 | 86/117 | 73.5 % | 61.5–83.8 % | AgentTimeoutError ×1, NonZeroAgentExitCodeError ×3 |
| Hermes v1.0.7 | 90/117 | 76.9 % | 65.0–88.0 % | AgentTimeoutError ×6 |

**Correctness verdicts (base round):** all pairwise comparisons are **undetermined
(underpowered)** — no 95 % task-bootstrap CI excludes 0 and no exact McNemar p is
< 0.10. moca − OpenCode = −5.1 pts (CI −13.7…+3.4, p=0.688); moca − Pi = +4.3 pts
(CI −4.3…+12.8, p=0.688); moca − Hermes = +0.9 pts (CI −7.7…+10.3, p=0.688).
Secondary axes that clear the pre-registered bar: Hermes slower than moca (1.28×,
CI 1.01–1.62) and Pi (1.28×, CI 1.02–1.78); OpenCode/moca output-token ratio 0.24×
(CI 0.19–0.29) and Hermes/moca 0.61× (CI 0.45–0.79). Cost reported only for moca
($2.3929, $0.0263/solved) and Pi ($2.0413, $0.0237/solved); OpenCode and Hermes
reported no cost. No lost jobs and no deviations from the frozen task list, arm
configuration or shard shape were recorded.

**Top-up (not yet launched):** the pre-registered adaptive rule selects **22 of the 39
scoreable cells** — 21 with a mixed arm rate plus `pytorch-model-recovery` (Pi 0/3,
other three arms 3/3) — written to [`topup-full-v2.txt`](topup-full-v2.txt). Planned as
7 extra attempts per selected cell per arm (base k=3 → total k=10; 154 trials/arm,
616 total), four shards per arm (6/6/6/4 cells; `mteb-retrieve` and
`pytorch-model-recovery` in separate shards). The 16 arm/shard configs rendered and
dry-run-validated (Harbor: `Dry run OK — 154 trial(s); nothing was run`), but **no
top-up job has started**. Final full-v2 correctness outcome remains pending these
attempts; if no pair separates after top-up, the final reading is "no difference
detected at this power".
