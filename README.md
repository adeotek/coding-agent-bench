# coding-agent-bench

Compare coding agents — **[moca](https://github.com/adeotek/moca)**, **OpenCode**, **Pi**, and **Hermes Agent** — on the same tasks, using [**Terminal-Bench 2.0**](https://www.tbench.ai/) through [**Harbor**](https://github.com/harbor-framework/harbor), the evaluation framework from the Terminal-Bench team.

Harbor runs every trial in a Docker container: it installs the agent CLI *inside* the task environment, hands it the task instruction, and scores the result with the task's own verifier. All four agents therefore run under identical task conditions, and the scores are comparable to the public Terminal-Bench leaderboard. Two sized instruments track the work — **core** (14 frozen Terminal-Bench cells, a moca release gate and version history) and **full** (the four-arm comparison). Scores are Terminal-Bench-only: the authored arm was dropped on 2026-12-26 (see [Local authored cells](#local-authored-cells-not-a-bench-instrument)).

**Live results: [adeotek.github.io/coding-agent-bench](https://adeotek.github.io/coding-agent-bench/)** — the summary, one page per run, the overall comparison and moca's History page, rebuilt on every run.

- **moca, OpenCode, Pi, Hermes Agent** run the same model (`opencode-go/deepseek-v4.1-flash` by default) through the OpenCode zen key — one variable, `OPENCODE_API_KEY`, for all four. Hermes has no built-in `opencode-go` route, so its arm pins the gateway explicitly (`base_url` = `https://opencode.ai/zen/go/v1`, OpenAI chat-completions format, key read as `OPENCODE_API_KEY`).
- Everything is pinned and re-runnable: Harbor version, each agent release, dataset version, and the rendered job config are all recorded.
- The comparison is published as a static site built from `site/` on [GitHub Pages](https://adeotek.github.io/coding-agent-bench/): a summary, one page per run, and an overall comparison across all runs. `scripts/bench.sh run` regenerates it after every run; `make site` does it by hand.
- Older material (the Claude Code era, the Ollama arm, superseded rounds and pre-registrations, one-off tooling) is kept under [`archive/`](archive/README.md) — not active, kept for provenance.

## Layout

```
agents/moca.py          Harbor integration (BaseInstalledAgent) for moca
agents/opencode_v2.py   Harbor integration for OpenCode v2 (@opencode/cli), output+reasoning token normalization
agents/hermes.py        Harbor Hermes adapter subclass (install fix, timeout session mirror, token accounting)
scripts/bench.sh        main entry point (setup | doctor | probe | dry-run | run | view | prune)
scripts/render_config.py renders the effective Harbor JobConfig JSON per profile
scripts/bench_report.py re-derives the report tables from results/jobs (runs|summary|matrix|steps|compare|json)
scripts/compare_arms.py paired multi-arm comparison from results/jobs: tables + SVG charts (make arms)
scripts/regress.py      core-v2 two-stage release gate against docs/moca-baseline.json (schema 3, TB2-only)
scripts/topup_cells.py  adaptive top-up selector for a full base job or pooled shards (second leg to k=10; --max-cells N priority budget)
scripts/screen_cells.py candidate cells from a screen job (band/spread; watch/task-side excluded)
scripts/build_site.py   builds the static site in site/ from results/jobs (make site; run after every run)
scripts/probe-auth.sh   live 1-token credential probes (local binaries, scratch state)
scripts/model_capabilities.py  pre-flight vision-capability parity check used by `make doctor` (non-fatal)
test/                   unit tests for the moca run line, the report parsers, the gate, the tools and the site builder (make test)
site/                   the published static site (index, overall, history, runs, runs/<job>) — built, never hand-edited
.github/workflows/pages.yml  deploys site/ to GitHub Pages on push to main
docs/tb2-all.txt             the 89 terminal-bench 2.0 task names (audit input)
docs/tb2-measurable.txt      the 78 cells whose oracle passes here (derived; make runlist)
docs/tb2-watch.txt           the 11 cells that are not healthy (derived; make runlist)
docs/tb2-subset-24.txt       the comparison set: the fixed 12 + 12 cells moca cannot pass cheaply
docs/tb2-comparison-27.txt   the 27-cell set of the 2026-12-17 round (subset-24 + 4 never-run cells)
docs/tb2-core-v1.txt         core-v1 frozen instrument: 12 cells (5 anchors + 7 signal), frozen 2026-12-19 (history)
docs/tb2-core-v2.txt         core-v2 frozen instrument: 14 cells (6 anchors + 8 signals), frozen 2026-12-25; replaces extract-elf, roles drive the two-stage gate
docs/tb2-full-v1.txt         full-v1 frozen instrument: content-identical to tb2-comparison-27 (stock baseline)
docs/tb2-full-v2.txt         full-v2 frozen history: full-v1 + 14 screened candidate cells (41 rendered → 39 scoreable)
docs/tb2-full-v3.txt         full-v3 frozen instrument: 22 full-v2 discriminators + 6 anchors (28 cells; 79 % signal-dense)
docs/prereg-full-v3.md       pre-registration of full-v3: list, interleaved execution, priority top-up, verdict v2 stats
docs/topup-full-v2.txt        full-v2 adaptive top-up cells selected from the base round (22 cells; executed 2026-12-22/24)
docs/topup-full-v3.txt        full-v3 priority-ranked top-up cells selected from the base round (12 cells; executed 2026-12-28/29)
docs/screen-2026-12-20.md    generated 51-cell screen report (moca + opencode, k=3) behind full-v2
docs/prereg-core-v1.md       pre-registration of core-v1 and the release-regression thresholds
docs/prereg-core-v2.md       pre-registration of core-v2 (frozen 2026-12-25): cell roles, two-stage gate, web policy, k=6 baseline
docs/prereg-full-v1.md       pre-registration of full-v1 (arms, top-up rule, delta = 5 pts)
docs/prereg-full-v2.md       pre-registration of full-v2 (task list + parity arm configuration, frozen 2026-12-21)
docs/authored-v1.txt         authored-v1 Go/.NET suite (history): 6 cells, frozen 2026-12-19; the authored arm was dropped 2026-12-26
docs/prereg-authored-v1.md   pre-registration of authored-v1 (history)
docs/authored-v2.txt         authored-v2 Go/.NET suite (SHELVED 2026-12-26): 6 v1 anchors + 7 hardened cells; never frozen
docs/prereg-authored-v2.md   pre-registration (SHELVED) of authored-v2: cells, screens, decision record
docs/authored-tasks.json     provenance + audit records for the local authored cells (failure class only)
docs/moca-baseline.json      accepted moca release baseline for the regression gate (schema 3, TB2-only, k=6)
docs/tb2-screen-candidates.txt the 51 measurable cells outside the 27-cell set (screen input)
docs/tb2-meta.json           task category + difficulty per cell (from each task's task.toml; powers the site's per-category score split)
docs/task-side.json          cells with a demonstrated verifier defect — excluded from every score
docs/task-notes.json         cells with a non-defect note (ambiguous prompt / known noise) — a curation aid, nothing is excluded automatically
docs/task-repairs.json       evidence for the repaired cells under tasks/repairs
docs/bench-2026-12-22-full-v2.md  full-v2 parity round write-up: base leg + adaptive top-up, final pooled outcome (2026-12-21/24)
docs/bench-2026-12-29-full-v3.md  full-v3 four-arm round write-up: interleaved base leg + priority top-up, final pooled outcome (2026-12-28/29)
archive/                superseded docs, scripts and the pre-round notes (see archive/README.md)
Makefile                thin wrappers around bench.sh (make help)
results/                job results + rendered configs (gitignored; results/archive/ holds the slimmed old rounds)
.env                    your credentials + run knobs (gitignored)
```

Two integrations are custom because the upstream packages moved ahead of Harbor 0.25.0:
`agents/moca.py` (moca is not pre-integrated) and `agents/opencode_v2.py` (Harbor's
built-in `opencode` agent drives v1: the v2 npm package is `@opencode/cli`, not
`opencode-ai`, and v2 moved `--model` onto `run` — the subclass overrides install and
the run command, everything else is inherited). A third fixes the built-in Hermes
adapter's install and metrics on real releases: `agents/hermes.py` installs with
`--hermes-home /tmp/hermes` (upstream installed to `~/.hermes` while `run()` uses
`/tmp/hermes` — a CLI under that root exits "no dependency environment is committed")
and checks `hermes --version` (not `hermes version`, not a CLI subcommand), splits the
`opencode-go/` model alias for the custom provider (the gateway wants the bare model
id), and reads Hermes' token totals from the session record (the v1.0.x–v1.1.0 export
has no per-message `usage`). The agent name stays `hermes`.

**Metric-accounting contract (all four arms):** `n_output_tokens` = every billed
completion token, **including reasoning**; `n_input_tokens` = prompt tokens including
cache read + cache write; `n_cache_tokens` = cache read. moca, Pi and Hermes already
report that way; OpenCode v2 reports `tokens.output` (visible only) and
`tokens.reasoning` separately, so `agents/opencode_v2.py` overlays the wire totals into
`n_output_tokens` / `final_metrics` and keeps the breakdown in `final_metrics.extra`
(`reasoning_tokens`, `visible_output_tokens`, `cache_write_tokens`). The Hermes run line
also wraps `hermes chat` with a live session mirror (bare `hermes sessions export` +
`state.db` snapshot every 10 s) and a `populate_context_post_run` fallback, because
Harbor cancels the agent phase on `AgentTimeoutError` before upstream's post-exit export
runs — without it every timed-out Hermes trial reported 0 tokens. Jobs recorded before
these fixes keep their old numbers; `compare_arms.py`, `bench_report.py steps` and the
site flag those rows (`n_output_tokens < reasoning_tokens`, or 0-token timeouts)
instead of presenting them as comparable.

## Prerequisites

- **Docker** — daemon running, your user in the `docker` group. Terminal-Bench images are GBs: keep **≥15–20 GB free on the Docker root** (`make doctor` reports it).
- **uv** — https://docs.astral.sh/uv/ (used to install Harbor as a tool).
- **python3 ≥ 3.11** (stdlib only; used by the config renderer).
- **Credentials** (see next section).

## Credentials

Put them in `.env` (`cp .env.example .env`; it is gitignored):

| Agent(s) | Variable | Where to get it |
|---|---|---|
| moca, OpenCode, Pi, Hermes | `OPENCODE_API_KEY` | your OpenCode zen key (same key as `~/projects/moca/.env`), used for the `opencode-go` tier |

How credentials reach the containers:

- **moca** — the adapter writes a minimal `~/.config/moca/config.jsonc` that references the key as `env:OPENCODE_API_KEY` (the key is never written to disk). The value is delivered in Harbor's agent phase via `--ae OPENCODE_API_KEY=…`, which `bench.sh` adds automatically.
- **OpenCode / Pi** — same mechanism, same variable: the provider-dependent agents get the credential for the model selected with `-m`.
- **Hermes** — the Hermes arm is a thin subclass of Harbor's built-in `hermes` adapter (`agents/hermes.py`). The adapter resolves the key from `OPENCODE_API_KEY` (`model_api_key_name`) and writes it into the container as `OPENAI_API_KEY` for the custom provider profile it points at `https://opencode.ai/zen/go/v1` (OpenAI chat-completions format). Hermes detects the opencode.ai host and sends the `x-opencode-session` header the go tier requires.

One name, deliberately: `OPENCODE_API_KEY` is moca's own built-in default for the `opencode-go` provider, so all four agents read the same variable. The old `OPENCODE_GO_KEY` name is still accepted by `bench.sh` with a deprecation warning (rename it in `.env`).

(Note: `--ae` values appear transiently in the local process's argv. The `.env` file itself is never handed to Harbor, and keys are never written into the rendered config.)

## Setup (one time)

```bash
cd ~/projects/coding-agent-bench
make setup          # installs Harbor (pinned 0.25.0) and checks Docker
cp .env.example .env  # then edit .env and fill in the credentials
make doctor         # docker + harbor + moca adapter import + credential presence
make test           # harness unit test: the moca run line + session mirror (no spend)
```

Optional but recommended — one live request per agent (~cents) proving the exact credential flow:

```bash
make probe          # or: make doctor ARGS=--probe
```

## Running

### 1. Smoke (first time; a few minutes, ~cents)

```bash
make smoke          # hello-world task, all agents — full pipeline test
make smoke AGENTS=moca,opencode   # limit the agents (AGENTS is a .env knob / env var)
```

This pulls a small task image, installs each agent CLI inside the container, runs one trivial task, and verifies it. If this passes, the machinery works.

### 2. Two instruments — core and full (plus all)

Two frozen Terminal-Bench lists drive the sized instruments (`docs/prereg-core-v2.md`, `docs/prereg-full-v2.md`):

| profile | list | cells | what it is for |
|---|---|---|---|
| `core` | `docs/tb2-core-v2.txt` | 14 (6 anchors + 8 signals) | moca release gate + version timeline (`AGENTS=moca`, ~1.6 h, ~$0.50 at k=3) |
| `full` | `docs/tb2-full-v3.txt` | 28 (22 discriminators + 6 anchors) | four-arm comparison milestone (all arms) |
| `all` | Terminal-Bench 2.0 | 89 | screening / audits (expensive: hours, GBs of images) |
| `subset` | Terminal-Bench 2.0 | `N_TASKS` (20) | legacy fixed-size subset |
| `audit` | `TASK_FILE` | — | Harbor oracle/nop pair (zero tokens) |

The **authored arm was dropped on 2026-12-26** — there is no `authored` profile, no authored component in any score and no authored slot in the release gate. The local Go/.NET cells stay in `tasks/authored/` as audit/regression material (`LOCAL_TASKS` renders them).

- **core** is the cheap, frozen release instrument: run it with `AGENTS=moca` on every moca release to gate against `docs/moca-baseline.json` (see Release gate below) and fill the History page. **core-v2 is frozen 2026-12-25**: it replaces `extract-elf` (ambiguous PIE prompt + solution-fetch magnet) with 6 anchors and 8 signals, and splits the gate in two stages so a noisy signal cell asks for confirmation instead of failing a release. (`mteb-retrieve` was swapped out before freezing for its 21.5 GB image; `torch-pipeline-parallelism` takes the slot.) It cannot resolve swings below ~20 pts at k=3; "no regression detected at core-v2 resolution" is its honest flat answer. `docs/tb2-core-v1.txt` stays frozen for the v0.9.2–v0.9.7 history.
- **full** is the milestone comparison arm set: all four agents under the **parity contract** (same model, `ZEN_EFFORT=low`, permissive execution, a 250 step/turn cap wherever the adapter exposes one, all built-in code tools exposed, no optional packages/MCP/skills provisioned, `WEB_POLICY=disabled` on all four arms) — pre-registered in `docs/prereg-full-v3.md` (frozen 2026-12-27). **`full-v3`** de-saturates full-v2: 28 cells = the 22 discriminating cells of the full-v2 pooled reading (cross-arm spread ≥ 0.10) + 6 saturated anchors (one per category); the 11 other saturated full-v2 cells are dropped (they cannot move a pairwise verdict). Base k=3 = 336 trials, run **interleaved across arms** (`INTERLEAVE_ARMS=1`: each shard across all four arms, rotating arm order, so all arms share the measurement window), with a priority-ranked top-up cap (`topup_cells.py --max-cells 12`) and **verdict v2** statistics (paired sign-flip permutation test primary, McNemar secondary, hierarchical bootstrap as sensitivity). `full-v2` (frozen 2026-12-21, 41 rendered → 39 scoreable, per-arm shards, majority-flip verdict) and `full-v1` (stock config) stay frozen history and are never pooled with full-v3. Native skills/prompt differences remain declared residuals in `docs/prereg-full-v3.md` and `docs/plans/2026-12-21-agent-parity.md`. `all` is the 89-cell registry for screening and audits.
- Runs take **hours**, not minutes at `N_CONCURRENT=2`; API cost is real. All comparison profiles default to **`N_ATTEMPTS=3`** because one attempt is one draw from a cell's own rate — set `N_ATTEMPTS=1` only for a wiring check, and expect `bench_report.py matrix` to refuse the job.
- Prefer a **fixed task list** for comparability across runs: `TASK_FILE=docs/tb2-core-v1.txt make dry-run ARGS=core` (TASK_FILE overrides any profile's list, and is how top-ups and screens are run). `TASK_NAMES=a,b` narrows a frozen-list profile (`core`/`full`) to a subset of its own list — that is how a Stage-2 confirmation run re-measures only the flagged signal cells.

```bash
make core           # core-v2 instrument (14 cells × 3 attempts; moca release gate)
make full           # full-v3 comparison instrument (28 cells × 3 attempts)
make release        # core-v2 — the release-gate input
make all            # all 89 Terminal-Bench 2.0 tasks (expensive)
make subset         # legacy: first N_TASKS tasks (default 20) × 4 agents
```

`make release` runs the single job a moca release gate is made of (`cab-core-*`). For a specific release pass the version and label: `AGENTS=moca MOCA_VERSION=v0.9.9 JOB_LABEL=v0.9.9 make release`.

### Local authored cells (not a bench instrument)

The **authored arm was dropped on 2026-12-26**: the authored Go/.NET suite no longer contributes to any score, has no site section, no profile and no release-gate slot. Why: both authored suites turned out saturated across all four arms — authored-v1 72/72 on the 2026-12-24 all-arm round, and the hardened authored-v2 cells 3/3 per arm after the 2026-12-26 verifier fixes — so the component added a constant 100 % to every arm (lifting the core-v2 headline from 72.6 % to 80.8 % and shrinking every TB2 delta by N/(N+6)) while doubling the gate's slot contract for no signal.

What stays: the cells in `tasks/authored/` (five generic tasks, the frozen six-cell **authored-v1** list `docs/authored-v1.txt`, and the seven hardened **authored-v2** cells, `docs/authored-v2.txt`, SHELVED with its decision record in `docs/prereg-authored-v2.md`) remain local, oracle-green / nop-red regression and audit material — run them through `LOCAL_TASKS` (`make local-audit`, `scripts/audit-local.sh`), never as a benchmark arm. Historical authored jobs stay in `results/archive/` as provenance; `scripts/build_site.py` skips every local-dataset job, and `scripts/regress.py` refuses `cab-authored-*` jobs.

The frozen records — `docs/authored-v1.txt`, `docs/prereg-authored-v1.md`, `docs/authored-v2.txt`, `docs/prereg-authored-v2.md`, `docs/authored-tasks.json` — are kept as history and never hand-edited.

### Overall score

Scores are **Terminal-Bench 2.0 only**: an arm's score is the mean of the per-cell pass rates over its scoreable Terminal-Bench cells, at equal weight per cell (cells in `docs/task-side.json` are excluded; a trial with no verdict leaves its cell's denominator). That figure is directly comparable to published Terminal-Bench numbers. The pairwise correctness verdict + CI + McNemar are computed on the same cells.

### Verdicts

One shared rule (`verdict()` in `scripts/compare_arms.py`, imported by `scripts/build_site.py`) labels correctness differences, with **δ = 5 pts** pre-registered:

- **better / worse** — 95 % paired task-bootstrap CI (2000 resamples, seed 20261217) excludes 0 **and** the **paired sign-flip permutation test** on per-cell rate differences `r_B(t) − r_A(t)` (Monte-Carlo, 20,000 draws, seed 20261217) has p < 0.10 — primary test since full-v3 (`permutation_p()`); exact McNemar on majority flips is printed as a secondary diagnostic (`mcnemar_p()`), and a hierarchical two-level bootstrap (tasks, then attempts) is a sensitivity check only;
- **on par** — CI inside ±5 pts;
- **undetermined (underpowered)** — anything else (rendered as an `undetermined (underpowered)` muted chip). When the baseline correctness verdict is `undetermined`, the site greys the 100-point composite with a `correctness undetermined` badge and shows the axis readings (correctness-verdict column + secondary-axis chips) instead; a reliability strip (no-verdict, exceptions, mixed cells, contaminated trials) sits beside the score table.

A difference whose CI includes zero is not a finding. Secondary axes (tokens ratio, median-time ratio) keep their own rule: CI excluding 1.0 **and** ≥ 20 % separation. `--delta-equiv` overrides δ (sensitivity check only).

### History page

`site/history.html` is moca's release timeline, **instrument-aware**: one chart and one table per core instrument (`core-v2`, `core-v1`, …) — rows inside a table are one per version with the score + 95 % CI, tokens/solved, median/p90 agent time and a link to the core run page, under a line + CI-whisker SVG trend for that instrument; `core-v1` and `core-v2` are never charted or pooled together. A job's instrument comes from its frozen task list (`core-v1` 12 cells, `core-v2` 14 cells; unrecognised sets are labelled `core`), `core-v1` and `core-v2` rows never pool, and a Stage-2 `-confirm` subset job is skipped (it re-measures a cell, it is not a release). The page states that core cannot resolve below ~20 pts at k=3.

### Release gate

A moca release is **one core slot** — a `cab-core-*` job, or a `+`-pooled set such as base + Stage-2 confirmation — gated against `docs/moca-baseline.json` (schema 3, TB2-only, seeded at k ≥ 6 per core cell). The authored arm was dropped 2026-12-26; `cab-authored-*` jobs are refused, and the schema-1 (core-v1) and schema-2 (core-v2 + authored) baselines cannot gate this instrument:

```bash
AGENTS=moca MOCA_VERSION=v0.9.9 JOB_LABEL=v0.9.9 ./scripts/bench.sh run core -y --max-retries 1
make regress ARGS="<core-job>"                 # PASS / WARN / CONFIRM_NEEDED / FAIL
make site
```

`scripts/regress.py` (exit 1 FAIL, **3 CONFIRM_NEEDED**, 0 PASS/WARN, 2 refusal) applies the two-stage rules fixed in `docs/prereg-core-v2.md`. **Stage 1** (`core` at k=3): an **anchor** cell fails immediately on rate < 2/3 where the baseline is ≥ 80 %, or a ≥ 2-attempt drop (expected = `floor(k × baseline rate)`); a one-attempt slip is a WARN. A **signal** cell with a ≥ 2-attempt drop at k < 6 is not a FAIL: it emits **CONFIRM_NEEDED (exit 3)** and prints the exact Stage-2 command (`TASK_NAMES=<flagged> N_ATTEMPTS=7 AGENTS=moca JOB_LABEL=<version>-core2-confirm ./scripts/bench.sh run core`) plus the pooled re-gate line. **Stage 2** pools the base and confirmation jobs (`make regress ARGS="<core-job>+<confirm-job>"`, k=10): a signal cell FAILs only when a one-sided Fisher exact test vs the baseline cell has p < 0.05 **and** the rate dropped ≥ 25 pts, or it hits 0/10 where the baseline was ≥ 50 %; otherwise the drop is a WARN. Always FAIL: unfinished job, any new exception class > 10 % of scored trials, timeout rate > baseline + 10 pts, score drop with CI upper ≤ 0 and McNemar p < 0.10, `tokens/solved > 1.25×` **and** paired per-task median token ratio CI lower > 1.10×, p90 agent time > 1.5× baseline, and **any contaminated candidate trial**. WARN also covers tokens/solved or median-time ratio 1.10–1.25×, fresh input tokens/solved or estimated $/solved > 1.25×, a confirmation-sample signal drop that does not pass Fisher, a score dip with p ≥ 0.10, and a contaminated baseline. Refusals (exit 2): wrong slot (two slots, an authored job, a non-core job), a baseline schema ≠ 3, `model`/`effort`/`web_policy` mismatch between baseline and candidate or across pooled jobs, task-list sha/tasks mismatch, jobs from different repo commits, or a baseline seed with any core cell below k=6.

A baseline is seeded at **k = 6** per core cell (one `N_ATTEMPTS=6` job, or two pooled k=3 jobs) and records per-cell rates, medians, fresh tokens, estimated cost, roles, model/effort/`web_policy` and `schema: 3`. Seed or update it only on acceptance — explicit, in the same PR as the release:

```bash
N_ATTEMPTS=6 AGENTS=moca MOCA_VERSION=v0.9.9 JOB_LABEL=v0.9.9 ./scripts/bench.sh run core
python3 scripts/regress.py <core-job> --baseline docs/moca-baseline.json --update-baseline
```

The current schema-3 baseline is **seeded 2026-12-27 at k=6 on moca v0.9.8** (`cab-core-v0.9.8-core2-baseline-20261227-145443-1352817`, the first job with the web toggle active): TB2 **77.4 %** (95 % CI 64.3–88.1), 0 contaminated trials, tokens/solved 545 k, est. $0.0211/solved, k_min 6. It superseded the schema-3 migration of the v0.9.5 seed (72.6 % TB2, 3 contaminated moca trials — two passing on `torch-pipeline-parallelism`).

**Web policy.** `WEB_POLICY=disabled` is the default for every rendered job: OpenCode, Hermes and moca (v0.9.8+) receive Harbor's shared `disable_web_search` option — OpenCode writes `permission: {websearch, webfetch}: "deny"` into `opencode.json`, the Hermes subclass writes `agent.disabled_toolsets: [web, browser]` into `config.yaml`, and the moca adapter writes `"web": {"enabled": false}` into `config.jsonc` (the `web.enabled` key added in v0.9.8) — and Pi ships no native web tool (its `default_tools` whitelist refuses a web/browser name). A moca pin below v0.9.8 predates the `web.enabled` key: the renderer warns, the adapter omits the key (strict config decode), and that old pin stays a declared residual guarded by detection (`make contamination` + the gate's FAIL on any contaminated trial). `WEB_POLICY=default` is the recorded escape hatch for reproducing legacy runs.

### Viewing results

```bash
make site           # rebuild the static comparison site in site/ from results/jobs (no spend)
make contamination  # audit results/jobs/ agent transcripts for remote benchmark-solution lookups (no spend)
make view           # Harbor's web viewer over results/jobs (localhost only)
make net-view       # same viewer bound to 0.0.0.0 (network access — mind your firewall; the viewer is unauthenticated)
```

`scripts/audit_contamination.py` (`make contamination`) scans each trial's `agent/` logs for remote benchmark-solution/test URLs (`solution/solve.sh`, `tests/test_outputs.py`, and Terminal-Bench repository URLs; standalone canary strings in `/app` starter files are ignored). `docs/model-pricing.json` provides standardized token pricing so `compare_arms.py` and `build_site.py` display estimated `$/solved` (`~$… est.`) for harnesses that report `$0.00`, alongside fresh-input and cache-hit percentages. The same rate card (fresh input · cache read · output incl. reasoning) backs the `~… est.` values in `compare_arms.py` tables, which also carry a **telemetry audit** column: a scored trial that recorded 0 tokens (typically an `AgentTimeoutError` killed before the session captured) makes its arm's token totals a *lower bound*, and a legacy trial with `n_output_tokens < reasoning_tokens` (pre-fix OpenCode accounting) has non-comparable output ratios. The site's reliability strip and per-run pages print the same warning, and `bench_report.py steps` flags the legacy rows. `make doctor` adds a non-fatal **model capability parity** check (`scripts/model_capabilities.py`): it reads the provider `/models` payload and derives each arm's vision capability against the pinned moca release (`MOCA_VERSION`) — moca ≥ v0.9.9 matches the bare `"image"` word or an `image/*` MIME entry in `modalities.input` (the zen catalog publishes `image/jpeg`, `image/png`, …), while a pre-v0.9.9 pin matched only the literal `"image"` token and ran `SupportsVision=false` — the mismatch that inflated moca's token use on the image-bearing full-v3 cells. The check warns on a divergence and never gates.

`make site` (also run automatically at the end of every `bench.sh run`) writes the site:

- `site/index.html` — the **summary**: moca vs OpenCode, Pi and Hermes on each agent's latest release, with a table, the **score** (TB2 cells, equal weight per cell), a **bench score** (100 points divided across the axes: correctness 50, speed 25, token efficiency 25 — see [Scoring](#scoring-on-the-site)), a per-task-category correctness split, a solve-rate chart and a tokens/solved chart, **verdict chips** (`better` / `worse` / `on par (±5 pts)` / `undetermined (underpowered)`), plus a pairwise table vs baseline (paired per cell: Δ score + task-bootstrap CI + exact McNemar) and a card for any arm not yet measured;
- `site/overall.html` — the **overall comparison** compiled from every comparison run in `results/jobs` (all versions pooled per agent), same tables, scoring and charts;
- `site/history.html` — moca's **release timeline by core instrument**: one row per (version, core-v1/core-v2) (score, tokens/solved, median/p90, run links) with a CI trend chart; instruments never pool, `-confirm` subset jobs are skipped;
- `site/runs.html` + `site/runs/<job>.html` — every run (comparison, core, smoke) with its own summary, per-task table and two charts;
- `site/` is committed; the job store is not, so the pages are the published record. Pushing to `main` deploys `site/` to GitHub Pages via `.github/workflows/pages.yml` — the live site is <https://adeotek.github.io/coding-agent-bench/>.

Job outputs live under `results/jobs/<job-name>/`: per-trial agent logs (`agent/moca.txt`, `agent/moca-session.jsonl`, `opencode.txt`, `pi.txt`, `hermes.txt`), verifier output, and reward. Handy extras: `harbor job list`, `harbor analyze <job>`.

moca's token/cost usage is backfilled by the adapter from its session JSONL, so the viewer and job metrics show it next to the other agents; OpenCode's completion total includes reasoning tokens (the wire reports them separately), and Hermes keeps a live session mirror so a timed-out trial still records the tokens it burned.

## Knobs (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `ZEN_MODEL` | `opencode-go/deepseek-v4.1-flash` | model for moca, OpenCode, Pi and Hermes |
| `ZEN_EFFORT` | `low` | reasoning effort pinned for all four arms in the parity contract (moca `modelEffort`, OpenCode `build.reasoningEffort`, Pi `--thinking`, Hermes `agent.reasoning_effort`); one of `off,minimal,low,medium,high,xhigh,max` — validated at render; moca pins below v0.7.11 predate the key and drop it, Hermes spells `off` as `none` |
| `WEB_POLICY` | `disabled` | `disabled` turns off native web search/fetch: OpenCode/Hermes get Harbor's `disable_web_search`; moca ≥ v0.9.8 also gets `disable_web_search` and writes `web.enabled=false` (older moca pins predate the key — residual, render warns); Pi has none. `default` leaves the arms untouched (legacy reproduction). Recorded in the manifest knobs and checked by `regress.py` |
| `MOCA_VERSION` | `v0.9.9` | pinned moca release package (latest — v0.9.9: MIME `modalities.input` vision discovery, `context.reserveTokens` 32768 default, warm-cache amortization, live-image cap; the accepted gate baseline in `docs/moca-baseline.json` is v0.9.8, seeded 2026-12-27 at k=6) |
| `MOCA_MAX_STEPS` | `250` | shared step/turn cap of the parity contract: moca `context.maxSteps` (moca's own default is 40), OpenCode `build.steps`, Pi `max_turns`, Hermes `agent.max_turns` (cap semantics differ; declared residual) |
| `MOCA_MODE` | `yolo` | moca permission mode, rendered into the job config (v0.7.2 made `auto` moca's default) |
| `JOB_LABEL` | — | optional slug inserted into the job name (`cab-<profile>-<label>-<stamp>-<pid>`) so single-agent arms are distinguishable in the store |
| `OPENCODE_VERSION` | `2.6.7` | pinned OpenCode release (npm `@opencode/cli`) |
| `PI_VERSION` | `1.11.0` | pinned Pi release (npm `@earendil-works/pi-coding-agent`) |
| `HERMES_VERSION` | `v1.1.0` | pinned Hermes Agent release (installed by the `agents/hermes.py` adapter from `NousResearch/hermes-agent` at that tag) |
| `HERMES_BASE_URL` | `https://opencode.ai/zen/go/v1` | the gateway the Hermes arm is pointed at (Hermes has no built-in `opencode-go` route) |
| `N_TASKS` | `20` | legacy `subset` size |
| `TASK_NAMES` | — | comma-separated task names: overrides `N_TASKS` in `subset`; narrows a frozen-list profile (`core`/`full`) to a subset of its own list (Stage-2 confirmation runs) |
| `N_CONCURRENT` | `2` | concurrent trials (raise on a bigger machine) |
| `N_ATTEMPTS` | `3` | attempts per task × agent — 3 for `subset`/`core`/`full`/`all`, 1 for `smoke`/`audit`; a per-cell verdict needs ≥3 (see [Determinism](#determinism-and-the-instrument-s-floor)) |
| `AGENTS` | all four | comma-separated subset |
| `JOBS_DIR` | `results/jobs` | where job results go |
| `HARBOR_VERSION` | `0.25.0` | Harbor pin — `run`/`dry-run` refuse to start on any other installed version |
| `HARBOR_PYTHON` | `3.14` | Interpreter `setup` builds the Harbor tool env with — the highest release with full wheel coverage (uv defaults to the newest Python; 3.15 cannot build `fastuuid`, and a failed install leaves no `harbor` binary at all) |

Anything the wrapper doesn't expose can be passed straight through to Harbor:

```bash
./scripts/bench.sh run subset --n-concurrent 4 --max-retries 1
```

## Reproducibility

- **Harbor**: pinned by `HARBOR_VERSION`. `make setup` installs exactly that version with `--python $HARBOR_PYTHON`, and `scripts/bench.sh run|dry-run` **hard-fail** when the installed version differs — `HARBOR_ALLOW_VERSION_MISMATCH=1` is the deliberate one-off override.
- **moca**: pinned by `MOCA_VERSION` (release tarball, sha256-verified against the release's `checksums.txt`).
- **Dataset**: `TB_VERSION=2.0` (use `TASK_NAMES` for exact task sets; Harbor caches task copies). The comparison set is checked in as `docs/tb2-comparison-27.txt` — `TASK_FILE=docs/tb2-comparison-27.txt` (it lives in the repo so it can't be lost to a scratch-dir sweep).
- **Agents**: all four are pinned — moca `MOCA_VERSION` (release tarball, sha256-verified), OpenCode `OPENCODE_VERSION` (npm `@opencode/cli`), Pi `PI_VERSION` (npm `@earendil-works/pi-coding-agent`, driven by the `agents/pi.py` subclass that writes `defaultTools` for the parity contract), and Hermes `HERMES_VERSION` (`NousResearch/hermes-agent` tag, driven by `agents/hermes.py`, which also injects `agent.reasoning_effort`). `ZEN_EFFORT`, `MOCA_MAX_STEPS` and `MOCA_MODE` record the shared effort/cap, moca's step budget and the permission stance. All agents accept `--ak version=…`; values must be valid for that tool's source.
- The rendered effective config is saved to `results/effective-<profile>.json` (refreshed for inspection) and copied into each job directory, so every run records exactly what ran. A `run` renders to a per-run `results/effective-<profile>-<timestamp>-<pid>.json` and hands *that* path to Harbor, so two concurrent runs cannot pick up each other's config between render and exec (the canonical name is only a convenience copy).

## Extending

- **Another pre-integrated agent** (e.g. `codex`, `gemini-cli`, `aider` — see `harbor run --help`): add an entry in `agents()` in `scripts/render_config.py`, add its credentials to `agent_env_args()` in `scripts/bench.sh` if it isn't auto-forwarded, run `make doctor` + `make dry-run`.
- **Another custom agent**: copy `agents/moca.py` as a template (it shows install-from-release, config writing, log capture, and metrics backfill), register the import path (`agents.<name>:<Class>`) in `render_config.py`.
- **Your own tasks/datasets**: Harbor supports local task dirs, Git-task repos, and custom registries — point a `tasks:`/`datasets:` entry at them (schema: `harbor job schema`; docs: https://docs.harborframework.com/tasks/overview).
- **New profile** (e.g. a curated 5-task set): add a branch in `build()` in `scripts/render_config.py` or just use `TASK_NAMES`.

## Sharding a run (why, and when)

Harbor keeps every image a job pulls for that job's lifetime. Uncompressed, the 89
Terminal-Bench 2.0 images are **~145 GB** (Docker Hub compressed sizes × the 2.6–4.0×
decompression ratio measured on images already pulled here), plus ~15 GB of container
scratch for four concurrent agents. A 96 GB host cannot run that as one job.

So a set can be measured in slices:

```bash
TASK_FILE=docs/tb2-all.txt make sharded PROFILE=full SHARDS=5   # s1of5 … s5of5, pruned between
```

Each shard is an ordinary job (`cab-<profile>-s<k>of<n>-<stamp>-<pid>`) with its own
manifest, so it is resumable: a shard that dies is re-run alone, and nothing already
measured is lost. Stitching is a *reading* operation — pass every shard job to
`report`/`compare` and the tasks are pooled:

```bash
python3 scripts/bench_report.py report $(ls -d results/jobs/cab-full-s*of5-* | xargs -n1 basename)
```

Three invariants keep that honest, and the test suite pins all three:

- **disjoint, ordered, covering** — `SHARD=k/n` takes a contiguous ceil-sized block, so
  the shards' union is exactly the parent list and no task is measured twice;
- **the parent fingerprint travels with the shard** — a shard's own task list cannot
  prove two jobs measured the same cells, so `manifest.shard.parent_task_list_sha256`
  records the whole list, and `comparable()` compares that;
- **the report says what it covers** — a stitched report prints `tasks covered: 71/89
  (2 uncovered)` and warns when shards come from different parents. A partial set never
  reads as a whole one.

`SHARD` needs an explicit list (`TASK_FILE` or `TASK_NAMES`); slicing an `n_tasks`
dataset would mean guessing which tasks Harbor picks, so the render refuses instead.

## Determinism and the instrument's floor

A coding agent is a sampler: no seed, no temperature pin, and every tool result feeds the next draw. So a
cell does not "pass or fail" — it has a **rate**, and one attempt is one sample from it. Measured on this
bench (2026-10-30, eight cells whose verdicts had flipped between two sweeps, three zen agents, 3 attempts
each): **10 of 24 (cell, agent) pairs were still split at three attempts**, and the sweep-to-sweep swing of
4–6 cells per agent is exactly what those rates must produce. Four cell-level claims in this repo's history
were written from a single draw before that was understood.

What the tooling does about it:

- **`N_ATTEMPTS` defaults to 3** for `subset`/`full` (`1` for `smoke`/`audit`, which have no sampling
  variance worth repeating). `render_config.py` prints a warning when a comparison run is forced to one.
- **`bench_report.py matrix` refuses a single-draw job** (exit 2) and prints `k/n rate (95% Wilson interval)`
  when it does run. `--allow-n1` overrides for forensics; it still prints rates, never letters.
- **`make stability`** derives [`docs/cell-stability.json`](docs/cell-stability.json) and
  [`docs/tb2-ranking.txt`](docs/tb2-ranking.txt) from the job store: per (cell, agent) k/n, its class
  (`passes`/`fails`/`flaky`/`insufficient`), and which cells can actually rank agents — at least two agents
  measured ≥3 times with rates ≥ 0.33 apart, excluding `docs/task-side.json` cells, Harbor's `nop`/`oracle`
  calibration columns, and any release but each agent's newest. Use that list as `TASK_FILE` for a
  comparison round; a cell everyone passes is stable and useless for ordering.

The honest consequence: **rates, not verdicts.** With these rates, a 1–3 cell gap between three agents is
below the instrument's floor at one attempt, and the aggregate carries ±2–3 cells per agent. Ranking them
needs the paired multi-attempt design on the ranking cells — and it costs wall clock: eight cells at three
attempts took 4 h 49 m, more than a 23-cell single-attempt sweep.

## Repaired and authored tasks (`tasks/`, `LOCAL_TASKS`)

terminal-bench 2.0 is saturated for these agents and three of its cells have broken verifiers, so the bench
can run cells it owns:

```bash
LOCAL_TASKS=tasks/authored python3 scripts/render_config.py audit -o /tmp/a.json
harbor run --config /tmp/a.json -y --job-name cab-audit-authored
```

`LOCAL_TASKS` replaces the registry dataset with `dataset.path` — Harbor builds (or pulls) each task's own
image, `task_names` still filters, pointing at a single task directory is a one-task shorthand, and the
watch-list filter is bypassed (a repaired cell usually sits on it). **Every local dataset is local-only**:
`repairs/` and every cell under `tasks/authored/` stay audit/regression material, are never mixed into a
`terminal-bench@2.0` job, never reach the site, and are never quoted as Terminal-Bench numbers. The
authored arm itself was dropped 2026-12-26 (see [Local authored cells](#local-authored-cells-not-a-bench-instrument)).

- **`tasks/repairs/`** — copies of upstream cells whose verifier was broken, with the fix and the evidence
  in [`docs/task-repairs.json`](docs/task-repairs.json). A repair is done only when **oracle passes and nop
  fails** on the local copy. `configure-git-webserver` (hardcoded credentials the instruction never stated,
  one string-match assertion) and `build-cython-ext` (cloned GitHub at verification time and asserted
  upstream's suite) are repaired and passing that audit. `filter-js-from-html` is **parked** with its
  evidence: closing its fail-open paths made the reference solution hang headless Chrome, and a static
  oracle over-fails — neither is an honest oracle, so it stays task-side. It lives in `tasks/parked/`
  rather than `tasks/repairs/` so `make local-audit` stays all-green and nobody mistakes it for a working cell.
- **`tasks/authored/`** — five generic tasks written for the modes the measured rounds found:
  `idempotent-migrations`, `fix-flaky-suite` (the suite must still fail on injected bugs), `bisect-culprit`
  (asserted by commit SHA), `csv-normalizer`, `safe-cleanup` (dry-run default, symlinks skipped, `/`
  refused), **plus the authored-v1 Go/.NET suite** (`goos-suffix-trap`, `lockfile-single-writer`,
  `casefold-relative-path`, `dotnet-pack-staticwebassets`, `dotnet-culture-invariant-report`,
  `dotnet-stale-test-gate`, frozen in `docs/authored-v1.txt`), and the seven hardened authored-v2 cells
  (`docs/authored-v2.txt`, SHELVED 2026-12-26 — seven hardened Go/.NET cells; `go-cron-schedule`
  replaced `go-error-contract`; screens and outcome in `docs/prereg-authored-v2.md`). Each is
  oracle-green / nop-red with a mutation control (`docs/authored-tasks.json`); all of them are
  local audit/regression material only — the authored arm was dropped 2026-12-26 and none of
  them scores.

The audit costs no model tokens (Harbor's own `oracle`/`nop` agents), so it is the first thing to run after
touching a test:

```bash
make local-audit                       # tasks/repairs + tasks/authored
LOCAL_TASKS=tasks/authored/csv-normalizer ./scripts/audit-local.sh
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| Agent fails auth inside the container | `make probe` first — it validates the credential flow locally. moca, OpenCode, Pi and Hermes all need `OPENCODE_API_KEY`. |
| OpenCode fails to call `opencode-go` | The adapter relies on `OPENCODE_API_KEY`. Debug lever: `--ak opencode_config='{"provider":{"opencode-go":{"options":{"apiKey":"{env:OPENCODE_API_KEY}"}}}}'` (OpenCode supports `{env:…}` config interpolation). |
| Docker out of disk (TB2 images are GBs) | `make prune` between runs; check free space with `make doctor`. |
| `permission denied` on docker | `sudo usermod -aG docker $USER` + re-login. |
| `error: harbor X is installed but the pin is Y` | The guard working. `./scripts/bench.sh setup --force` reinstalls the pin (needs python `$HARBOR_PYTHON`). Do not bypass it to get a run started. |
| Harbor behaving oddly after an upgrade | Bump `HARBOR_VERSION` deliberately (`.env`), `./scripts/bench.sh setup --force`, then re-run the ladder — the adapters are written against one release, and 0.25 moved `ModelConnectionSpec` into `harbor.agents.agent_auth_resolution`. |
| Job failed halfway / rate limits | Re-run; Harbor resumes what's cached. Add `--max-retries 1` for transient API errors. |
| Two legs launched in the same second | Handled: `run` passes a unique `--job-name` because Harbor names job directories by second — without it one leg dies instantly with `Job directory … already exists and cannot be resumed with a different config`. |
| Harbor hangs in `Collecting main service artifacts` after an agent-phase timeout | The trial's files are already complete on disk (`agent/moca-session.jsonl`, `agent/moca.txt`, `exception.txt`, `verifier/`): kill the harbor process and read them — a leg stuck there does not finish on its own. |
| An arm's tokens/solved looks suspiciously low, or `missing telemetry` shows on the site | A scored trial recorded 0 tokens: an `AgentTimeoutError` killed before the session was captured (Hermes now mirrors its session every 10 s, `hermes-state.db` is the sqlite fallback), or an install/exit crash (`check <trial>/setup/`). Legacy OpenCode jobs before the v2 accounting fix also report output excluding reasoning (`n_output_tokens < reasoning_tokens`) — the audit column/site note marks them, and their output ratios are not comparable until re-run. |
| `make doctor` warns `capability mismatch` for the model | The provider catalog advertises image inputs with `image/*` MIME types. moca ≥ v0.9.9 reads those as vision (`isImageModality`), the same as OpenCode/Pi/Hermes; a **pre-v0.9.9 pin** (`MOCA_VERSION=v0.9.8`) only matched the literal `"image"` token in `modalities.input`, so it runs with `SupportsVision=false` and expects a large token gap on image-bearing tasks (measured on full-v3). The check is version-aware and a pre-flight warning, never a gate. |

## Reports

The benchmark's report artifact is the static site in [`site/`](site/index.html), published at [adeotek.github.io/coding-agent-bench](https://adeotek.github.io/coding-agent-bench/) — regenerated by `scripts/build_site.py` (automatically at the end of every `bench.sh run`, or `make site`) and deployed to GitHub Pages from `main`. Every number in it is re-derived from `results/jobs/`; never hand-edit `site/`.

### Scoring on the site

Two things sit side by side on the pages, and they answer different questions:

- **Correctness (the pre-registered score)** — the mean of the per-cell pass rates over the
  scoreable Terminal-Bench cells (cells in `docs/task-side.json` are excluded, a trial with no verdict
  leaves its cell's denominator), with a 95 % task-bootstrap CI; scores are TB2-only (the authored arm
  was dropped 2026-12-26), and the verdict rule is **v2** (below). The pairwise table tests the same cells with the shared `verdict()` rule
  (better / worse / on par ±5 pts / undetermined). This is the number the pairwise table tests
  (Δ + CI + exact McNemar on majority flips) — the statistical claim lives there.
- **Bench score, 100 points divided** — one descriptive index per arm:
  **correctness 50 pts** = 50 × the solve rate; **speed 25 pts** = 25 × (fastest median agent
  time ÷ arm median agent time); **token efficiency 25 pts** = 25 × (leanest tokens per solved ÷
  arm tokens per solved). Speed and token points are relative to the best arm on the page; cost
  ($/solved) is shown but not scored (same model price, and OpenCode does not report cost). A
  stacked chart breaks the total into its three parts.
- **Scoring by task category** — correctness split by the `category` in each task's `task.toml`
  (vendored in `docs/tb2-meta.json`), as the mean of the per-cell rates in the group. Small groups
  are noisy; it maps where the arms differ, it is not a verdict.

Update procedure (same commit as the run):

```bash
make site                                             # rebuild site/ from results/jobs
python3 scripts/bench_report.py runs                  # one line per job
python3 scripts/bench_report.py summary <job>         # per-agent cost/token/speed
python3 scripts/bench_report.py matrix <job> <job>    # task × job pass matrix
python3 scripts/bench_report.py steps <job>           # turns/tools/tokens per trial + step cap
python3 scripts/bench_report.py compare <job> <job>   # paired per-task deltas, CI, McNemar, flip rate
python3 scripts/bench_report.py credit <job>           # partial credit from verifier ctrf.json
python3 scripts/bench_report.py export <job>           # summary.json: trials + manifest + aggregates
python3 scripts/bench_report.py report <job> --out=docs/bench-latest.md   # generated tables
python3 scripts/bench_report.py diff <job> <task>      # why one cell went differently
make audit                                            # oracle/nop: is every task a task?
make sharded PROFILE=subset SHARDS=4                  # same set, N sequential jobs, images pruned between
SHARD=2/5 TASK_FILE=docs/tb2-all.txt make dry-run ARGS=full   # what one shard would run
make regress ARGS="<core-job[+core-job…]> <authored-job>"  # release gate vs docs/moca-baseline.json (exit 3 = CONFIRM_NEEDED)
python3 scripts/topup_cells.py <full-job> ...          # adaptive top-up list (pass all pooled base shards; --shards N for the sharded commands)
python3 scripts/screen_cells.py --label=moca=<job> --label=opencode=<job>  # screen candidates
python3 scripts/bench_report.py audit $(cat results/audit/jobs/*.job | sort -u)  # the findings (audit jobs resolve from results/archive/jobs)

`compare` is the only command that makes a claim. Every agent runs the same
cells, so it pairs them **by task**: the delta is the mean per-task pass-rate
difference, the 95 % CI comes from resampling *tasks* (never trials — repeats in
one cell share its difficulty), and the exact McNemar p uses only the cells the
two agents disagree on. Give it the same job twice to get the **flip rate** — the
share of cells that change verdict between identical runs. A delta whose CI
includes zero is not a finding, whatever the point estimate says: at 24 tasks a
single cell is worth 4 points, so only a large, consistent difference clears the bar.
```

`make audit` runs Harbor's own `oracle` and `nop` agents over every tracked task
(`docs/tb2-all.txt`, 89 cells): oracle must pass — the reference solution works as
specified — and nop must fail, because doing nothing cannot satisfy the verifier.
Anything else is a **task-side finding**, and it costs zero tokens. The audit runs
in batches and drops each batch's images afterwards (Terminal-Bench images average
0.65 GB; the full set is ~58 GB and this host has ~22 GB free), keeping the 24-task
comparison set warm. `bench_report.py audit` classifies the result as
healthy / host-limited / broken-task / vacuous / both-broken / no-verdict — and `no-verdict` is
never folded into either side, since an infrastructure failure is not a task defect, while
host-limited (no `/dev/kvm`, a vCPU missing instructions) is a fact about the machine, not about
the task. The 2026-10 sweep: **78 healthy, 8 broken, 3 host-limited** — every cell and its
evidence in `archive/docs/task-defects.md`.

### What may be measured: the run list

The audit is worthless if its verdicts don't change what gets run, so the lists are
**derived from it** — never hand-written:

```bash
make runlist        # → docs/tb2-measurable.txt (78 cells) + docs/tb2-watch.txt (11)
make audit-watch    # re-audit the broken cells, zero tokens; fixed ones return automatically
```

- `docs/tb2-measurable.txt` — cells whose own oracle passes **here**. This is the list a
  measured run should use (`TASK_FILE=docs/tb2-measurable.txt ./scripts/bench.sh run full`).
- `docs/tb2-watch.txt` — the cells that are not healthy, each with its class
  (`broken-task`, `host-limited`). Re-audit, never score.

`render_config.py` enforces the second half: a non-audit profile **drops** any cell on the
watch list and says so, by name, on stderr. A broken cell has no agent signal in either
direction — a loss is the task's fault and a win is noise — so scoring one is how you publish
a regression that never happened. `ALLOW_DEFECTIVE=1` keeps them (for investigating a cell);
the `audit` profile is exempt, since finding them is its job. The run lists are derived from
the job store, so a cell that gets repaired upstream returns the moment its oracle passes —
`make audit-watch` is that gate.

Nothing is hidden in the numbers either: reports print coverage (`78/89`), and
`archive/docs/task-defects.md` lists every excluded cell with its evidence.

`credit` reads `verifier/ctrf.json` (already written by every trial) and scores
tests passed / tests run, skipping `skipped`. On the 24-task subset that is 82
tests instead of 24 cells, so it resolves ~3.4× finer — moca goes from 82.6 % to
95.0 % binary vs credit, because it usually fails one test of several. It is a
secondary metric: a task is still solved or not. `report` writes the whole
picture (run card from the manifest, leaderboard with CI + cost p50/p90, per-task
matrix, paired verdicts, flip rate) and **excludes cells listed in
`docs/task-side.json`** — every entry there carries its evidence, and
`--include-task-side` puts them back.


## Status & history

Current pins (see [Knobs](#knobs-env)): Harbor 0.25.0 · moca v0.9.9 · OpenCode 2.6.7 · Pi 1.11.0 · Hermes Agent v1.1.0 · dataset `terminal-bench@2.0`, full-v3 comparison set (28 cells); latest full-v3 pooled reading in `docs/bench-2026-12-29-full-v3.md`. `docs/moca-baseline.json` is the **schema-3, TB2-only `core-v2` baseline, seeded 2026-12-31 at k=6 on moca v0.9.9** (`cab-core-v0.9.9-core2-baseline-20261231-161553-1416038`, commit `9d53294`): TB2 **71.4 %** (95 % CI 54.8–86.9), 0 contaminated trials, k_min 6, 0 timeouts; tokens/solved 0.86× and est. $/solved 0.83× vs the superseded v0.9.8 seed. The seed's gate vs v0.9.8 returned **FAIL** on the `overfull-hbox` anchor (3/6 < 2/3) and was accepted with a documented override after the same-settings anchor diagnostic `cab-core-v0.9.9-core2-confirm-anchor-20261231-184355-1748712` rescored the cell 5/6 (release combined 11/15); re-gate on itself PASS. The baseline records `overfull-hbox` at 50 %, so its future anchor rule is drop-based. It supersedes the 2026-12-27 v0.9.8 seed (77.4 %, CI 64.3–88.1), which superseded the schema-3 migration of the v0.9.5 seed (72.6 %, 3 contaminated moca trials — two passing on `torch-pipeline-parallelism`); `docs/tb2-core-v2.txt` is frozen 2026-12-25. The v0.9.8 pin wires moca's new `web.enabled` switch (D14, `docs/decision-2026-12-27-web-parity-complete.md`): `WEB_POLICY=disabled` now reaches all four arms.

- `make doctor` validates docker, Harbor, the adapter import (with its default pin and key variable) and credential presence; it also reads the provider's `/models` catalog and warns when `ZEN_MODEL` is not listed there — moca ≥ v0.7.10 validates the configured model against its discovered list, so a retired id must be caught before a sweep, not during one.
- `--dry-run` validates all four arms (smoke = 4 trials; subset = 4 agents × 20 tasks × 3 attempts).
- **Pins refreshed 2026-12-24** to moca v0.9.7, OpenCode 2.6.7, Pi 1.11.0 and Hermes Agent v1.1.0. Four-arm smoke `cab-smoke-20261224-205952-637773` returned reward 1.0, non-zero tokens and the expected recorded versions for all four arms (moca 13,967 in / 361 out, OpenCode 12,509 / 76, Pi 4,588 / 108, Hermes 21,308 / 83).
- The 2026-12-17 round put moca v0.9.2, Pi 1.10.0 and OpenCode 2.5.1 on `opencode-go/deepseek-v4.1-flash`, 27 cells × 3 attempts; it is summarised on the site (write-up in `docs/`). The local Ollama arm of that round is archived and excluded from the site.
- **Hermes Agent v1.0.7** joined the same 27-cell set on 2026-12-19 ([`docs/bench-2026-12-19-hermes-arm.md`](docs/bench-2026-12-19-hermes-arm.md)): 65/75 scoreable trials = **86.7 %** (95 % CI 73.3–97.3), 0 exceptions, 408 k tokens / solved. Not pre-registered (an extension of the 2026-12-17 round); all arms remain within noise of each other (every pairwise CI includes 0), and the site's Summary, Overall and Runs list the arm.
- **Core-v1 + authored-v1 release runs** (2026-12-19/20, moca, one `core` + one `authored` job per release, 162 trials, 0 exceptions, $1.35 reported spend): v0.9.2 → TB2 29/36 = **80.6 %**, authored 18/18, overall **87.0 %** (seeded as the baseline); v0.9.3 → TB2 30/36 = **83.3 %**, authored 18/18, overall **88.9 %** — gate **FAIL** (`pytorch-model-cli` 2/3 → 0/3), not accepted, baseline unchanged; v0.9.5 → TB2 32/36 = **88.9 %**, authored 18/18, overall **92.6 %** — gate **WARN** (0 FAIL / 2 WARN: median agent time 1.13×; authored tokens/solved 1.22×), accepted; [`docs/moca-baseline.json`](docs/moca-baseline.json) is now v0.9.5. All three rows are on `site/history.html`.
- **Core-v1 gates for moca v0.9.6 and v0.9.7** (2026-12-24, pins commit `9a5c799`; one `core` + one `authored` job each, 108 trials, driver rc=0, $0.9092 reported spend): v0.9.6 → TB2 **80.6 %** (28/36 solved, 7 zero, 1 `torch-tensor-parallelism` `VerifierTimeoutError` no-verdict), authored 18/18, overall **87.0 %** — gate **FAIL** (**2 FAIL**: `dna-assembly` and `pytorch-model-cli` 2/3 → 0/3; **2 WARN**); v0.9.7 → TB2 **86.1 %** (31/36), authored 18/18, overall **90.7 %** — gate **FAIL** (**1 FAIL**: `extract-elf` 3/3 → 1/3; **4 WARN**). Baseline remains **v0.9.5**; both rows are on `site/history.html`.
- **Core-v2 baseline re-seed on moca v0.9.9** (2026-12-31, `cab-core-v0.9.9-core2-baseline-20261231-161553-1416038`, commit `9d53294`, 84 trials at k=6, $1.0530 reported, 0 exceptions, 0 contaminated): **60/84 = 71.4 %** (95 % CI 54.8–86.9), 0 timeouts; anchors 5/6 6/6, `overfull-hbox` 3/6; tokens/solved 467.6 k (**0.86×**), est. $0.0176/solved (**0.83×**) vs the v0.9.8 seed. Gate vs the v0.9.8 baseline: **FAIL** — anchor `overfull-hbox` 3/6 < 2/3 (baseline 5/6; all 3 losses fail `test_input_file_matches`, a non-synonym edit) — plus 2 unconfirmed signal WARNs (`pytorch-model-cli` 4/6→1/6 p=0.121, `query-optimize` 3/6→1/6 p=0.273). Accepted with a documented override after the same-settings anchor diagnostic `cab-core-v0.9.9-core2-confirm-anchor-20261231-184355-1748712` scored 5/6 (0 contaminated; release combined 11/15); `--update-baseline` written, re-gate on itself PASS. `docs/moca-baseline.json` is now v0.9.9 (supersedes the 2026-12-27 v0.9.8 seed); history row is the k=6 job.
- **Core-v2 gate for moca v0.9.9** (2026-12-31, pins commit `a78db7f`; base `cab-core-v0.9.9-20261231-132522-1181925` 42 trials at k=3 + Stage-2 confirmation `cab-core-v0.9.9-core2-confirm-20261231-145135-1352465` 7 trials): base **29/42 = 69.0 %** (95 % CI 50.0–85.7 %), 0 exceptions, 0 contaminated trials, all 6 anchors 3/3 → **CONFIRM_NEEDED** on signal `sanitize-git-repo` (baseline 4/6 → 0/3); the confirmation run scored 4/7 and pooled the cell to 4/10 (one-sided Fisher p = 0.304 — not confirmed) → **gate WARN (0 FAIL / 1 WARN)** at pooled **71.9 %** vs the then-current v0.9.8 baseline 77.4 % (Δ −5.5 pts, CI −17.4…+7.1, McNemar p = 0.219), tokens/solved 1.09×, est. $0.0218/solved. Superseded by the k=6 re-seed bullet above (history row is now the k=6 job; Stage-2 confirm jobs are not history rows).
- **Core-v2 baseline re-seed on moca v0.9.8** (2026-12-27, `cab-core-v0.9.8-core2-baseline-20261227-145443-1352817`, commit `64f8095`, 84 trials at k=6, $1.37 reported spend, 1 `AgentTimeoutError`): the first job with the v0.9.8 `web.enabled` toggle active (D14) — **65/84 = 77.4 %** (95 % CI 64.3–88.1), 0 contamination. Gate vs the v0.9.5 schema-3 baseline: WARN (Δ +4.8 pts, CI −1.2…+11.9, McNemar p=0.50; `overfull-hbox` one-attempt slip 6/6→5/6; baseline-contamination WARN); accepted and seeded with `--update-baseline`; re-gate on itself PASS.
- **Authored-v1 all-arm round** (2026-12-24, `cab-authored-20261224-184408-94245`): 72/72 trials solved across moca v0.9.5, OpenCode 2.5.1, Pi 1.10.0 and Hermes v1.0.7 (6 cells × k=3 × 4 arms), 0 exceptions, $0.1052 reported; no adaptive top-up selected (0/6 cells). Every arm scores 100 % authored — the suite is saturated on this field — and the site's overall scores now include the authored component for all four arms.
- Earlier rounds (2026-10-11 … 2026-11-21: the Claude Code era, the 12-task subset, screening and truncation studies) are in [`archive/`](archive/README.md) — superseded, kept for provenance.

## References

- Live comparison — https://adeotek.github.io/coding-agent-bench/
- Harbor docs — https://docs.harborframework.com
- Terminal-Bench — https://www.tbench.ai (leaderboard: https://www.tbench.ai/leaderboard/terminal-bench/2.0)
- Custom agents guide — https://docs.harborframework.com/agents/custom-agents
- Uploading to the Hub: `harbor upload results/jobs/<job>`. Harbor redacts agent-env values in stored configs (verified on 0.25.0: the entry is stored as the reference `${OPENCODE_API_KEY}`; 0.24.0 wrote `oc_s****ifJ`), and redaction can keep a short prefix/suffix — review the job directory before sharing, or pass secrets at launch time (`--launch --one-off-secret`) instead of by `--ae`.
