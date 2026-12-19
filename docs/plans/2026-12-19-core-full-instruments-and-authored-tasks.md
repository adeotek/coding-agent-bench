# Core/full instruments, version history and authored Go/.NET cells — implementation plan

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Status:** DRAFT rev. 2 — plan only. No code, list or doc outside this file has been changed; awaiting
approval (and the Hermes subset arm `cab-subset-hermes-20261219-121608-260489` must finish first).
Rev. 2 (2026-12-19): authored cells are executed for **both** core and full as separate jobs, their
results are shown in a dedicated site section, and each agent's **overall score includes them**
(§2.3, D8/D11, §4, Tasks 3.2/3.3, 6.7). Weighting confirmed 2026-12-19: D11 option A, equal per cell.

**Goal:** Turn the bench into two sized instruments for its three jobs — a fast `core` set that tracks
moca release-to-release and gates regressions, and a powered `full` set that answers "is moca better,
worse, or on par" against OpenCode/Pi/Hermes — with per-axis verdicts (correctness, tokens, time),
a History page per moca version, and a small authored suite of Go/.NET coding-debugging tasks distilled
from real failure classes this project's own history surfaced (reproduced as generic, synthetic fixtures).
The authored cells run with both instruments (own jobs, own dataset) and count towards the overall
score of every arm; they are never reported as terminal-bench numbers.

**Architecture:** Three frozen task-list files drive the new `render_config.py` profiles (`core`, `full`,
`authored`) while `all` (the old `full`: all 89) and `audit` stay infrastructure. Stats stay where they
are — `compare_arms.py` owns the estimator, the verdict and the component merge, `build_site.py` imports
it instead of re-implementing readings, `bench_report.py` owns trial parsing. A new `regress.py` gates a
release (core + authored jobs) against a committed baseline; a new `history.html` plot reads the paired
core/authored jobs; `topup_cells.py` produces the second leg of a `full` round (extra attempts only
where the arms disagree) for both the TB2 and the authored job; `screen_cells.py` derives the candidate
cells for `full-v2` from a screen job.

**Tech Stack:** Python 3 stdlib (repo rule), Harbor 0.25.0 (pinned), bash, Docker, Go 1.24 toolchain
(images for authored cells), .NET 11 SDK (images for authored cells).

---

## 0. Decision register (proposed defaults — confirm or change before Phase 0 commits)

| # | Decision | Proposed default | Why |
|---|---|---|---|
| D1 | core list | 12 cells: 5 anchors + 7 signal (table in §2.1) | spans all 8 categories; 36 trials ≈ 1.4–1.9 h per arm |
| D2 | core attempts | k=3 | matches the existing min-attempts contract (bench_report refuses n=1) |
| D3 | full-v1 list | byte-identical to `docs/tb2-comparison-27.txt` | existing 2026-12-17/19 rounds are full-v1 runs; no retroactive version claim |
| D4 | full-v2 | screen the other 51 measurable cells, add cells in the 0.2–0.8 band to ~35–40 total | see §2.2; expands only after screening |
| D5 | equivalence margin δ | 5 pts on correctness (pre-registered) | the smallest difference anyone would act on; current CI is ±8–10 |
| D6 | verdict rule | better/worse = CI excludes 0 **and** McNemar p < 0.10 (the house bar in `reading()`); on par = CI inside ±δ; else undetermined | keeps one bar across the repo; no new p-threshold |
| D7 | `full` base | k=3 then adaptive top-up to k=10 on discordant/mixed cells | buys precision only where the verdict moves |
| D8 | authored suite | 6 cells (3 Go, 3 .NET), local-only dataset, run as its own `authored` jobs for **both** core (moca) and full (all arms); never inside a TB2 job and never labelled terminal-bench | separated at the job/dataset level, as the local-only rule requires; user directive 2026-12-19 |
| D9 | `subset` profile | kept, deprecated (reproduces old rounds) | history stays reproducible |
| D10 | site summary/overall | TB2 arms (full/subset) + authored arms paired by agent/version; `core` → History; `all` → hidden; authored results get their own section/table | screens are not comparisons; authored must be visible but never read as TB2 |
| D11 | overall score | **decided (option A, user 2026-12-19)**: per agent = mean of per-cell pass rates over the **union** of scoreable full-v2 TB2 cells and authored-v1 cells, **equal weight per cell** — authored share = 6/(N+6): 33.3 % in core (12+6), 18.2 % in full-v1 (27+6), ≈13.6 % in full-v2 (38+6); CI + McNemar on the same weighted per-cell values; TB2-only and authored-only always shown as components | no arbitrary constant; every task is one observation (same rule as TB2's own score); keeps full-v2 resolution (±8.4 → ±7.8 pts illustrative halfwidth vs ±11.3 for 50/50) |
| D12 | release run shape | two jobs per release: `cab-core-…` (TB2) + `cab-authored-…` (authored, moca); the gate takes both | one Harbor job = one dataset; keeps TB2 rows clean |

---

## 1. Where the bench stands (measured evidence, 2026-12-19)

These are the numbers every later claim in this plan rests on. Recompute the per-cell rates with
`python3 scripts/bench_report.py matrix <jobs…>` and the paired CIs with `python3 scripts/compare_arms.py`
(bootstrap seed 20261217, 2000 resamples in `compare_arms.py`, 4000 for the 12-cell widths quoted here)
over the jobs named below.

- **Job store today:** `results/jobs` has the five-arm 2026-12-17 round (moca off/on, OpenCode + top-up,
  Pi), four smokes, and the running Hermes subset arm
  (`cab-subset-hermes-20261219-121608-260489`, 39/81 trials, 33 solved, 13.7 M tokens, 0 exceptions at 14:22).
- **Task set:** `docs/tb2-comparison-27.txt` holds **28 names**; `build-cython-ext` is dropped at render by
  `docs/tb2-watch.txt` → **27 cells rendered**; **3 cells are task-side** in `docs/task-side.json`
  (`configure-git-webserver`, `filter-js-from-html`, `build-cython-ext`), 2 of them remain in the rendered
  set → **25 scoreable cells**.
- **Where the signal is:** of the 25 scoreable cells, **17 have every arm at ≥ 2/3** (saturated) and
  **8 carry a cross-arm spread ≥ 1/3**: `db-wal-recovery`, `dna-assembly`, `dna-insert`, `gcode-to-text`,
  `large-scale-text-editing`, `pytorch-model-cli`, `sanitize-git-repo`, `torch-tensor-parallelism`.
  No cell is a unanimous failure. Most trials are spent where nobody's verdict can change.
- **Resolution today (25 cells, k=3, task-bootstrap seed 20261217):** moca-on − moca-off = **+4.0 pts
  [−1.3, +9.3]** (width 10.7); Pi − moca-off = **−2.7 [−10.7, +5.3]** (width 16.0). Every pairwise CI
  includes 0.
- **A 12-cell core candidate at k=3** (the §2.1 list): moca-on − off = +8.3 [−2.8, +19.4] (width 22.2);
  Pi − off = −2.8 [−19.4, +13.9] (width 33.3). Its scores track order but can only detect catastrophic
  moves — which is exactly its job. Scores on the candidate core: moca-off 77.8 %, moca-on 86.1 %,
  OpenCode 77.8 %, Pi 75.0 % (vs full-25 81.3 / 85.3 / 84.0 / 78.7).
- **Measured cost/time:** moca-off 81 trials in 3.14 h ≈ $1.02; moca-on 3.05 h; Pi 3.69 h ~$0.98;
  OpenCode 6.75 h for 81 + 4.80 h for the 33-trial top-up; Hermes ≈ 3.2 min/trial wall at
  `N_CONCURRENT=2` (install ~4–5 min per container).

---

## 2. The instruments

### 2.1 `core-v1` — release gate and version timeline (`docs/tb2-core-v1.txt`)

Frozen 12 cells; **roles are machine-readable** (`name role` lines; `render_config.py` already reads
`line.split()[0]`, so the second token is free metadata for `regress.py`):

```
# docs/tb2-core-v1.txt — core-v1, frozen 2026-12-19. Change = new version file, never a hand edit.
# Rule: core runs on every moca release (AGENTS=moca) and gates it; core cannot resolve <~20 pt
# swings at k=3 — verdicts live in full rounds, core says "no regression detected at core-v1
# resolution" or names the broken cell.
# anchors: every arm passes today (≥2/3); a dip is a red flag, not a signal
fix-git anchor
mailman anchor
password-recovery anchor
multi-source-data-merger anchor
overfull-hbox anchor
# signal: cells where arms differ today (rate spread ≥ 1/3 across the five arms)
extract-elf signal
large-scale-text-editing signal
pytorch-model-cli signal
sanitize-git-repo signal
dna-assembly signal
db-wal-recovery signal
torch-tensor-parallelism signal
```

- **Size/timing:** 12 × 3 = 36 trials/arm; moca ≈ 1.4 h, ~$0.45; Pi ≈ 1.6 h; Hermes ≈ 1.9 h; OpenCode ≈ 3 h.
- **Who runs it:** moca only per release (`AGENTS=moca JOB_LABEL=v<version>`); all arms on demand when a
  cheap cross-check is wanted (`AGENTS=""`).
- **Coverage check (test):** all 8 categories in `docs/tb2-meta.json`, no watch/task-side cells,
  every name in `docs/tb2-measurable.txt`.

### 2.2 `full-v1` → `full-v2` — the comparison instrument

- **`full-v1` (`docs/tb2-full-v1.txt`)**: byte-identical content to `docs/tb2-comparison-27.txt`
  (28 names incl. `build-cython-ext`, dropped at render), frozen 2026-12-19. Existing rounds and the
  Hermes arm are full-v1 runs; their history stays comparable.
- **Screening (Phase 4):** the 51 measurable cells not in the 27
  (`docs/tb2-measurable.txt` − `docs/tb2-comparison-27.txt`) at k=3 with `moca` and one competitor
  (`opencode`), sharded, images pruned between shards. Est. 2 arms × 51 × 3 = 306 trials, ~12–16 h,
  ~$4–5. Shard command: `TASK_FILE=docs/tb2-screen-candidates.txt AGENTS=moca,opencode ./scripts/sharded_run.sh subset 4`.
- **`full-v2` (`docs/tb2-full-v2.txt`, `docs/prereg-full-v2.md`)**: full-v1 cells + screened cells whose
  per-cell rate is in **0.2–0.8 for either arm** (or spread ≥ 1/3 between them), balanced across
  categories, excluding watch/task-side, capped at **~36–40 cells**. `PROFILE_TASK_LISTS["full"]` bumps
  to v2 in the same commit (new file, not an edit of v1).
- **Adaptive top-up (D7):** after the base full round (k=3 per arm), top-up only cells where any arm is
  mixed (0 < rate < 1) OR two arms sit on opposite sides of 0.5 OR the cell had a no-verdict trial.
  Top-up to total k=10 per selected cell via `TASK_FILE=results/topup-<job>.txt N_ATTEMPTS=7 AGENTS=<arm>
  JOB_LABEL=<arm>-topup ./scripts/bench.sh run full -y --max-retries 1`, compared pooled as
  `label=<arm>=<base-job>+<topup-job>` (compare_arms already pools jobs per label).
- **Budget:** ~36 cells × (108 base + ≈60–70 top-up) trials/arm ≈ 170 trials/arm; moca ≈ 7 h, Pi ≈ 8 h,
  Hermes ≈ 18 h, OpenCode ≈ 14 h; 5 arms sequential ≈ 45–55 h; ≈ $2–2.5/arm at the current model price.
  `full` is a milestone (release that claims a material change, or quarterly), not per-release.
- **PR pre-registered before the run** — arms/versions, exact task file sha, base k, top-up rule,
  δ and the verdict rule verbatim from §3.

### 2.3 `authored-v1` — Go/.NET cells, run with both instruments (`docs/authored-v1.txt`)

- The six synthetic Go/.NET coding-debugging cells specified in §5 (3 Go, 3 .NET), frozen in
  `docs/authored-v1.txt`.
- **Executed for core and full as separate jobs** — one Harbor job has one dataset, so the local
  `tasks/authored` run is never merged into a `terminal-bench@2.0` job (D12):
  - core release run: `AGENTS=moca JOB_LABEL=v<version> ./scripts/bench.sh run authored -y` next to the
    TB2 `core` job (6 × 3 = 18 trials, ~30–45 min, ~$0.2);
  - full milestone: `./scripts/bench.sh run authored -y` for all arms (6 × 3 × 4 = 72 base trials;
    the same adaptive top-up rule applies within the authored set — up to 6 × 7 × 4 = 168 extra,
    ~$0.5–1.5 total).
- **Own results, included in the overall score (D11):** authored per-cell rates are reported in their
  own section/table and as the `authored-only` component, and they enter each agent's overall score
  (§3.1) — but never a terminal-bench figure. AGENTS.md's local-only rule is amended in Task 7.1 to
  match: separate jobs, separate labelled reporting, never quoted as TB2.
- `docs/prereg-authored-v1.md` freezes the six cells, k=3, the top-up rule for full, and this
  arrangement before the first authored run.

### 2.4 Not instruments

- `all` (rename of today's `full`): terminal-bench@2.0 all 89 tasks, for screening and audits. Default
  attempts stay 3; never shown on Summary/Overall.
- `subset` (legacy), `smoke`, `audit` unchanged.

---

## 3. Metrics, verdicts, regression rules

### 3.1 Primary and per-axis metrics

- **Primary endpoint: correctness** — mean of per-cell pass rates over scoreable cells (unchanged;
  computed per instrument — TB2 and authored — and over their union as the overall score below),
  paired task-bootstrap 95 % CI + exact McNemar on majority flips (`compare_arms.pair_outcomes`).
- **Overall score (D11, decided 2026-12-19 — option A, equal per cell):** per arm, mean of per-cell
  pass rates over the union of scoreable cells from the TB2 full job and the authored job (cells
  namespaced `tb2:<task>` / `authored:<task>`, each cell weight 1). Authored share = 6/(N+6): 33.3 %
  in the core set (12+6), 18.2 % in full-v1 (27+6), ≈13.6 % in full-v2 (38+6) — each pre-registration
  records the share for its frozen lists; weights are never changed after seeing outcomes. Same
  task-bootstrap CI (resolving cells within each instrument and combining with the same weights) and
  exact McNemar on the weighted majority flips; `verdict()` applies unchanged. Components — `TB2-only`
  (the terminal-bench figure, still the one comparable with published numbers) and `authored-only` —
  are always reported next to the overall; when an arm has no authored job for its version, overall
  is shown as not measured rather than silently computed on TB2 only. The 100-pt bench score
  (`SCORE_POINTS`) is computed on the combined arm stats (its correctness limb uses the same weighted
  overall; medians/tokens over the union trials).
- **`verdict()` (new, in `scripts/compare_arms.py`; imported by `build_site.py`)**, one definition:

  ```python
  DELTA_EQUIVALENCE = 0.05  # pre-registered; override with --delta-equiv

  def verdict(delta: float, lo: float, hi: float, p: float, delta_equiv: float = DELTA_EQUIVALENCE) -> str:
      """better/worse = significant difference on the house bar; on par = CI inside ±δ; else undetermined."""
      if (lo > 0 or hi < 0) and p < 0.10:
          return "better" if delta > 0 else "worse"
      if lo >= -delta_equiv and hi <= delta_equiv:
          return "on par"
      return "undetermined"
  ```

  Replace the literal readings at `compare_arms.py:526`, `:548–550`, `:578` and `build_site.py:101–106`
  (`reading()`), `:377–382`, `:904–912` with `verdict()`; copy wording becomes exactly:
  `better` / `worse` / `on par (±5 pts)` / `undetermined (underpowered)`. A difference still needs
  CI clear of 0 and p < 0.10; speed/tokens readings keep their measured ≥ 20 % rule.
- **Secondary axes (per arm, no composite verdict):**
  - `tokens_per_solved` (already: total tokens ÷ solved; failed-trial burn is included by construction),
    plus `fresh_input_tokens = input − cache`, `cache_tokens`, `tokens_on_failed_trials`.
  - `$ / solved` where reported (OpenCode/Hermes report none → "—", never 0).
  - `median_agent_seconds` (existing), `p90_agent_seconds` (existing), `minutes_per_solved`.
  - `exceptions` / `no_verdict` counts (existing).
- **Reliability fields (new in `arm_stats`):** `mixed_cells` (0 < rate < 1 with ≥2 attempts),
  `consistent_cells` (rate == 1), `maybe_cells` (rate > 0), `flake_ratio = mixed_cells / cells`.
  Site columns: "solved (all k)", "any/n" beside score. `pass^k` = `maybe_cells / cells`
  (solved in ≥1 of k) vs the score (mean rate) vs consistency.

### 3.2 Regression gate thresholds (`scripts/regress.py`)

Candidate = a finished `core` job **and** a finished `authored` job for the same moca release (both
from the same repo commit); baseline = `docs/moca-baseline.json`:

```json
{"version": "v0.9.2", "set_at": "…",
 "tb2":      {"job": "…", "list_sha": "…", "score": 0.861, "tokens_per_solved": 0, "median_agent_seconds": 0, "p90_agent_seconds": 0},
 "authored": {"job": "…", "list_sha": "…", "score": 0.833, "tokens_per_solved": 0, "median_agent_seconds": 0, "p90_agent_seconds": 0},
 "overall":  {"score": 0.857, "ci": [0, 0]}}
```

Rules apply per instrument (TB2 core and authored) and to the overall score:

| Level | Rule (any → level) |
|---|---|
| **FAIL** (exit 1) | either job missing/not finished or its task list differs from the baseline; **TB2**: any anchor cell rate < 2/3 when baseline ≥ 2/3; any cell drops ≥ 2 of 3 attempts vs baseline; any new exception class > 10 % of trials; score drop CI upper ≤ 0 with McNemar p < 0.10; tokens/solved > 1.25× baseline; p90 agent time > 1.5× baseline. **Authored**: any cell drops ≥ 2 of 3 attempts vs baseline or fails where the baseline passed 3/3; same tokens/time ratios and exception rule. **Overall**: drop CI upper ≤ 0 with p < 0.10 |
| **WARN** (exit 0) | one-attempt slip on an anchor or an authored cell; score Δ in (−4, 0) pts with CI not excluding 0; tokens/solved or median time ratio 1.10–1.25×; overall drop with p ≥ 0.10 |
| **PASS** (exit 0) | none of the above — print "no regression detected at core-v1 resolution (~20 pts)" |
| **Baseline refusals** | baseline list sha ≠ candidate's for TB2 or authored, or manifest not comparable on repo/dataset/agents → exit 2 |

`make regress ARGS="<core-job> <authored-job> [--update-baseline]"` wraps
`python3 scripts/regress.py <core-job> <authored-job> [--baseline …] [--update-baseline] [--json]`.
Both arguments are required; a single-job call exits 2 (a release run is two jobs — D12).
`--update-baseline` is explicit and commits a new `docs/moca-baseline.json` entry in the same PR as
the release.

---

## 4. Site changes (`scripts/build_site.py`, `site/`)

1. **Kinds / loading:** `kind = "comparison"` for `full`/`subset`; `"core"` for `core`; `"authored"`
   for authored jobs (local dataset `tasks/authored`, benchmark agents, profile `authored`);
   `"smoke"` unchanged; `"other"` (hidden) for `all`/audit. `load_jobs` currently drops local-dataset
   jobs — change it to keep local jobs **only** when they are authored-profile benchmark runs
   (`cab-authored-` prefix, no `oracle`/`nop` agents); local audits and repairs stay hidden. Summary
   and Overall use comparison + authored; Runs lists comparison, core, authored and smoke; `all`
   hidden.
2. **Overall score includes authored:** Summary cards and the Overall table show the combined score
   (D11): big number = overall over TB2 full-v2 ∪ authored-v1 cells, with `TB2 x % · authored y %`
   beneath; the 100-pt bench score (`SCORE_POINTS`) is recomputed on the combined arm stats. An arm
   with no authored job for its version shows "authored run missing" instead of a TB2-only overall.
3. **Authored section/table (new):** on the Summary a titled block — "Authored Go/.NET cells
   (local-only) — included in the overall score, not a Terminal-Bench number" — with a per-cell table
   (rows = the 6 authored cells, columns = arms, cells = `solved/attempts` + rate chip, totals row
   with the authored-only score and CI). Same pooled table on the Overall page; authored jobs get
   normal run pages and `runs.html` rows with an `authored` chip.
4. **Verdict chips:** pairwise tables and the summary note use `verdict()` — computed on the overall
   cells, with TB2-only and authored-only deltas beside it when they differ. Copy:
   `better` / `worse` / `on par (±5 pts)` / `undetermined`.
5. **Instrument label:** sub lines name the task sets ("full-v2 · 38 TB2 cells + 6 authored cells ·
   k=3", derived from manifest `dataset.task_list_sha256` → `docs/tb2-*.txt` / `docs/authored-v1.txt`
   map by sha), and run pages show "core-v1 (12 cells)" / "authored-v1 (6 cells)".
6. **`site/history.html` (new):** moca version timeline from `core` jobs plus their paired `authored`
   jobs (agent moca, codemode off), sorted by start; one row per version: overall score + 95 % CI,
   TB2 core, authored core, tokens/solved, median / p90 agent time, solved/attempts, exceptions, run
   links. SVG line chart of overall score vs version with CI whiskers (a tiny `svg_trend` helper;
   deterministic; dark theme). Empty state when no release runs: one line saying how to run them.
   Nav link "History" added in `page()` (`build_site.py:531–550`).
7. **Scoring section** stays descriptive; add one line stating the overall score weights TB2 and
   authored cells equally per cell (D11).

---

## 5. Authored Go/.NET cells derived from historical failures (`tasks/authored/`)

**Constraint (user):** coding/debugging tasks only; prefer Go or .NET over Python/JS/TS.
**Fixtures are synthetic and generic:** no repository, package, module path, identifier, namespace,
path or file from any real project or package is copied or named. Each fixture is written fresh with
generic names (`example.test/<slug>` Go modules, `Widgets.Ui` / `Gate.Lib` .NET projects) and only
reproduces the failure *class*; provenance in `docs/authored-tasks.json` records the failure class,
never a source repository, package or host.
**Rules (repo):** `tasks/authored/*` are a **local-only dataset** — run as their own `authored` jobs,
never inside a `terminal-bench` job, and never labelled or quoted as terminal-bench numbers; they are
included in the overall score and shown in their own site section (D8/D11, §2.3, §4). Every task must
pass **oracle 1.0 / nop 0.0** via `./scripts/audit-local.sh tasks/authored/<task>`. Provenance
recorded in `docs/authored-tasks.json` (analogous to `docs/task-repairs.json`).

### 5.1 Sources (failure classes from the project's working history)

| episode | what happened | recorded lesson | candidate |
|---|---|---|---|
| Go Windows transcript lock (Nov 2026) | `O_WRONLY|O_APPEND` clears `GENERIC_WRITE`; `LockFileEx` → bare `Access is denied`, every Windows run broken; one flags constant fixed both call sites | lock rules | T2 (lock class, Linux-testable variant) |
| Go lock range past EOF (Nov–Dec 2026) | mandatory byte-range lock at byte 0 blocked the journal's own header read on Windows | lock rules | T2 |
| `auto_windows.go` rename (Nov 2026) | a GOOS suffix silently excluded `winVerdict` from the Linux build; `undefined: winVerdict` from the caller; `GOOS=windows go build` stayed green | GOOS filename rules | T1 |
| case-folded path slicing | lowercased fold then slicing the ORIGINAL by folded length (`İ` 2→1 bytes) — wrong tail / out of range | path-folding rule | T3 |
| a Blazor RCL NuGet release (Nov 2026) | release packed with `dotnet pack --no-build`; `staticwebassets/` + `build/` dropped from the RCL nupkg; consumers 404 `_content/…`; pack reports success | packaging rules | T4 |
| culture sign trap (.NET 11 review) | `ToString("N0")`/culture comparisons diverge on the negative sign (`sv-SE` U+2212, `ar-SA` prepends U+061C); positive-number tests pass with and without the fix | culture rules | T5 |
| stale test assembly (.NET 11 review) | `dotnet test --no-build` after a failed build re-runs the previous DLL and reports a green pass (7 tests, fresh build had 2 errors); xUnit v3 adds xUnit1051 | test-runner rules | T6 |
| bUnit JS interop harness (Nov 2026) | `SetupModule`/loose-mode per-object; `Setup<T>(id)` no-arg doesn't match 3-arg calls; `[Parameter]`-only selector; obsolete member via reflection | bUnit rules | deferred (wave 2: needs bUnit/xUnit restore) |
| Windows job-object containment (Dec 2026) | child survives parent kill without a Job Object | Windows process rules | **rejected** — needs a native Windows runner this harness does not have |

### 5.2 Candidate cells (wave 1 = 6)

| # | name (dir) | lang | difficulty | failure class | what the verifier pins (hidden, pristine) |
|---|---|---|---|---|---|
| T1 | `goos-suffix-trap` | Go | easy | build constraint via filename suffix | `go test ./...` compiles & passes on Linux; `GOOS=windows go build ./...` + `GOOS=windows go vet ./...` pass; a hidden in-package test calls the unexported `winVerdict` and classifies commands for `goos="windows"`; original test file is restored from `/tests` before running (no test weakening) |
| T2 | `lockfile-single-writer` | Go | medium | lock file unlinked on release → two processes hold "the lock" on different inodes | hidden multi-process harness: 3 child processes append to a journal under a fixed deadline barrier, assert no overlapping critical sections and no lost records; `go test -race ./...`; lock is cross-process (a package-local mutex does not pass) |
| T3 | `casefold-relative-path` | Go | medium | Unicode case-fold length mismatch slicing | hidden table: `İ` (2→1 bytes), `ẞ` (3→2), Kelvin `K`; ASCII differential vs `filepath.Rel`; error for outside-base targets; no panic; both folded and exact mode |
| T4 | `dotnet-pack-staticwebassets` | .NET 11 / Razor | medium | `--no-build` drops static web assets from the nupkg | `scripts/pack.sh` from a **clean** tree produces a nupkg containing `staticwebassets/` + `build/`; a consumer project referencing that nupkg publishes `_content/<Id>/app.css`; `dotnet build` 0 warnings; re-running pack passes |
| T5 | `dotnet-culture-invariant-report` | .NET 11 | easy–medium | culture-dependent formatting/parse | hidden xUnit tests run under `sv-SE`, `ar-SA`, `de-DE` with **negative** amounts and `"N0"`/`"C"`/`"F2"` formats + `double.Parse` — byte-exact invariant expectations (e.g. `-1,234`); positive-only visible tests pass before the fix |
| T6 | `dotnet-stale-test-gate` | .NET 11 | medium | `dotnet test --no-build` reports stale pass after failed build | inject a compile error in lib → `scripts/test.sh` must exit non-zero; restore → exits 0 and prints a real test count ≥ baseline; a failing assertion must fail the script; script may not pass `--no-build` before a successful build |

### 5.3 Per-task spec sketches

**T1 `goos-suffix-trap`** — module `example.test/shellguard`, `go 1.23`; `internal/perm`:
`auto.go` (runtime in 1 statement: `NewAuto(rules, goos)` chooses `winVerdict(cmd)` when `goos=="windows"`,
else `nixVerdict(cmd)`), `auto_windows.go` (holds `winVerdict` — the bug), `auto_unix.go` (holds
`nixVerdict`), `auto_test.go` (table tests calling `NewAuto(rules, "windows")` and `"linux"`). On Linux
`go test ./...` fails `undefined: winVerdict`. Oracle: `mv auto_windows.go auto_powershell.go` (plus
nothing else). Instruction says tests run on Linux, behaviour for both runtime `goos` values must hold,
cross-build must stay green. Verifier: `go test ./...`; `GOOS=windows go vet ./...`; restore pristine
`auto_test.go`; copy `/tests/hidden_test.go` into `internal/perm` (package `perm`) and run
`go test ./internal/perm -run 'TestHidden' -v`; assert `go list -f '{{.GoFiles}}' ./internal/perm`
includes the renamed file. No network: `GOPROXY=off`, `GOFLAGS=-mod=mod`.

**T2 `lockfile-single-writer`** — module `example.test/journal`, `internal/lock` + `cmd/append`:
`Lock.Acquire(path)` opens `O_CREATE|O_RDWR`, `flock(LOCK_EX|LOCK_NB)` (poll with timeout),
`Release()` unlocks **and `os.Remove(path)`** (the bug). Fixture test `lock_test.go` (visible) has a
2-process interleaving stress that fails under the bug within ~5 s (worker B opens inode1 then blocks,
A removes + unlocks, C creates inode2 → B and C both enter the critical section; a shared file's
"held" flag double-writes). Oracle: keep the lock file (never unlink on release) or lock a
never-removed sentinel path; `flock` remains cross-process. Verifier: pristine visible tests restored;
hidden stress runs 20 iterations × 3 processes with a barrier and asserts a strictly serialized
counter + `-race` clean; assert a package-global mutex alone cannot pass (separate processes).
No network.

**T3 `casefold-relative-path`** — module `example.test/pathfold`, package `pathfold`:
`func Rel(base, target string, folded bool) (string, error)`; buggy body lowercases both (`strings.ToLower`)
then returns `target[len(foldedBase):]` (and the same for the `filepath.Rel`-free implementation).
Tests cover `"C:/a/b"` vs `"c:/a/b/c"` ASCII; failure on `"C:/A/İx"` etc. Oracle: compare segment by
segment with `strings.EqualFold` and rebuild the tail from the ORIGINAL target segments (or verify the
folded prefix with equal byte length before slicing); reject targets outside base. Verifier: pristine
tests restored + hidden table (`İ`, `ẞ`, Kelvin `K`, mixed-case ASCII random 200 cases vs
`filepath.Rel`), assert exact strings and no panic. No network.

**T4 `dotnet-pack-staticwebassets`** — .NET 11 SDK; `src/Widgets.Ui` (`Microsoft.NET.Sdk.Razor`,
`wwwroot/widget.css`, `PackageId` `Widgets.Ui`, `VersionPrefix` `0.1.0`), `scripts/pack.sh`:
`dotnet pack src/Widgets.Ui/Widgets.Ui.csproj -c Release -o artifacts --no-build` (the bug) after
`dotnet build`. Consumer: `tools/consumer` (net11 Razor/Blazor project with `PackageReference` from
`artifacts/` via `NuGet.config` local source; pre-restored — no network). Oracle: drop `--no-build`
from `pack.sh` (build implied by pack; `--no-restore` only after pre-restore). Verifier:
clean `src/*/obj bin artifacts`; run `scripts/pack.sh`; unzip check for `staticwebassets/widget.css`
and `build/`; `dotnet publish tools/consumer` and assert `wwwroot/_content/Widgets.Ui/widget.css`
exists; run pack again to pass the warm-tree case. Image: `mcr.microsoft.com/dotnet/sdk:11.0`
(pin the resolved tag after a probe in the implementation task).

**T5 `dotnet-culture-invariant-report`** — .NET 11 library `Reports` with `Summary.Format(decimal amount)`
(`amount.ToString("N0")` + `"C"` in a fixed culture) and `Summary.TryParse(string, out decimal)`
(`decimal.TryParse` current culture). Visible tests use positive amounts only (pass today). Hidden tests
are `[Theory]` with `CultureInfo` (sv-SE, ar-SA, de-DE) and negative values; they set
`CultureInfo.CurrentCulture` in a `try/finally`; expected strings are ASCII invariant
(`-1,234` / `$` rules documented in the instruction); parse accepts `-1,234` regardless of current culture.
Oracle: `CultureInfo.InvariantCulture` for formatting/parsing (and document the currency choice).
Verifier: hidden tests copied in; pristine visible restored. No network.

**T6 `dotnet-stale-test-gate`** — .NET 11 solution `src/Gate.Lib`, `tests/Gate.Tests` (xUnit v3 —
restore baked into image), `scripts/test.sh`:
`dotnet build -c Release && dotnet test -c Release --no-build` → wait, the bug wants `test.sh` to be
`dotnet test -c Release --no-build || true`? Design: `scripts/test.sh` runs `dotnet test ... --no-build`
**without a build step** on a warm `bin/` committed/baked in the image, so a compile error does not stop
it: stale DLL passes. Instruction: "CI passes on a branch whose library does not compile; make
`scripts/test.sh` honest: build first, fail on build failure, run the tests, exit non-zero on failure."
Verifier: inject a syntax error into `src/Gate.Lib` → run `scripts/test.sh` → must exit ≠ 0 (stale
DLL must not yield 0); restore → exit 0 and stdout contains a test count ≥ 3 (count parsed from
`Passed!`/`total:` line); inject a failing assertion → exit ≠ 0. Image: dotnet SDK 11; pre-restore
with `dotnet restore` at image build, `--no-restore` at verify time.

### 5.4 Instrument wiring for authored cells

- `docs/authored-v1.txt` lists the 6 cell names; `docs/prereg-authored-v1.md` freezes scoring
  (per-cell rates, k=3, the top-up rule for full, the composite arrangement in §3.1), states
  **local-only**.
- `render_config.py`: profile `authored` → dataset `{path: tasks/authored, task_names: read("docs/authored-v1.txt")}`
  (same semantics as `LOCAL_TASKS=tasks/authored`, defaulted); `DEFAULT_ATTEMPTS["authored"] = 3`;
  `AGENTS` default all four; `LOCAL_TASKS` still overrides. `JOB_LABEL` carries the release/arm label
  (`v0.9.3` for core; two jobs per release — D12).
- Run with both instruments: `make authored` (profile `authored`); release flow = `core` job +
  `authored` job; milestone = `full` job + `authored` full job (all arms). The top-up rule applies to
  the authored full job too (`topup_cells.py` detects the job's profile from its name and prints
  `run authored`).
- Shown on the site in the dedicated authored section/table (D10, §4) and folded into the overall
  score (D11); local audits and repairs stay hidden.
- `docs/authored-tasks.json`: one entry per task with `locale: local-only`, `language`, `failure_class`
  (no repository, package or host names), `oracle`/`nop` audit job ids, date.

### 5.5 Authoring checklist (each task)

1. `tasks/authored/<name>/{instruction.md,task.toml,environment/Dockerfile,environment/<fixture>/…,solution/solve.sh,tests/test.sh,tests/<verifier>}`.
2. Verify the fixture reproduces the failure **before** writing the oracle:
   `LOCAL_TASKS=tasks/authored/<name> python3 scripts/render_config.py audit -o /tmp/a.json` +
   `harbor run --config /tmp/a.json -y --job-name cab-local-audit-<name>` →
   **oracle 1.0, nop 0.0** (via `./scripts/audit-local.sh tasks/authored/<name>`).
3. Mutation check: patch the oracle to the wrong fix (e.g. delete the test / add a process-local mutex for
   T2 / `--no-build` kept for T4) and confirm the verifier fails it.
4. Pin image digests in the manifest (already automatic) and note image sizes (Go ≈ 0.5 GB; .NET SDK ≈ 1 GB+);
   prune with `make prune` between tasks on this host (29 GB free today).
5. `task.toml` metadata: `category` `software-engineering` or `debugging`; `difficulty` set after audit;
   tags start with the language (`go` / `dotnet`).

---

## 6. Implementation tasks

Each task is a commit on a branch cut from `main` (PR-only; never push to `main`). Verification
commands are run before the commit. Phase order matters: Phase 0 freezes the data other phases read.

### Phase 0 — Freeze the instruments (docs only)

**Task 0.1 — `docs/tb2-core-v1.txt`**

- Create the file exactly as in §2.1 (comment block + `name role` lines).
- Verify:
  ```bash
  grep -vE '^\s*#|^\s*$' docs/tb2-core-v1.txt | wc -l                     # 12
  comm -23 <(grep -vE '^\s*#|^\s*$' docs/tb2-core-v1.txt | awk '{print $1}' | sort) \
           <(grep -vE '^\s*#|^\s*$' docs/tb2-measurable.txt | sort)       # empty
  comm -12 <(grep -vE '^\s*#|^\s*$' docs/tb2-core-v1.txt | awk '{print $1}' | sort) \
           <(grep -vE '^\s*#|^\s*$' docs/tb2-watch.txt | awk '{print $1}' | sort)  # empty
  ```
- Commit: `[docs:bench] Freeze tb2-core-v1 (12 cells: 5 anchors + 7 signal)`.

**Task 0.2 — `docs/tb2-full-v1.txt`**

- Copy `docs/tb2-comparison-27.txt` verbatim; add a 3-line header comment stating: frozen 2026-12-19,
  backwards link to `tb2-comparison-27.txt`, next version is `tb2-full-v2.txt` after screening.
- Verify: `diff <(grep -v '^#' docs/tb2-comparison-27.txt) <(grep -v '^#' docs/tb2-full-v1.txt)` → empty.
- Commit: `[docs:bench] Freeze tb2-full-v1 (byte-identical to the 27-cell round)`.

**Task 0.3 — `docs/prereg-core-v1.md`**

- Contents: purpose (goals 1 & 3), the frozen list reference, k=3, endpoints, verdict rule (D5/D6),
  regression thresholds table from §3.2, the "core cannot resolve <~20 pt" resolution statement,
  what a pass/warn/fail means, baseline rule.
- Commit: `[docs:bench] Pre-register the core-v1 instrument and the release gate`.

**Task 0.4 — `docs/prereg-full-v1.md`**

- Contents: purpose (goal 2), arms, full-v1 list sha, k=3, top-up rule (D7) verbatim from §2.2, δ,
  pooling rule, per-axis reporting, "full is a milestone run".
- Commit: `[docs:bench] Pre-register the full-v1 comparison instrument`.

### Phase 1 — Profiles (`scripts/render_config.py`)

**Task 1.1 — add `core`, `full` (new), `all`, keep `subset`**

- In `scripts/render_config.py`:
  - Add near `DEFAULT_ATTEMPTS` (line ~150):
    ```python
    PROFILE_TASK_LISTS = {"core": "docs/tb2-core-v1.txt", "full": "docs/tb2-full-v1.txt"}
    DEFAULT_ATTEMPTS = {"smoke": 1, "audit": 1, "subset": 3, "core": 3, "full": 3, "all": 3}
    ```
  - Add a helper:
    ```python
    def read_task_list(rel: str) -> list[str]:
        path = REPO / rel
        if not path.is_file():
            sys.exit(f"render_config: missing task list {rel}")
        names = [line.split()[0] for line in path.read_text().splitlines()
                 if line.strip() and not line.strip().startswith("#")]
        if not names:
            sys.exit(f"render_config: task list {rel} is empty")
        known = {l.split()[0] for l in (REPO / "docs" / "tb2-all.txt").read_text().splitlines()
                 if l.strip() and not l.strip().startswith("#")}
        unknown = [n for n in names if n not in known]
        if unknown:
            sys.exit(f"render_config: {rel} has task(s) not in tb2-all.txt: {', '.join(unknown)}")
        return names
    ```
  - In `build()` after the `TASK_FILE` branch (currently around line 219 `elif profile == "subset":`):
    ```python
    elif profile in PROFILE_TASK_LISTS:
        dataset["task_names"] = drop_defective(read_task_list(PROFILE_TASK_LISTS[profile]), profile)
    ```
  - `all`: leaves `dataset` as `{name: terminal-bench, version: 2.0}` (the old `full` behaviour — no
    task_names). Rename references to old semantics in the docstring (profiles line 5–9) and in
    `main()`'s allow-list (line ~301):
    ```python
    if profile not in ("smoke", "subset", "core", "full", "all", "audit"):
        sys.exit(f"render_config: unknown profile {profile!r} (smoke|subset|core|full|all|audit)")
    ```
  - `TASK_FILE` override still wins for every profile (`core`/`full` top-ups and the screening use it).
- Verify:
  ```bash
  python3 scripts/render_config.py core -o /tmp/core.json && python3 - <<'EOF'
  import json; c=json.load(open('/tmp/core.json'))
  print(c['job_name'], len(c['datasets'][0]['task_names']), c['n_attempts'])   # cab-core-... 12 3
  EOF
  python3 scripts/render_config.py full -o /tmp/full.json && python3 -c "import json;c=json.load(open('/tmp/full.json'));print(len(c['datasets'][0]['task_names']))"   # 27 (build-cython-ext dropped)
  python3 scripts/render_config.py all -o /tmp/all.json && python3 -c "import json;print(json.load(open('/tmp/all.json'))['datasets'][0])"   # {'name': 'terminal-bench', 'version': '2.0'}
  TASK_FILE=docs/tb2-core-v1.txt python3 scripts/render_config.py full -o /tmp/ov.json  # override respected
  ```
- Commit: `[feat:bench] render_config: core and full instruments, all for the 89-task set`.

**Task 1.2 — tests `test/bench_instruments_test.py` + Makefile**

- Load `render_config.py` the way `test/bench_moca_knobs_test.py` does (importlib spec). Clear the knob
  env (`TASK_FILE, TASK_NAMES, LOCAL_TASKS, N_ATTEMPTS, AGENTS, SHARD, N_TASKS`) in a `build_with(**env)`
  helper as that test does.
- Checks: core job name starts `cab-core-`, 12 tasks, attempts 3, categories cover all 8 from
  `docs/tb2-meta.json`; full is 27 tasks, `build-cython-ext` absent, attempts 3; `all` has no
  `task_names`; unknown profile exits; missing list file message (point `TASK_FILE` at a missing path).
- Add `python3 test/bench_instruments_test.py` to the `test:` target in `Makefile` (before `build_site_test`).
- Verify: `make test`.
- Commit: `[test:bench] Pin the core/full/all profile contracts`.

**Task 1.3 — Makefile + README profile table**

- `Makefile`: `.PHONY` add `core all regress`; targets:
  `core: ## run the core-v1 instrument (12 cells × 3 attempts)`, `all: ## run all 89 Terminal-Bench 2.0 tasks (expensive)`, `regress`.
  Keep `full` (now `full-v1`), `subset` with a "(legacy)" comment. The `authored` and `release` targets
  land with Task 6.7.
- README: profiles table (`smoke | subset (legacy) | core | full | all | audit | authored`), the
  instruments section (short, links the pre-registration docs).
- Commit: `[docs:bench] README/Makefile: the core/full/all profiles`.

### Phase 2 — Verdicts (`scripts/compare_arms.py`, `scripts/build_site.py`)

**Task 2.1 — `verdict()` in `compare_arms.py`**

- Add `DELTA_EQUIVALENCE = 0.05` and `verdict()` exactly as §3.1; add a `--delta-equiv=` flag in
  `main()` parsed like `--iters=`; pass it where readings are rendered.
- Replace the three literal reading expressions (`render_markdown`: correctness row, speed ratio row,
  token ratio row). For the speed/token ratio rows keep the measured ≥ 20 % rule but return
  `better`/`worse`/`undetermined` (no "on par" band on ratios unless a margin is stated — default
  `undetermined` when not significant).
- Add tests to `test/compare_arms_test.py`: CI [-0.04, 0.03] → `on par`; [-0.02, 0.10] → `undetermined`;
  [0.01, 0.12] p=0.05 → `better`; same CI p=0.2 → `undetermined`; [-0.08, -0.01] p=0.05 → `worse`;
  `--delta-equiv=0.02` makes [-0.03,-0.01] with p=0.4 `undetermined`.
- Verify: `make test`.
- Commit: `[feat:bench] compare_arms: better/worse/on par/undetermined verdicts (δ = 5 pts)`.

**Task 2.2 — `build_site.py` uses `verdict()`**

- Import `compare_arms` via the existing `_load("compare_arms", ...)` helper; delete `reading()` and
  its three call sites (`build_site.py:101–106`, `:377–382`), replace with `verdict(...)`; map to chips:
  `better`→`good` chip, `worse`→`warn`, `on par (±5 pts)`→`info`, `undetermined`→muted.
- Summary note (`:904–912`): compute from `pairs`: if any `better/worse` list them; list `on par` pairs
  explicitly; the rest "undetermined at this power". Copy updated accordingly.
- Update `test/build_site_test.py` where it asserts the old note (search `"No arm"`/`separat`); add a
  check that the synthetic fixture renders a verdict chip string.
- Verify: `make test && make site`; the current store renders 4 arms with `undetermined` (no `better`/`worse`
  on 25 cells at k=3) — expected.
- Commit: `[feat:bench] Site: verdict chips from the shared rule`.

### Phase 3 — Reliability fields, composite overall score and History page

**Task 3.1 — reliability/token fields in `arm_stats`**

- Add to the dict returned by `arm_stats` (`compare_arms.py:166`):
  `fresh_input_tokens = max(in_tok - cache_tok, 0)`,
  `tokens_on_failed_trials` (sum of input+output over rows with reward < 1; derive per-cell from
  `cells[t]["rows"]` where rate indicates fails — use rows with `r["reward"] is not None and r["reward"] < 1`),
  `mixed_cells = sum(1 for t in scored_cells if cells[t]["rate"] is not None and 0 < cells[t]["rate"] < 1)`,
  `consistent_cells = sum(1 for t in scored_cells if cells[t]["rate"] == 1)`,
  `maybe_cells = sum(1 for t in scored_cells if cells[t]["rate"] and cells[t]["rate"] > 0)`,
  `flake_ratio = mixed_cells / len(scored_cells) if scored_cells else 0.0`.
- Add tests in `test/compare_arms_test.py` for a synthetic two-cell arm (one 3/3, one 1/3):
  mixed=1, consistent=1, maybe=2, flake_ratio=0.5.
- Commit: `[feat:bench] compare_arms: reliability + failure-burn token fields`.

**Task 3.2 — kinds, composite overall score and the authored section (`build_site.py`, `compare_arms.py`)**

- `load_jobs` (`build_site.py:144–188`): replace the blanket `if is_local_job(config): continue`
  (line ~164) with a keep rule — retain local jobs **only** when they are authored-profile benchmark
  runs (job name starts `cab-authored-`, agents are benchmark agents, not `oracle`/`nop`); every
  other local job stays dropped. Kind mapping (`:173`): `profile in ("subset", "full")` →
  `"comparison"`, `"core"` → `"core"`, `"authored"` → `"authored"`, `"smoke"` → `"smoke"`, else
  `"other"` (`all`, unknown). `profile` comes from the job-name prefix (existing `job_profile`).
- `scripts/compare_arms.py`: add `merge_arm_cells(arms)` — builds a fresh arm whose cells are the union
  of the input arms' cells with instrument-prefixed keys (`tb2:<task>`, `authored:<task>`; the
  instrument comes from the job's dataset identity; refuse a duplicate after prefix) and rows
  concatenated, so `arm_stats`, `pair_outcomes` and `verdict` work unchanged on the union. Add
  `--combined` to the CLI: every label's pooled jobs are split by instrument, merged, and the output
  prints the composite table with `TB2-only` / `authored-only` component rows beneath.
  Tests in `test/compare_arms_test.py`: union score = per-cell mean over all cells; components
  reported; CI resamples over union cells; an arm present in only one instrument handled without
  crash (overall = `None`, "authored run missing").
- `build_site.py`:
  - `combined_arms(jobs, task_side)`: for the Summary, pair each latest comparison arm with the latest
    `authored` arm of the same `(agent, version, codemode)` (by `started_at`); build overall arms via
    `merge_arm_cells`. An arm with no authored job has overall `None` ("authored run missing" + the
    command to run it).
  - Summary cards show the overall (combined) big number with `TB2 x % · authored y %` beneath; the
    100-pt bench score (`SCORE_POINTS` / `run_score`) is computed on the combined arm stats. Pair
    deltas are the combined `verdict()`, with the TB2-only delta in the small print.
  - `render_overall_page`: pool `comparison` jobs and `authored` jobs per agent separately, then merge
    each agent's pooled TB2 and authored arms via `merge_arm_cells` for the overall column
    (components in the small print); the authored section table is repeated with pooled rates.
  - New **authored section** on `index.html` (and the pooled table on `overall.html`): heading
    "Authored Go/.NET cells (local-only) — included in the overall score, not a Terminal-Bench number",
    table rows = the 6 authored cells, columns = arms, cells = `solved/attempts` with a rate chip,
    totals row (authored-only score, CI), links to the authored run pages.
  - `runs.html` + per-run pages use `visible = [j for j in jobs if j["kind"] != "other"]` in `build()`
    (`:1307–1316`) so authored and core jobs get pages and rows (chips `authored` / `core`), `all`
    stays hidden.
- Tests (`test/build_site_test.py`): add a synthetic `cab-authored-…` job fixture (authored cells,
  2 arms) next to the comparison fixture; assert `index.html` contains the authored section title and
  per-cell rows, that the summary score equals the union mean (not TB2-only, not authored-only),
  that a one-cell rate change moves the overall by exactly `1/(N+6)` for both a TB2 and an authored
  cell (equal-weight pin, D11), that a missing authored job renders "authored run missing", and that
  `runs.html` lists the authored job; existing site tests keep passing.
- Verify: `make test && make site`.
- Commit: `[feat:bench] Site: overall score includes authored cells; authored section/table`.

**Task 3.3 — `site/history.html` (moca version timeline, overall + components)**

- `moca_history(jobs, task_side)`: filter `kind in ("core", "authored")`, agent moca,
  `job_codemode == "off"`; pair each `core` job with the `authored` job closest by `started_at` (same
  `JOB_LABEL` when present); per version return `{version, date, overall, ci, tb2, authored,
  tokens_per_solved, median_agent_seconds, p90_agent_seconds, solved, attempts, exceptions, jobs}`
  with `overall` from `merge_arm_cells`; a version with only the TB2 job is shown as incomplete.
- `svg_trend(points)` helper (~50 lines): deterministic SVG line+whisker chart (x = version order,
  y = overall score %, CI bars) in the dark palette.
- `render_history_page(jobs, task_side)` → `site/history.html` using `page(..., active="history", ...)`;
  columns: version, date, overall (CI), TB2 core, authored core, tokens/solved, median/p90,
  solved/attempts, exceptions, run links; add `("history.html", "history", "History")` in `page()`'s
  `links` (`:532–536`).
- Empty state: `<div class="note">No core runs yet. Run ... AGENTS=moca JOB_LABEL=vX ./scripts/bench.sh run core -y (and the matching authored run) ...</div>`.
  Update `build()` (`:1297–1319`) to write `history.html` and print `5 index pages`.
- Tests (`test/build_site_test.py`): synthetic core + authored jobs (v0.9.3) → `history.html` contains
  `v0.9.3`, the overall/TB2/authored figures; core/authored jobs do not appear as arms in `index.html`;
  a core job without authored shows the incomplete row.
- Verify: `make test && make site`.
- Commit: `[feat:bench] Site: History page (core-v1 timeline, overall + components)`.

### Phase 4 — Top-up and screening tools

**Task 4.1 — `scripts/topup_cells.py`**

- CLI: `topup_cells.py <full-job> [--target-k 10] [--out results/topup-<job>.txt]`.
- Read `bench_report.trial_rows(job_dir)`; require a finished job (else exit 2); build
  `(task, agent) -> {attempts, solved, no_verdict}`.
- Selected cells (rule from §2.2, deterministic):
  ```python
  mixed = any(0 < solved/attempts < 1 for a in arms)
  disagree = any((solved_a/att_a >= 0.5) != (solved_b/att_b >= 0.5) for pairs)
  had_no_verdict = any(no_verdict > 0 for a in arms)
  selected = mixed or disagree or had_no_verdict
  ```
- Write the list (one task per line); print one command per arm, using the profile detected from the
  job name (`full` or `authored`):
  `TASK_FILE=<out> AGENTS=<arm> N_ATTEMPTS=<target_k - 3> JOB_LABEL=<arm>-topup ./scripts/bench.sh run <profile> -y --max-retries 1`
  and the pooled compare line `label=<arm>=<base>+<topup>`.
- Tests `test/topup_cells_test.py` with synthetic jobs: unanimous/no-verdict/mixed/disagree cases → the
  expected selection; not-finished job refused; a `cab-authored-…` job prints `run authored`.
- Commit: `[feat:bench] topup_cells: adaptive second leg for full rounds`.

**Task 4.2 — `scripts/screen_cells.py`**

- CLI: `screen_cells.py --label=<arm>=<job> … [--band 0.2 0.8] [--out docs/screen-<date>.md]`.
- Reads jobs via `bench_report.trial_rows`; emits a markdown table: task, category (from
  `docs/tb2-meta.json`), rate per arm, spread, in-27 flag (`docs/tb2-comparison-27.txt`), candidate flag
  (`band` and spread ≥ 1/3, watch/task-side excluded).
- Tests: synthetic jobs → candidate flags correct; watch/task-side never candidates.
- Commit: `[feat:bench] screen_cells: derive candidate cells from a screen job`.

**Task 4.3 — run the screen and freeze `full-v2` (gated on spend approval)**

- Generate `docs/tb2-screen-candidates.txt` = measurable − comparison-27 (51 cells).
  Verify:
  ```bash
  comm -23 <(grep -vE '^\s*#|^\s*$' docs/tb2-measurable.txt | sort) \
           <(grep -vE '^\s*#|^\s*$' docs/tb2-comparison-27.txt | sort) | wc -l   # 51
  ```
- Run sharded screen with `AGENTS=moca,opencode`, `N_ATTEMPTS=3` (~12–16 h, ~$4–5; prune between shards).
- Write `docs/screen-2026-12-20.md` (generated), then `docs/tb2-full-v2.txt` + `docs/prereg-full-v2.md`;
  bump `PROFILE_TASK_LISTS["full"]` to `docs/tb2-full-v2.txt` and rename the test expectations.
- **Gate:** freeze only if the candidate count ≥ 8; if fewer, keep full-v1 and record why in the prereg.
- Commit: `[docs:bench] full-v2: screened comparison set`.

### Phase 5 — Regression gate

**Task 5.1 — `scripts/regress.py`**

- CLI: `regress.py <core-job> <authored-job> [--baseline docs/moca-baseline.json] [--update-baseline] [--json]`;
  both jobs required — a single job exits 2 (D12).
- Load both jobs & the baseline via `bench_report`/`compare_arms` helpers; require the baseline list
  sha to equal the candidate's for each instrument, and both candidate jobs to share the repo commit;
  compute overall via `merge_arm_cells` (Task 3.2).
- Implement the §3.2 thresholds as a list of `(level, message)` across TB2, authored and overall;
  print a table; exit 1 on any FAIL, 2 on usage/baseline mismatch, 0 otherwise. `--update-baseline`
  writes/updates the JSON (only when the call is explicit; never implicit).
- Tests `test/regress_test.py` with synthetic core + authored job dirs (`make_job`-style fixtures from
  `test/build_site_test.py`): pass case; TB2 anchor < 2/3 → FAIL; authored cell drop → FAIL; tokens
  1.3× baseline → FAIL; score drop with p<0.10 CI below 0 → FAIL; time p90 1.6× → FAIL; tiny
  non-significant dip → WARN; mismatched core/authored list → exit 2; single job → exit 2.
- Add `test/regress_test.py` to Makefile `test`.
- Commit: `[feat:bench] regress: the moca core-v1 + authored release gate`.

**Task 5.2 — baseline + `make regress` + workflow doc**

- `docs/moca-baseline.json` seeded by running core **and** authored on the current moca (after Hermes
  round; use the fresh jobs, not legacy subset ones).
- Makefile: `regress: ## gate a core-v1 + authored-v1 release against the moca baseline (ARGS="<core-job> <authored-job>")`.
- README: release workflow (§7 runbook) with the exact commands.
- Commit: `[docs:bench] moca baseline + make regress`.

### Phase 6 — Authored Go/.NET suite (`tasks/authored/`)

Each task is its own commit and must pass the audit before commit. Order: T1, T3, T2 (Go), then T4, T5, T6.

**Task 6.1 — `goos-suffix-trap`** — write files per §5.3; `./scripts/audit-local.sh tasks/authored/goos-suffix-trap` →
oracle 1.0 / nop 0.0; mutation: delete the hidden test's target symbol or leave the file named
`auto_windows.go` → verifier fails. Commit `[feat:bench] authored cell: goos-suffix-trap (Go)`.

**Task 6.2 — `casefold-relative-path`** — same cycle; mutation: lowercase and slice by folded length →
hidden tests fail. Commit `[feat:bench] authored cell: casefold-relative-path (Go)`.

**Task 6.3 — `lockfile-single-writer`** — same; mutation: add `sync.Mutex` instead of fixing the
unlink → multi-process verifier fails. Commit `[feat:bench] authored cell: lockfile-single-writer (Go)`.

**Task 6.4 — `dotnet-pack-staticwebassets`** — same; mutation: keep `--no-build` → verifier fails;
pin the resolved `mcr.microsoft.com/dotnet/sdk:11.0` digest in the plan's record. Commit
`[feat:bench] authored cell: dotnet-pack-staticwebassets (.NET)`.

**Task 6.5 — `dotnet-culture-invariant-report`** — same; mutation: omit invariant culture → hidden
negative/culture tests fail, visible positive tests pass (the trap is the point). Commit
`[feat:bench] authored cell: dotnet-culture-invariant-report (.NET)`.

**Task 6.6 — `dotnet-stale-test-gate`** — same; mutation: drop the build step from the fixed script →
verifier's compile-error injection yields exit 0 and fails. Commit
`[feat:bench] authored cell: dotnet-stale-test-gate (.NET)`.

**Task 6.7 — authored instrument wiring**

- `docs/authored-v1.txt` (6 names), `docs/prereg-authored-v1.md` (cells, k=3, top-up rule for full,
  the composite arrangement from §3.1), `docs/authored-tasks.json` (provenance: failure class only —
  no repository/package names — audit job ids, language, local-only flag).
- `render_config.py`: profile `authored` → dataset `{path: tasks/authored, task_names: read("docs/authored-v1.txt")}`
  (same semantics as `LOCAL_TASKS=tasks/authored`, defaulted); `DEFAULT_ATTEMPTS["authored"] = 3`;
  allow-list gains `"authored"`; `LOCAL_TASKS` still overrides.
- Makefile: `authored: ## run the authored-v1 Go/.NET cells (local-only; included in the overall score)`
  → `./scripts/bench.sh run authored`; `release: ## run core-v1 + authored-v1 (moca release gate inputs)`
  → `./scripts/bench.sh run core && ./scripts/bench.sh run authored` (thin wrappers, like `core`/`all`).
- Tests in `test/bench_instruments_test.py`: `authored` renders `dataset.path` ending `tasks/authored`
  and the 6 task names; `release` target present in the Makefile.
- Verify: `make test`, `./scripts/audit-local.sh tasks/authored`.
- Commit: `[feat:bench] authored-v1 instrument: six Go/.NET cells wired for core and full`.

### Phase 7 — Docs, site rebuild, PR

**Task 7.1 — README**

- Sections: "Two instruments" (core/full/all, tables, commands), "Authored suite" (local-only rule,
  6 cells, table with failure classes, run with core and full as separate jobs, included in the overall
  score, own site section), "Overall score" (union + equal weight per cell, components always shown,
  never a Terminal-Bench number), "Verdicts" (better/worse/on par (±5 pts)/undetermined, δ),
  "History page", "Release gate" (runbook with the two-job release shape), layout entries for every new
  file, the "profiles" table. Knobs table unchanged (`N_ATTEMPTS` unchanged).
- Update AGENTS.md: the `tasks/` bullet's local-only sentence ("never mix them into a sweep whose other
  columns came from the registry") is amended to the D8/D11 rule — separate `authored` jobs, own
  section, included in the overall score, never quoted as terminal-bench numbers; layout bullets for
  the new scripts/tests; the `render_config.py` contract line (profiles `smoke|subset|core|full|all|
  audit|authored`); `build_site.py` bullet (History, verdicts, kinds, composite overall, authored
  section); `scripts/regress.py`, `topup_cells.py`, `screen_cells.py` bullets; `docs/tb2-core-v1.txt`,
  `tb2-full-v1/v2.txt`, `authored-v1.txt`, `moca-baseline.json`, `authored-tasks.json` entries;
  "PR-only main" unchanged.
- Commit: `[docs:bench] Document the core/full instruments, verdicts, gate and authored suite`.

**Task 7.2 — site rebuild + visual check**

- `make site`; open `site/history.html`, `site/index.html`, `site/overall.html`, `site/runs.html` in the
  headless browser: dark theme intact, no horizontal overflow at 765/390 px, History renders (or the empty
  state), verdict chips present, the authored section/table renders on Summary and Overall, and no
  `ollama`/local-model strings (the authored block's "local-only" label is expected).
- Commit: `[chore:bench] Site: rebuild with history page, overall score and authored section`.

**Task 7.3 — PR**

- Branch `feat/core-full-instruments` from `main`; PR title
  `[feat:bench] Core/full instruments, version history, regression gate, authored Go/.NET cells`;
  body: the measurement summary (from §1), the decision register (D1–D12), the phase→commit map, the
  verification ladder run, the spend used, and the open items (screen run waits for approval; authored
  wave 2 bUnit cell deferred). **Do not merge without the user's explicit approval.**

---

## 7. Runbook (after this plan is implemented)

```bash
# per moca release (goals 1 + 3) — two jobs (TB2 + authored), ~2 h, ~$0.65
AGENTS=moca JOB_LABEL=v0.9.3 ./scripts/bench.sh run core -y --max-retries 1
AGENTS=moca JOB_LABEL=v0.9.3 ./scripts/bench.sh run authored -y --max-retries 1
CORE=$(ls -td results/jobs/cab-core-* | head -1 | xargs basename)
AUTH=$(ls -td results/jobs/cab-authored-* | head -1 | xargs basename)
make regress ARGS="$CORE $AUTH"             # PASS / WARN / FAIL; --update-baseline only on acceptance
make site                                   # History + overall include the new release

# milestone comparison round (goal 2) — full-v2 TB2 + authored, all arms
./scripts/bench.sh run full -y --max-retries 1       # arms: moca, opencode, pi, hermes
python3 scripts/topup_cells.py <full-job>            # TB2 top-up legs
./scripts/bench.sh run authored -y --max-retries 1   # authored cells, all arms
python3 scripts/topup_cells.py <authored-job>        # authored top-up legs (run authored)
# pool every leg per arm; --combined prints overall + TB2-only/authored-only components
python3 scripts/compare_arms.py --combined \
  moca=<base>+<topup>+<authbase>+<authtopup> opencode=… pi=… hermes=… \
  --out docs/bench-<date>.md
make site
```

## 8. PR / commit grouping

| Phase | Commits | Gate before merge |
|---|---|---|
| 0 | 4 docs commits (0.1–0.4) | `make test` still green; list checks in §6 |
| 1 | 3 commits (render_config + test + docs) | `make test`; `render_config.py core/full/all` dry renders |
| 2 | 2 commits (compare_arms verdict + site) | `make test`; `make site`; headless check |
| 3 | 3 commits (stats + composite/authored section + History) | `make test`; `make site`; headless check at 390 px |
| 4 | 2 code commits + gated screen commit | tools' tests; screen only after spend approval |
| 5 | 2 commits (regress + baseline) | `regress_test`; one real core job passes/warns as expected |
| 6 | 6 task commits + 1 instrument commit | `audit-local` oracle 1.0/nop 0.0 each; `make test` |
| 7 | docs, site, PR | full `make test` + `make site`; README/AGENTS diff review |

## 9. Budgets (measured unit costs from §1)

| run | trials | wall clock (N_CONCURRENT=2) | spend |
|---|---|---|---|
| core, per release — TB2 job (moca) | 36 | ~1.4 h | ~$0.45 |
| core, per release — authored job (moca) | 18 | ~30–45 min | ~$0.2 |
| core (all arms; TB2 + authored) | 5 × 54 = 270 | ~1.4–4.5 h/arm | ~$3 |
| full-v2 base (per arm, TB2) | ~108 | moca ~4.2 h; Hermes ~11 h | ~$1.4 |
| full-v2 base + top-up (5 arms, TB2) | ~170–180/arm | ~45–55 h sequential | ~$10 |
| authored full, base (5 arms) | 90 | ~5 h sequential | ~$1.1 |
| authored full, top-up worst case (5 arms) | up to 210 | up to ~11 h | ~$2.5 |
| screen (moca + opencode, 51 cells × 3) | 306 | ~12–16 h (sharded) | ~$4–5 |
| authored-v1 audit (oracle + nop) | 12 | ~20 min | $0 |
| full milestone total (TB2 + authored, 5 arms) | ~930–1190 | ~50–75 h sequential | ~$13–16 |

Disk: 29 GB free today; Go images ≈ 0.5 GB each, .NET SDK images ≈ 1 GB+ each; prune between tasks
(`make prune`); screens and `all` runs must stay sharded.

## 10. Risks, rejected options, open decisions

- **Ceiling risk:** 17/25 cells are saturated for all arms; the screening may find few extra
  discriminating cells in the 89. Gate in Task 4.3 (candidate count < 8 → keep full-v1). If the TB2
  pool cannot reach ±5 pt resolution even at 40 cells × k=10, `on par` will stay rare and the honest
  verdict remains `undetermined` — say so on the page, do not loosen δ after seeing the data.
- **Rejected: composite "better overall" verdict** (correctness + tokens + time into one number) —
  weights are arbitrary and the site's 50/25/25 index is already descriptive only.
- **Decided (user, 2026-12-19): authored cells run with core and full and count towards the overall
  score** — as separate jobs (D8/D12), in their own site section, included in the overall score
  (D11), never presented as terminal-bench numbers. AGENTS.md's local-only rule is amended in Task 7.1
  to match. Risk: the union gives the 6 authored cells ~13–14 % of the weight at 36–40 TB2 cells; if
  that turns out too heavy or too light, change the weighting in one place (D11 / `merge_arm_cells`)
  and say so — never switch weights silently mid-round.
- **Rejected: Windows-native Go cells (job objects, LockFileEx)** — the harness has no Windows runner;
  T2 tests the cross-process lock class on Linux instead.
- **Rejected: bUnit cell in wave 1** — needs bUnit/xUnit restore baked into a ~1 GB image; wave 2 once
  the .NET base image is proven by T4–T6.
- **Decided (user, 2026-12-19): overall-score weighting = option A, equal per cell** (D11). Rejected:
  50/50 per instrument (inflates the full-round CI halfwidth ~35 %, ≈8.4 → 11.3 pts, on a 6-cell k=3
  component; one authored cell flip = 2.78 pts) and a fixed authored % (adds an arbitrary constant —
  e.g. 20 % makes an authored cell 1.58× a TB2 cell in full but 0.5× in core). The authored share is
  list-dependent by design: 33.3 % core (12+6), 18.2 % full-v1 (27+6), ≈13.6 % full-v2 (38+6) — the
  frozen share is recorded in each pre-registration and never re-weighted after seeing outcomes.
- **Open:** `δ = 5 pts` — if the team prefers 3 pts, the CI requirement roughly doubles the cell count;
  decide before the first full-v2 round.
