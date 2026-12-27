# coding-agent-bench

Compare coding agents — **[moca](https://github.com/adeotek/moca)**, **OpenCode**, **Pi**, and **Hermes Agent** — on the same tasks, using [**Terminal-Bench 2.0**](https://www.tbench.ai/) through [**Harbor**](https://github.com/harbor-framework/harbor), the evaluation framework from the Terminal-Bench team.

Harbor runs every trial in a Docker container: it installs the agent CLI *inside* the task environment, hands it the task instruction, and scores the result with the task's own verifier. All four agents therefore run under identical task conditions, and the scores are comparable to the public Terminal-Bench leaderboard. Two sized instruments track the work — **core** (12 frozen cells, a moca release gate and version history) and **full** (the four-arm comparison) — plus a small **authored Go/.NET suite** run as its own local-only jobs and counted in the overall score.

**Live results: [adeotek.github.io/coding-agent-bench](https://adeotek.github.io/coding-agent-bench/)** — the summary, one page per run, the overall comparison and moca's History page, rebuilt on every run.

- **moca, OpenCode, Pi, Hermes Agent** run the same model (`opencode-go/deepseek-v4.1-flash` by default) through the OpenCode zen key — one variable, `OPENCODE_API_KEY`, for all four. Hermes has no built-in `opencode-go` route, so its arm pins the gateway explicitly (`base_url` = `https://opencode.ai/zen/go/v1`, OpenAI chat-completions format, key read as `OPENCODE_API_KEY`).
- Everything is pinned and re-runnable: Harbor version, each agent release, dataset version, and the rendered job config are all recorded.
- The comparison is published as a static site built from `site/` on [GitHub Pages](https://adeotek.github.io/coding-agent-bench/): a summary, one page per run, and an overall comparison across all runs. `scripts/bench.sh run` regenerates it after every run; `make site` does it by hand.
- Older material (the Claude Code era, the Ollama arm, superseded rounds and pre-registrations, one-off tooling) is kept under [`archive/`](archive/README.md) — not active, kept for provenance.

## Layout

```
agents/moca.py          Harbor integration (BaseInstalledAgent) for moca
agents/opencode_v2.py   Harbor integration for OpenCode v2 (@opencode/cli)
agents/hermes.py        Harbor Hermes adapter subclass (fixes its `hermes version` install check)
scripts/bench.sh        main entry point (setup | doctor | probe | dry-run | run | view | prune)
scripts/render_config.py renders the effective Harbor JobConfig JSON per profile
scripts/bench_report.py re-derives the report tables from results/jobs (runs|summary|matrix|steps|compare|json)
scripts/compare_arms.py paired multi-arm comparison from results/jobs: tables + SVG charts (make arms)
scripts/regress.py      core-v2 + authored-v1 two-stage release gate against docs/moca-baseline.json (schema 2)
scripts/topup_cells.py  adaptive top-up selector for a full/authored base job or pooled shards (second leg to k=10)
scripts/screen_cells.py candidate cells from a screen job (band/spread; watch/task-side excluded)
scripts/build_site.py   builds the static site in site/ from results/jobs (make site; run after every run)
scripts/probe-auth.sh   live 1-token credential probes (local binaries, scratch state)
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
docs/tb2-full-v2.txt         full-v2 frozen instrument: full-v1 + 14 screened candidate cells (41 rendered → 39 scoreable)
docs/topup-full-v2.txt        full-v2 adaptive top-up cells selected from the base round (22 cells; executed 2026-12-22/24)
docs/screen-2026-12-20.md    generated 51-cell screen report (moca + opencode, k=3) behind full-v2
docs/prereg-core-v1.md       pre-registration of core-v1 and the release-regression thresholds
docs/prereg-core-v2.md       pre-registration of core-v2 (frozen 2026-12-25): cell roles, two-stage gate, web policy, k=6 baseline
docs/prereg-full-v1.md       pre-registration of full-v1 (arms, top-up rule, delta = 5 pts)
docs/prereg-full-v2.md       pre-registration of full-v2 (task list + parity arm configuration, frozen 2026-12-21)
docs/authored-v1.txt         authored-v1 Go/.NET suite: 6 cells (3 Go, 3 .NET 11), frozen 2026-12-19
docs/prereg-authored-v1.md   pre-registration of authored-v1 (cells, k=3, top-up, composite arrangement)
docs/authored-v2.txt         authored-v2 Go/.NET suite (PROPOSED 2026-12-25): 6 v1 anchors + 7 new harder cells; freezes after the paid difficulty screen
docs/prereg-authored-v2.md   pre-registration (DRAFT) of authored-v2: cells, zero-spend calibration, screen criteria
docs/authored-tasks.json     provenance + audit records for the authored cells (failure class only)
docs/moca-baseline.json      accepted moca release baseline for the regression gate (once seeded)
docs/tb2-screen-candidates.txt the 51 measurable cells outside the 27-cell set (screen input)
docs/tb2-meta.json           task category + difficulty per cell (from each task's task.toml; powers the site's per-category score split)
docs/task-side.json          cells with a demonstrated verifier defect — excluded from every score
docs/task-notes.json         cells with a non-defect note (ambiguous prompt / known noise) — a curation aid, nothing is excluded automatically
docs/task-repairs.json       evidence for the repaired cells under tasks/repairs
docs/bench-2026-12-22-full-v2.md  full-v2 parity round write-up: base leg + adaptive top-up, final pooled outcome (2026-12-21/24)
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

Two frozen Terminal-Bench lists drive the sized instruments (`docs/prereg-core-v2.md`, `docs/prereg-full-v2.md`), plus the local authored suite:

| profile | list | cells | what it is for |
|---|---|---|---|
| `core` | `docs/tb2-core-v2.txt` | 14 (6 anchors + 8 signals) | moca release gate + version timeline (`AGENTS=moca`, ~1.6 h, ~$0.50 at k=3) |
| `full` | `docs/tb2-full-v2.txt` | 41 rendered → 39 scoreable | four-arm comparison milestone (all arms) |
| `all` | Terminal-Bench 2.0 | 89 | screening / audits (expensive: hours, GBs of images) |
| `authored` | `docs/authored-v1.txt` | 6 (3 Go, 3 .NET 11) | local-only Go/.NET suite, run for core and full |
| `subset` | Terminal-Bench 2.0 | `N_TASKS` (20) | legacy fixed-size subset |
| `audit` | `TASK_FILE` | — | Harbor oracle/nop pair (zero tokens) |

- **core** is the cheap, frozen release instrument: run it with `AGENTS=moca` on every moca release to gate against `docs/moca-baseline.json` (see Release gate below) and fill the History page. **core-v2 is frozen 2026-12-25**: it replaces `extract-elf` (ambiguous PIE prompt + solution-fetch magnet) with 6 anchors and 8 signals, and splits the gate in two stages so a noisy signal cell asks for confirmation instead of failing a release. (`mteb-retrieve` was swapped out before freezing for its 21.5 GB image; `torch-pipeline-parallelism` takes the slot.) It cannot resolve swings below ~20 pts at k=3; "no regression detected at core-v2 resolution" is its honest flat answer. `docs/tb2-core-v1.txt` stays frozen for the v0.9.2–v0.9.7 history.
- **full** is the milestone comparison arm set: all four agents, top-up rule from `docs/prereg-full-v2.md`. `full-v2` was frozen 2026-12-21 from the 51-cell screen (`docs/screen-2026-12-20.md`, 14 candidates ≥ 8 gate): full-v1 plus the 14 screened cells. `full-v1` stays the frozen stock-config baseline. `full-v2` runs the **parity contract** (same model, `ZEN_EFFORT=low`, permissive execution, a 250 step/turn cap wherever the adapter exposes one, all built-in code tools exposed, no optional packages/MCP/skills provisioned; native skills/web/MCP/prompt differences are declared residuals in `docs/prereg-full-v2.md` and `docs/plans/2026-12-21-agent-parity.md`). New renders also run `WEB_POLICY=disabled` (below). Stock results already in `results/jobs/` were rendered before these contracts and stay labeled stock. `all` is the 89-cell registry for screening and audits.
- **authored** runs the Go/.NET suite (below) as its own local dataset job, never mixed into a `terminal-bench` job — once per core, once per full.
- Runs take **hours**, not minutes at `N_CONCURRENT=2`; API cost is real. All comparison profiles default to **`N_ATTEMPTS=3`** because one attempt is one draw from a cell's own rate — set `N_ATTEMPTS=1` only for a wiring check, and expect `bench_report.py matrix` to refuse the job.
- Prefer a **fixed task list** for comparability across runs: `TASK_FILE=docs/tb2-core-v1.txt make dry-run ARGS=core` (TASK_FILE overrides any profile's list, and is how top-ups and screens are run). `TASK_NAMES=a,b` narrows a frozen-list profile (`core`/`full`/`authored`) to a subset of its own list — that is how a Stage-2 confirmation run re-measures only the flagged signal cells.

```bash
make core           # core-v2 instrument (14 cells × 3 attempts; moca release gate)
make full           # full-v2 comparison instrument (41 rendered cells × 3 attempts)
make authored       # authored-v1 Go/.NET cells (local-only; 6 × 3 attempts)
make release        # core then authored — the two release-gate inputs (D12)
make all            # all 89 Terminal-Bench 2.0 tasks (expensive)
make subset         # legacy: first N_TASKS tasks (default 20) × 4 agents
```

`make release` runs the two jobs a moca release is made of (`cab-core-*` and `cab-authored-*`): one dataset per Harbor job, so the local `tasks/authored` run is never merged into a `terminal-bench@2.0` job. For a specific release pass the version and label: `AGENTS=moca MOCA_VERSION=v0.9.3 JOB_LABEL=v0.9.3 make release`.

### Authored suite — Go/.NET cells (local-only)

Next to the five older generic authored tasks, `tasks/authored/` holds **authored-v1**, a six-cell synthetic Go/.NET suite (`docs/authored-v1.txt`; provenance in `docs/authored-tasks.json` — failure classes only, generic `example.test/*` modules and projects). It is executed for **both** instruments as separate `authored` jobs, appears in its own table/section on the site, and **enters each arm's overall score** — but is never mixed into a Terminal-Bench job and **never quoted as terminal-bench numbers**:

| cell | lang | failure class it targets |
|---|---|---|
| `goos-suffix-trap` | Go | a GOOS filename suffix silently excludes a runtime-selected classifier from the Linux build while the Windows cross-build stays green |
| `lockfile-single-writer` | Go | lock file unlinked on release → a waiter on the old inode and a newcomer on a fresh inode lock different files |
| `casefold-relative-path` | Go | Unicode case-fold length mismatch slicing the tail (`İ`, `ẞ`, Kelvin sign) |
| `dotnet-pack-staticwebassets` | .NET 11 | compile-only build pass + `pack --no-build` drops `staticwebassets/` and `build/` from an RCL nupkg while pack reports success |
| `dotnet-culture-invariant-report` | .NET 11 | culture-dependent formatting/parsing; positive-only visible tests pass under sv-SE / ar-SA / de-DE |
| `dotnet-stale-test-gate` | .NET 11 | `dotnet test --no-build` re-runs a stale test assembly green after a failed build |

```bash
make authored                               # all arms, authored-v1 (local dataset)
AGENTS=moca JOB_LABEL=v0.9.3 make authored  # the release-gate authored leg
./scripts/audit-local.sh tasks/authored     # oracle/nop audit (zero tokens)
```

Every cell passes the local oracle/nop audit (`oracle = 1.0`, `nop = 0.0`) before commit; `docs/authored-tasks.json` records the audit job, base-image digest and mutation check per cell. The `authored` profile renders `dataset.path = tasks/authored` + `docs/authored-v1.txt` by default; `LOCAL_TASKS` still overrides it. The older five generic tasks (`idempotent-migrations`, `fix-flaky-suite`, `bisect-culprit`, `csv-normalizer`, `safe-cleanup`) remain in the directory for audits but are not part of `authored-v1`.

**authored-v2 (shelved 2026-12-26; never frozen).** Seven harder cells — `go-shutdown-leak`, `go-race-cache`, `go-cron-schedule`, `go-ledger-invariants` (Go) and `dotnet-di-captive-dependency`, `dotnet-cancellation-propagation`, `dotnet-msbuild-incremental-target` (.NET 11) — were authored 2026-12-25 next to the six v1 cells in `docs/authored-v2.txt` (`docs/prereg-authored-v2.md`). Screen #1 (k=3, four arms, 13 cells) saturated at 156/156, so all seven were hardened 2026-12-25 (stricter multi-invariant contracts; `go-error-contract` replaced by `go-cron-schedule`); screen #2 (`cab-authored-authored-v2-screen2-20261226-115129-3741696`, 145/156, 0 contamination) traced **every failure to two verifier defects** (hidden helper-name collision; hidden-test submit/Close race) — both fixed (`6d1b66a`) and re-audited (oracle 1.0 / nop 0.0 + mutation control each), leaving all seven at **3/3 on every arm**: no cell meets the 30–80 % band. **Decision (b)+(c): the seven hardened cells are dropped from the authored instrument and parked in `tasks/authored/` as audit-green regression assets; `authored-v1` stays the authored instrument; a future `authored-v3` may target harder failure classes.** `docs/authored-v2.txt` is never frozen and the `authored` profile keeps rendering `docs/authored-v1.txt`.

**Authored-v1 all-arm round (2026-12-24):** `cab-authored-20261224-184408-94245` — 72/72 trials solved across moca v0.9.5, OpenCode 2.5.1, Pi 1.10.0 and Hermes v1.0.7 (6 cells × k=3 × 4 arms), 0 exceptions, $0.1052 reported; no adaptive top-up selected (0/6 cells). Every arm scores 100 % authored, so the suite is saturated on this field; the site's overall scores now include the authored component for all four arms.

### Overall score

An arm's **overall** score (D11) is the mean of the per-cell pass rates over the **union** of its scoreable Terminal-Bench cells and its authored-v1 cells, at **equal weight per cell** (`tb2:<task>` / `authored:<task>`). The authored share is 6/(N+6) by construction — 33.3 % in core (12+6), 18.2 % in full-v1 (27+6), 13.3 % in the 39-cell full-v2 (39+6) — fixed by the frozen lists, never re-weighted after seeing outcomes. Both components (`TB2 x %` and `authored y %`) are always shown next to the overall; the TB2-only figure stays the one comparable to published Terminal-Bench numbers, and the overall is a descriptive bench score — not a Terminal-Bench claim. The pairwise correctness verdict + CI + McNemar are computed on the same weighted union. An arm with no authored job for its version shows `authored run missing`, never a TB2-only number as the overall.

### Verdicts

One shared rule (`verdict()` in `scripts/compare_arms.py`, imported by `scripts/build_site.py`) labels correctness differences, with **δ = 5 pts** pre-registered:

- **better / worse** — 95 % paired task-bootstrap CI (2000 resamples, seed 20261217) excludes 0 **and** exact McNemar on majority-flip cells has p < 0.10;
- **on par** — CI inside ±5 pts;
- **undetermined (underpowered)** — anything else (rendered as an `undetermined (underpowered)` muted chip).

A difference whose CI includes zero is not a finding. Secondary axes (tokens ratio, median-time ratio) keep their own rule: CI excluding 1.0 **and** ≥ 20 % separation. `--delta-equiv` overrides δ (sensitivity check only).

### History page

`site/history.html` is moca's release timeline, **instrument-aware**: one row per (version, core instrument) with the overall score + 95 % CI, the `TB2 core` and `authored` components, tokens/solved, median/p90 agent time and links to the two run pages, plus a line + CI-whisker SVG trend. A job's instrument comes from its frozen task list (`core-v1` 12 cells, `core-v2` 14 cells; unrecognised sets are labelled `core`), `core-v1` and `core-v2` rows never pool, and a Stage-2 `-confirm` subset job is skipped (it re-measures a cell, it is not a release). A version missing either job is marked `incomplete`; the page states that core cannot resolve below ~20 pts at k=3.

### Release gate

A moca release is two slots from the same repo commit — a `core` slot (one `cab-core-*` job, or a `+`-pooled set such as base + Stage-2 confirmation) and one `cab-authored-*` job — gated against `docs/moca-baseline.json` (schema 2, seeded at k ≥ 6 per core cell):

```bash
AGENTS=moca MOCA_VERSION=v0.9.8 JOB_LABEL=v0.9.8 ./scripts/bench.sh run core -y --max-retries 1
AGENTS=moca MOCA_VERSION=v0.9.8 JOB_LABEL=v0.9.8 ./scripts/bench.sh run authored -y --max-retries 1
make regress ARGS="<core-job> <authored-job>"   # PASS / WARN / CONFIRM_NEEDED / FAIL
make site
```

`scripts/regress.py` (exit 1 FAIL, **3 CONFIRM_NEEDED**, 0 PASS/WARN, 2 refusal) applies the two-stage rules fixed in `docs/prereg-core-v2.md`. **Stage 1** (`core` at k=3): an **anchor** or **authored** cell fails immediately on rate < 2/3 where the baseline is ≥ 80 %, or a ≥ 2-attempt drop (expected = `floor(k × baseline rate)`); a one-attempt slip is a WARN. A **signal** cell with a ≥ 2-attempt drop at k < 6 is not a FAIL: it emits **CONFIRM_NEEDED (exit 3)** and prints the exact Stage-2 command (`TASK_NAMES=<flagged> N_ATTEMPTS=7 AGENTS=moca JOB_LABEL=<version>-core2-confirm ./scripts/bench.sh run core`) plus the pooled re-gate line. **Stage 2** pools the base and confirmation jobs (`make regress ARGS="<core-job>+<confirm-job> <authored-job>"`, k=10): a signal cell FAILs only when a one-sided Fisher exact test vs the baseline cell has p < 0.05 **and** the rate dropped ≥ 25 pts, or it hits 0/10 where the baseline was ≥ 50 %; otherwise the drop is a WARN. Always FAIL: unfinished job, any new exception class > 10 % of scored trials, timeout rate > baseline + 10 pts, score drop with CI upper ≤ 0 and McNemar p < 0.10 (per instrument and overall), `tokens/solved > 1.25×` **and** paired per-task median token ratio CI lower > 1.10×, p90 agent time > 1.5× baseline, and **any contaminated candidate trial**. WARN also covers tokens/solved or median-time ratio 1.10–1.25×, fresh input tokens/solved or estimated $/solved > 1.25×, a confirmation-sample signal drop that does not pass Fisher, an overall drop with p ≥ 0.10, and a contaminated baseline. Refusals (exit 2): wrong slots, a baseline schema ≠ 2 (the core-v1 schema-1 baseline cannot gate core-v2), `model`/`effort`/`web_policy` mismatch between baseline and candidate, task-list sha/tasks mismatch, jobs from different repo commits, or a baseline seed with any core cell below k=6.

A baseline is seeded at **k = 6** per core cell (one `N_ATTEMPTS=6` job, or two pooled k=3 jobs) and records per-cell rates, medians, fresh tokens, estimated cost, roles, model/effort/`web_policy` and `schema: 2`. Seed or update it only on acceptance — explicit, in the same PR as the release:

```bash
N_ATTEMPTS=6 AGENTS=moca MOCA_VERSION=v0.9.8 JOB_LABEL=v0.9.8 ./scripts/bench.sh run core
python3 scripts/regress.py <core-job> <authored-job> --baseline docs/moca-baseline.json --update-baseline
```

**Web policy.** `WEB_POLICY=disabled` is the default for every rendered job: OpenCode and Hermes receive Harbor's shared `disable_web_search` option (OpenCode writes `permission: {websearch, webfetch}: "deny"` into `opencode.json`; the Hermes subclass writes `agent.disabled_toolsets: [web, browser]` into `config.yaml`), and Pi ships no native web tool (its `default_tools` whitelist refuses a web/browser name). **moca v0.9.7 has no config or CLI switch for its built-in `web` tool** — the moca arm keeps live web access, a declared residual; `MocaOptions` refuses `disable_web_search=true` rather than pretending, the renderer warns when moca is selected, and the guard is detection (`make contamination` + the gate's FAIL on any contaminated trial). `WEB_POLICY=default` is the recorded escape hatch for reproducing legacy runs.

### Viewing results

```bash
make site           # rebuild the static comparison site in site/ from results/jobs (no spend)
make contamination  # audit results/jobs/ agent transcripts for remote benchmark-solution lookups (no spend)
make view           # Harbor's web viewer over results/jobs (localhost only)
make net-view       # same viewer bound to 0.0.0.0 (network access — mind your firewall; the viewer is unauthenticated)
```

`scripts/audit_contamination.py` (`make contamination`) scans each trial's `agent/` logs for remote benchmark-solution/test URLs (`solution/solve.sh`, `tests/test_outputs.py`, and Terminal-Bench repository URLs; standalone canary strings in `/app` starter files are ignored). `docs/model-pricing.json` provides standardized token pricing so `compare_arms.py` and `build_site.py` display estimated `$/solved` (`~$… est.`) for harnesses that report `$0.00`, alongside fresh-input and cache-hit percentages.

`make site` (also run automatically at the end of every `bench.sh run`) writes the site:

- `site/index.html` — the **summary**: moca vs OpenCode, Pi and Hermes on each agent's latest release, with a table, the **overall score** (TB2 ∪ authored-v1 cells, equal weight per cell, components always shown), a **bench score** (100 points divided across the axes: correctness 50, speed 25, token efficiency 25 — see [Scoring](#scoring-on-the-site)), a per-task-category correctness split, a solve-rate chart and a tokens/solved chart, the **Authored Go/.NET cells section** (per-cell table + authored-only totals, local-only), **verdict chips** (`better` / `worse` / `on par (±5 pts)` / `undetermined (underpowered)`), plus a pairwise table vs baseline (paired per cell: Δ score + task-bootstrap CI + exact McNemar) and a card for any arm not yet measured;
- `site/overall.html` — the **overall comparison** compiled from every comparison and authored run in `results/jobs` (all versions pooled per agent), same tables, scoring, authored section and charts;
- `site/history.html` — moca's **release timeline by core instrument**: one row per (version, core-v1/core-v2) (overall, TB2 core, authored, tokens/solved, median/p90, run links) with a CI trend chart; instruments never pool, `-confirm` subset jobs are skipped, incomplete versions are marked;
- `site/runs.html` + `site/runs/<job>.html` — every run (comparison, core, authored, smoke) with its own summary, per-task table and two charts;
- `site/` is committed; the job store is not, so the pages are the published record. Pushing to `main` deploys `site/` to GitHub Pages via `.github/workflows/pages.yml` — the live site is <https://adeotek.github.io/coding-agent-bench/>.

Job outputs live under `results/jobs/<job-name>/`: per-trial agent logs (`agent/moca.txt`, `agent/moca-session.jsonl`, `opencode.txt`, `pi.txt`, `hermes.txt`), verifier output, and reward. Handy extras: `harbor job list`, `harbor analyze <job>`.

moca's token/cost usage is backfilled by the adapter from its session JSONL, so the viewer and job metrics show it next to the other agents.

## Knobs (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `ZEN_MODEL` | `opencode-go/deepseek-v4.1-flash` | model for moca, OpenCode, Pi and Hermes |
| `ZEN_EFFORT` | `low` | reasoning effort pinned for all four arms in the parity contract (moca `modelEffort`, OpenCode `build.reasoningEffort`, Pi `--thinking`, Hermes `agent.reasoning_effort`); one of `off,minimal,low,medium,high,xhigh,max` — validated at render; moca pins below v0.7.11 predate the key and drop it, Hermes spells `off` as `none` |
| `WEB_POLICY` | `disabled` | `disabled` turns off native web search/fetch where the agent exposes a switch (OpenCode/Hermes `disable_web_search`; Pi has none; moca v0.9.7 has no switch — declared residual, render warns); `default` leaves the arms untouched (legacy reproduction). Recorded in the manifest knobs and checked by `regress.py` |
| `MOCA_VERSION` | `v0.9.7` | pinned moca release package (latest; the accepted gate baseline is v0.9.5 in `docs/moca-baseline.json`) |
| `MOCA_MAX_STEPS` | `250` | shared step/turn cap of the parity contract: moca `context.maxSteps` (moca's own default is 40), OpenCode `build.steps`, Pi `max_turns`, Hermes `agent.max_turns` (cap semantics differ; declared residual) |
| `MOCA_MODE` | `yolo` | moca permission mode, rendered into the job config (v0.7.2 made `auto` moca's default) |
| `JOB_LABEL` | — | optional slug inserted into the job name (`cab-<profile>-<label>-<stamp>-<pid>`) so single-agent arms are distinguishable in the store |
| `OPENCODE_VERSION` | `2.6.7` | pinned OpenCode release (npm `@opencode/cli`) |
| `PI_VERSION` | `1.11.0` | pinned Pi release (npm `@earendil-works/pi-coding-agent`) |
| `HERMES_VERSION` | `v1.1.0` | pinned Hermes Agent release (installed by the `agents/hermes.py` adapter from `NousResearch/hermes-agent` at that tag) |
| `HERMES_BASE_URL` | `https://opencode.ai/zen/go/v1` | the gateway the Hermes arm is pointed at (Hermes has no built-in `opencode-go` route) |
| `N_TASKS` | `20` | legacy `subset` size |
| `TASK_NAMES` | — | comma-separated task names: overrides `N_TASKS` in `subset`; narrows a frozen-list profile (`core`/`full`/`authored`) to a subset of its own list (Stage-2 confirmation runs) |
| `N_CONCURRENT` | `2` | concurrent trials (raise on a bigger machine) |
| `N_ATTEMPTS` | `3` | attempts per task × agent — 3 for `subset`/`core`/`full`/`all`/`authored`, 1 for `smoke`/`audit`; a per-cell verdict needs ≥3 (see [Determinism](#determinism-and-the-instrument-s-floor)) |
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
watch-list filter is bypassed (a repaired cell usually sits on it). The `authored` profile defaults to
this local dataset for `tasks/authored` (`docs/authored-v1.txt`). **The local-only rule is per dataset,
not per directory**: `repairs/` and the older generic authored tasks stay local-only audit material
(never mixed into a registry sweep, never quoted as Terminal-Bench numbers); the **authored-v1 Go/.NET
suite** also runs as its own separate `authored` jobs and is **included in the overall score** (D8/D11,
own site section/table) — it is still never merged into a `terminal-bench@2.0` job and never quoted as a
Terminal-Bench number.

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
  `dotnet-stale-test-gate`). Each is oracle-green and nop-red; the authored-v1 cells and their audit
  records are frozen in `docs/authored-v1.txt` / `docs/prereg-authored-v1.md` / `docs/authored-tasks.json`.
  `tasks/authored/` also holds the seven authored-v2 cells (`docs/authored-v2.txt`, **SHELVED** — see
  the authored section above): `go-shutdown-leak`, `go-race-cache`, `go-cron-schedule`,
  `go-ledger-invariants` (23-file, seven-package ledger spec + concurrency adherence),
  `dotnet-di-captive-dependency`, `dotnet-cancellation-propagation`,
  `dotnet-msbuild-incremental-target` — all oracle-green / nop-red with a mutation control each
  (hardened 2026-12-25; screen #2's failures were verifier defects, fixed, leaving all seven 3/3 on
  every arm). They are **parked as audit-green regression assets**, not part of the authored
  instrument; `authored-v1` remains the instrument and a future `authored-v3` may target harder
  failure classes.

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

## Reports

The benchmark's report artifact is the static site in [`site/`](site/index.html), published at [adeotek.github.io/coding-agent-bench](https://adeotek.github.io/coding-agent-bench/) — regenerated by `scripts/build_site.py` (automatically at the end of every `bench.sh run`, or `make site`) and deployed to GitHub Pages from `main`. Every number in it is re-derived from `results/jobs/`; never hand-edit `site/`.

### Scoring on the site

Two things sit side by side on the pages, and they answer different questions:

- **Correctness (the pre-registered score)** — the mean of the per-cell pass rates over the
  scoreable cells (cells in `docs/task-side.json` are excluded, a trial with no verdict leaves its
  cell's denominator), with a 95 % task-bootstrap CI. For an arm with an authored-v1 job, the
  **overall** correctness score is the equal-weight union of its TB2 and authored cells (D11), with
  the TB2-only and authored-only components always shown; the pairwise table tests the same union
  with the shared `verdict()` rule (better / worse / on par ±5 pts / undetermined). This is the
  number the pairwise table tests (Δ + CI + exact McNemar on majority flips) — the statistical
  claim lives there.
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

Current pins (see [Knobs](#knobs-env)): Harbor 0.25.0 · moca v0.9.7 · OpenCode 2.6.7 · Pi 1.11.0 · Hermes Agent v1.1.0 · dataset `terminal-bench@2.0`, full-v2 comparison set (41 rendered → 39 scoreable cells). `docs/moca-baseline.json` is the schema-2 `core-v2` baseline, seeded 2026-12-26 at k=6 on moca v0.9.5 (`cab-core-v0.9.5-core2-baseline-20261225-231936-3100343` + `cab-authored-v0.9.5-core2-baseline-20261225-230932-2988054`): TB2 72.6 %, authored 100.0 %, overall 80.8 %, k_min 6, with 3 contaminated moca trials recorded (WARN; two passing on `torch-pipeline-parallelism`); `docs/tb2-core-v2.txt` is frozen 2026-12-25.

- `make doctor` validates docker, Harbor, the adapter import (with its default pin and key variable) and credential presence; it also reads the provider's `/models` catalog and warns when `ZEN_MODEL` is not listed there — moca ≥ v0.7.10 validates the configured model against its discovered list, so a retired id must be caught before a sweep, not during one.
- `--dry-run` validates all four arms (smoke = 4 trials; subset = 4 agents × 20 tasks × 3 attempts).
- **Pins refreshed 2026-12-24** to moca v0.9.7, OpenCode 2.6.7, Pi 1.11.0 and Hermes Agent v1.1.0. Four-arm smoke `cab-smoke-20261224-205952-637773` returned reward 1.0, non-zero tokens and the expected recorded versions for all four arms (moca 13,967 in / 361 out, OpenCode 12,509 / 76, Pi 4,588 / 108, Hermes 21,308 / 83).
- The 2026-12-17 round put moca v0.9.2, Pi 1.10.0 and OpenCode 2.5.1 on `opencode-go/deepseek-v4.1-flash`, 27 cells × 3 attempts; it is summarised on the site (write-up in `docs/`). The local Ollama arm of that round is archived and excluded from the site.
- **Hermes Agent v1.0.7** joined the same 27-cell set on 2026-12-19 ([`docs/bench-2026-12-19-hermes-arm.md`](docs/bench-2026-12-19-hermes-arm.md)): 65/75 scoreable trials = **86.7 %** (95 % CI 73.3–97.3), 0 exceptions, 408 k tokens / solved. Not pre-registered (an extension of the 2026-12-17 round); all arms remain within noise of each other (every pairwise CI includes 0), and the site's Summary, Overall and Runs list the arm.
- **Core-v1 + authored-v1 release runs** (2026-12-19/20, moca, one `core` + one `authored` job per release, 162 trials, 0 exceptions, $1.35 reported spend): v0.9.2 → TB2 29/36 = **80.6 %**, authored 18/18, overall **87.0 %** (seeded as the baseline); v0.9.3 → TB2 30/36 = **83.3 %**, authored 18/18, overall **88.9 %** — gate **FAIL** (`pytorch-model-cli` 2/3 → 0/3), not accepted, baseline unchanged; v0.9.5 → TB2 32/36 = **88.9 %**, authored 18/18, overall **92.6 %** — gate **WARN** (0 FAIL / 2 WARN: median agent time 1.13×; authored tokens/solved 1.22×), accepted; [`docs/moca-baseline.json`](docs/moca-baseline.json) is now v0.9.5. All three rows are on `site/history.html`.
- **Core-v1 gates for moca v0.9.6 and v0.9.7** (2026-12-24, pins commit `9a5c799`; one `core` + one `authored` job each, 108 trials, driver rc=0, $0.9092 reported spend): v0.9.6 → TB2 **80.6 %** (28/36 solved, 7 zero, 1 `torch-tensor-parallelism` `VerifierTimeoutError` no-verdict), authored 18/18, overall **87.0 %** — gate **FAIL** (**2 FAIL**: `dna-assembly` and `pytorch-model-cli` 2/3 → 0/3; **2 WARN**); v0.9.7 → TB2 **86.1 %** (31/36), authored 18/18, overall **90.7 %** — gate **FAIL** (**1 FAIL**: `extract-elf` 3/3 → 1/3; **4 WARN**). Baseline remains **v0.9.5**; both rows are on `site/history.html`.
- **Authored-v1 all-arm round** (2026-12-24, `cab-authored-20261224-184408-94245`): 72/72 trials solved across moca v0.9.5, OpenCode 2.5.1, Pi 1.10.0 and Hermes v1.0.7 (6 cells × k=3 × 4 arms), 0 exceptions, $0.1052 reported; no adaptive top-up selected (0/6 cells). Every arm scores 100 % authored — the suite is saturated on this field — and the site's overall scores now include the authored component for all four arms.
- Earlier rounds (2026-10-11 … 2026-11-21: the Claude Code era, the 12-task subset, screening and truncation studies) are in [`archive/`](archive/README.md) — superseded, kept for provenance.

## References

- Live comparison — https://adeotek.github.io/coding-agent-bench/
- Harbor docs — https://docs.harborframework.com
- Terminal-Bench — https://www.tbench.ai (leaderboard: https://www.tbench.ai/leaderboard/terminal-bench/2.0)
- Custom agents guide — https://docs.harborframework.com/agents/custom-agents
- Uploading to the Hub: `harbor upload results/jobs/<job>`. Harbor redacts agent-env values in stored configs (verified on 0.25.0: the entry is stored as the reference `${OPENCODE_API_KEY}`; 0.24.0 wrote `oc_s****ifJ`), and redaction can keep a short prefix/suffix — review the job directory before sharing, or pass secrets at launch time (`--launch --one-off-secret`) instead of by `--ae`.
