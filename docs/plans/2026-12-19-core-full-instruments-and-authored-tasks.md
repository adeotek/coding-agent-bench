# Core/full instruments, version history and authored Go/.NET cells — implementation plan

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Status:** DRAFT — plan only. No code, list or doc outside this file has been changed; awaiting approval
(and the Hermes subset arm `cab-subset-hermes-20261219-121608-260489` must finish first).

**Goal:** Turn the bench into two sized instruments for its three jobs — a fast `core` set that tracks
moca release-to-release and gates regressions, and a powered `full` set that answers "is moca better,
worse, or on par" against OpenCode/Pi/Hermes — with per-axis verdicts (correctness, tokens, time),
a History page per moca version, and a small authored suite of Go/.NET coding-debugging tasks distilled
from real failure classes this project's own history surfaced (reproduced as generic, synthetic fixtures).

**Architecture:** Two frozen task-list files drive two new `render_config.py` profiles (`core`, `full`)
while `all` (the old `full`: all 89) and `audit` stay infrastructure. Stats stay where they are —
`compare_arms.py` owns the estimator and the decision rule, `build_site.py` imports it instead of
re-implementing readings, `bench_report.py` owns trial parsing. A new `regress.py` gates a `core` job
against a committed baseline; a new `history.html` plot reads `core` jobs; `topup_cells.py` produces
the second leg of a `full` round (extra attempts only where the arms disagree); `screen_cells.py`
derives the candidate cells for `full-v2` from a screen job.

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
| D8 | authored suite | 6 cells (3 Go, 3 .NET), local-only, separate instrument | never mixed into TB2 numbers (AGENTS rule) |
| D9 | `subset` profile | kept, deprecated (reproduces old rounds) | history stays reproducible |
| D10 | site summary/overall | only `full` (and legacy `subset`) jobs; `core` → History; `all` → hidden | screens are not comparisons |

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

### 2.3 Not instruments

- `all` (rename of today's `full`): terminal-bench@2.0 all 89 tasks, for screening and audits. Default
  attempts stay 3; never shown on Summary/Overall.
- `subset` (legacy), `smoke`, `audit` unchanged.

---

## 3. Metrics, verdicts, regression rules

### 3.1 Primary and per-axis metrics

- **Primary endpoint: correctness** — mean of per-cell pass rates over scoreable cells (unchanged),
  paired task-bootstrap 95 % CI + exact McNemar on majority flips (`compare_arms.pair_outcomes`).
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

Candidate = a finished `core` job for a moca release; baseline = `docs/moca-baseline.json`
(`{version, job, core, score, tokens_per_solved, median_agent_seconds, p90_agent_seconds, set_at}`).

| Level | Rule (any → level) |
|---|---|
| **FAIL** (exit 1) | job not a finished `core` run or core list mismatch; any anchor cell rate < 2/3 when baseline ≥ 2/3; any cell drops ≥ 2 of 3 attempts vs baseline; any new exception class > 10 % of trials; score drop CI upper ≤ 0 with McNemar p < 0.10; tokens/solved > 1.25× baseline; p90 agent time > 1.5× baseline |
| **WARN** (exit 0) | one-attempt slip on an anchor; score Δ in (−4, 0) pts with CI not excluding 0; tokens/solved or median time ratio 1.10–1.25× |
| **PASS** (exit 0) | none of the above — print "no regression detected at core-v1 resolution (~20 pts)" |
| **Baseline refusals** | baseline `core` ≠ candidate core list, or baseline job manifest not comparable on repo/dataset/agents → exit 2 |

`make regress ARGS="<job> [--update-baseline]"` wraps `python3 scripts/regress.py`. `--update-baseline`
is explicit and commits a new `docs/moca-baseline.json` row in the same PR as the release.

---

## 4. Site changes (`scripts/build_site.py`, `site/`)

1. **Kinds:** `kind = "comparison"` for `full`/`subset`; `"core"` for `core`; `"smoke"` unchanged;
   `"other"` (hidden) for `all`/audit. Summary and Overall keep only `comparison`; Runs lists
   comparison + smoke + core (core rows get a "core" chip); `all` jobs never appear.
2. **Verdict chips:** pairwise tables and the summary note use `verdict()` — `better` / `worse` /
   `on par (±5 pts)` / `undetermined`; the "No arm separates…" note becomes data-driven:
   name the on-par pairs (CI inside ±5) vs the undetermined ones.
3. **Instrument label:** Summary/Overall sub line names the task file of the arms' jobs
   ("full-v1 · 27 cells · k=3" from manifest `dataset.task_list_sha256` → `docs/tb2-*.txt` map by sha;
   fall back to cells count), and the Run pages show "core-v1 (12 cells)".
4. **`site/history.html` (new):** moca version timeline from `core` jobs (agent moca, codemode off),
   sorted by start; one row per version: version, date, core score + 95 % CI, tokens/solved,
   median / p90 agent time, solved/attempts, exceptions, run link. SVG line chart of score vs version
   with CI whiskers (a tiny `svg_trend` helper; deterministic; dark theme). Empty state when no core
   runs: one line saying how to run one. Nav link "History" added in `page()` (`build_site.py:531–550`).
5. **Scoring section** (already shipped 2026-12-19) stays descriptive; no weight changes.

---

## 5. Authored Go/.NET cells derived from historical failures (`tasks/authored/`)

**Constraint (user):** coding/debugging tasks only; prefer Go or .NET over Python/JS/TS.
**Fixtures are synthetic and generic:** no repository, package, module path, identifier, namespace,
path or file from any real project or package is copied or named. Each fixture is written fresh with
generic names (`example.test/<slug>` Go modules, `Widgets.Ui` / `Gate.Lib` .NET projects) and only
reproduces the failure *class*; provenance in `docs/authored-tasks.json` records the failure class,
never a source repository, package or host.
**Rules (repo):** `tasks/authored/*` are **local-only** (`LOCAL_TASKS`), never terminal-bench numbers,
never mixed into TB2 sweeps; every task must pass **oracle 1.0 / nop 0.0** via
`./scripts/audit-local.sh tasks/authored/<task>`. Provenance recorded in `docs/authored-tasks.json`
(analogous to `docs/task-repairs.json`).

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
  (correctness mean of per-cell rates, k=3, same tokens/time axes), states **local-only**.
- `render_config.py`: new profile `authored` → `LOCAL_TASKS=tasks/authored` semantics
  (`dataset.path = tasks/authored`, `task_names` from `docs/authored-v1.txt`); `AGENTS` default all four.
  `make authored` runs it with `JOB_LABEL=authored`. Site **does not** show local jobs (AGENTS rule);
  results go to `bench_report.py`/terminal only. (Surfacing them on a clearly-marked local-only page is
  a separate policy decision — not in this plan.)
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

- `Makefile`: `.PHONY` add `core all authored regress`; targets:
  `core: ## run the core-v1 instrument (12 cells × 3 attempts)`, `all: ## run all 89 Terminal-Bench 2.0 tasks (expensive)`, `regress`, `authored`.
  Keep `full` (now `full-v1`), `subset` with a "(legacy)" comment.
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

### Phase 3 — History page and reliability fields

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

**Task 3.2 — kinds + History page (`build_site.py`)**

- `load_jobs` (`build_site.py:172–173`): map
  `profile in ("subset", "full")` → `"comparison"`, `profile == "core"` → `"core"`,
  `profile == "smoke"` → `"smoke"`, else `"other"` (`all`, unknown).
  Summary (`render_summary_page:855`) and Overall (`render_overall_page:964`) already filter
  `kind == "comparison"`, so core/all stay off both pages without further changes.
- Runs: in `build()` (`:1307–1316`), iterate `visible = [j for j in jobs if j["kind"] != "other"]`
  for `runs.html` and the per-run pages (and `keep`), so `all`/screen jobs get neither a run page nor
  a runs row; `core` and `smoke` stay listed. Update the `render_runs_page` subtitle ("comparison runs,
  core runs and smoke gates") and the `build()` print line to `4 index pages`.
- `moca_history(jobs, task_side)`: filter `kind == "core"`, agent moca, `job_codemode == "off"`; per job
  compute stats via `compare_arms.arm_stats` (build an arm through the existing `arms_from_jobs` path then
  call `cells_of`/`arm_stats`), produce rows sorted by `started_at`.
- `svg_trend(points)` helper (~50 lines): deterministic SVG line+whisker chart (x = version order,
  y = score %, CI bars) in the dark palette.
- `render_history_page(jobs, task_side)` → `site/history.html` using `page(..., active="history", ...)`;
  add `("history.html", "history", "History")` in `page()`'s `links` (`:532–536`).
- Empty state: `<div class="note">No core runs yet. Run ... AGENTS=moca JOB_LABEL=vX ./scripts/bench.sh run core -y</div>`.
- Update `build()` (`:1297`) to write `history.html` (3 index pages become 4 — update the print line).
- Tests (`test/build_site_test.py`): add a synthetic `cab-core-...` job (reuse `make_job` with agent moca,
  version v0.9.3, tasks `fix-git` + `dna-assembly`); assert `history.html` exists, contains `v0.9.3`,
  the score; assert the core job does not appear in `index.html`'s arms; assert index still passes.
- Verify: `make test && make site`.
- Commit: `[feat:bench] Site: History page (core-v1 version timeline) and job kinds`.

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
- Write the list (one task per line); print one command per arm:
  `TASK_FILE=<out> AGENTS=<arm> N_ATTEMPTS=<target_k - 3> JOB_LABEL=<arm>-topup ./scripts/bench.sh run full -y --max-retries 1`
  and the pooled compare line `label=<arm>=<base>+<topup>`.
- Tests `test/topup_cells_test.py` with synthetic jobs: unanimous/no-verdict/mixed/disagree cases → the
  expected selection; not-finished job refused.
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

- CLI: `regress.py <core-job> [--baseline docs/moca-baseline.json] [--update-baseline] [--json]`.
- Load core job & baseline via `bench_report`/`compare_arms` helpers; require the baseline core list sha
  equal to the candidate's (compare `manifest.dataset.task_list_sha256` or the task-name set).
- Implement the §3.2 thresholds as a list of `(level, message)`; print a table; exit 1 on any FAIL,
  2 on usage/baseline mismatch, 0 otherwise. `--update-baseline` writes/updates the JSON (only when the
  call is explicit; never implicit).
- Tests `test/regress_test.py` with synthetic core job dirs (`make_job`-style fixtures copied from
  `test/build_site_test.py`): pass case; anchor < 2/3 → FAIL; tokens 1.3× baseline → FAIL; score drop
  with p<0.10 CI below 0 → FAIL; time p90 1.6× → FAIL; tiny non-significant dip → WARN; mismatched
  core list → exit 2.
- Add `test/regress_test.py` to Makefile `test`.
- Commit: `[feat:bench] regress: the moca core-v1 release gate`.

**Task 5.2 — baseline + `make regress` + workflow doc**

- `docs/moca-baseline.json` seeded by running core on the current moca (after Hermes round; use the
  fresh core job, not a legacy subset job).
- Makefile: `regress: ## gate a core-v1 job against the moca baseline (ARGS="<job>")`.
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

- `docs/authored-v1.txt` (6 names), `docs/prereg-authored-v1.md`, `docs/authored-tasks.json` (provenance:
  failure class only — no repository/package names — audit job ids, language, local-only flag).
- `render_config.py`: profile `authored` → dataset `{path: tasks/authored, task_names: read("docs/authored-v1.txt")}`
  (set `LOCAL_TASKS=tasks/authored` semantics in code — it is the same as `LOCAL_TASKS` but defaulted);
  `DEFAULT_ATTEMPTS["authored"] = 3`; allow `LOCAL_TASKS` to still override.
- Makefile `authored` target; test in `test/bench_instruments_test.py` that `authored` renders `dataset.path`
  and the 6 task names.
- Verify: `make test`, `./scripts/audit-local.sh tasks/authored`.
- Commit: `[feat:bench] authored-v1 instrument: six Go/.NET cells from real failure history`.

### Phase 7 — Docs, site rebuild, PR

**Task 7.1 — README**

- Sections: "Two instruments" (core/full/all, tables, commands), "Verdicts" (better/worse/on par/undetermined,
  δ), "History page", "Release gate" (runbook), "Authored suite" (local-only rule, 6 cells, table with
  failure classes), layout entries for every new file, the "profiles" table. Add the new job-profile
  rows to the knobs table if any (`N_ATTEMPTS` unchanged).
- Update AGENTS.md: layout bullets for `agents`/scripts/tests; the `render_config.py` contract line
  (profiles list); `build_site.py` bullet (History, verdicts, kinds); `scripts/regress.py`,
  `scripts/topup_cells.py`, `scripts/screen_cells.py` bullets; `docs/tb2-core-v1.txt`,
  `tb2-full-v1/v2.txt`, `moca-baseline.json`, `authored-tasks.json` entries; the "PR-only main" unchanged.
- Commit: `[docs:bench] Document the core/full instruments, verdicts, gate and authored suite`.

**Task 7.2 — site rebuild + visual check**

- `make site`; open `site/history.html`, `site/index.html`, `site/overall.html`, `site/runs.html` in the
  headless browser: dark theme intact, no horizontal overflow at 765/390 px, History renders (or the empty
  state), verdict chips present, no `ollama`/local strings.
- Commit: `[chore:bench] Site: rebuild with history page`.

**Task 7.3 — PR**

- Branch `feat/core-full-instruments` from `main`; PR title
  `[feat:bench] Core/full instruments, version history, regression gate, authored Go/.NET cells`;
  body: the measurement summary (from §1), the decision register (D1–D10), the phase→commit map, the
  verification ladder run, the spend used, and the open items (screen run waits for approval; authored
  wave 2 bUnit cell deferred). **Do not merge without the user's explicit approval.**

---

## 7. Runbook (after this plan is implemented)

```bash
# per moca release (goal 1 + 3) — ~1.5 h, ~$0.45
AGENTS=moca JOB_LABEL=v0.9.3 ./scripts/bench.sh run core -y --max-retries 1
JOB=$(ls -td results/jobs/cab-core-* | head -1 | xargs basename)
make regress ARGS="JOB"                     # PASS / WARN / FAIL; --update-baseline only on acceptance
make site                                   # History gets the new row

# milestone comparison round (goal 2) — full-v2, all arms, sequential
./scripts/bench.sh run full -y --max-retries 1               # arms: moca, opencode, pi, hermes
python3 scripts/topup_cells.py <full-job>                    # warns + prints the top-up legs
# run the printed top-up commands, then pool in compare_arms:
python3 scripts/compare_arms.py moca=<base>+<topup> opencode=<base>+<topup> \
  pi=<base>+<topup> hermes=<base>+<topup> --out docs/bench-<date>.md
make site
```

## 8. PR / commit grouping

| Phase | Commits | Gate before merge |
|---|---|---|
| 0 | 4 docs commits (0.1–0.4) | `make test` still green; list checks in §6 |
| 1 | 3 commits (render_config + test + docs) | `make test`; `render_config.py core/full/all` dry renders |
| 2 | 2 commits (compare_arms verdict + site) | `make test`; `make site`; headless check |
| 3 | 2 commits (stats + History) | `make test`; `make site`; headless check at 390 px |
| 4 | 2 code commits + gated screen commit | tools' tests; screen only after spend approval |
| 5 | 2 commits (regress + baseline) | `regress_test`; one real core job passes/warns as expected |
| 6 | 6 task commits + 1 instrument commit | `audit-local` oracle 1.0/nop 0.0 each; `make test` |
| 7 | docs, site, PR | full `make test` + `make site`; README/AGENTS diff review |

## 9. Budgets (measured unit costs from §1)

| run | trials | wall clock (N_CONCURRENT=2) | spend |
|---|---|---|---|
| core (moca only) | 36 | ~1.4 h | ~$0.45 |
| core (all arms) | 4 × 36 | ~1.5–3 h/arm | ~$1.5 |
| full-v2 base (per arm) | ~108 | moca ~4.2 h; Hermes ~11 h | ~$1.4 |
| full-v2 + top-up (5 arms) | ~170–180/arm | ~45–55 h sequential | ~$10 |
| screen (moca + opencode, 51 cells × 3) | 306 | ~12–16 h (sharded) | ~$4–5 |
| authored-v1 audit (oracle + nop) | 12 | ~20 min | $0 |
| authored-v1 (moca × 6 cells × 3) | 18 | ~30–45 min | ~$0.2 |

Disk: 29 GB free today; Go images ≈ 0.5 GB each, .NET SDK images ≈ 1 GB+ each; prune between tasks
(`make prune`); screens and `all` runs must stay sharded.

## 10. Risks, rejected options, open decisions

- **Ceiling risk:** 17/25 cells are saturated for all arms; the screening may find few extra
  discriminating cells in the 89. Gate in Task 4.3 (candidate count < 8 → keep full-v1). If the TB2
  pool cannot reach ±5 pt resolution even at 40 cells × k=10, `on par` will stay rare and the honest
  verdict remains `undetermined` — say so on the page, do not loosen δ after seeing the data.
- **Rejected: composite "better overall" verdict** (correctness + tokens + time into one number) —
  weights are arbitrary and the site's 50/25/25 index is already descriptive only.
- **Rejected: mixing authored cells into core/full** — local-only rule in AGENTS; a separate instrument
  keeps them honest.
- **Rejected: Windows-native Go cells (job objects, LockFileEx)** — the harness has no Windows runner;
  T2 tests the cross-process lock class on Linux instead.
- **Rejected: bUnit cell in wave 1** — needs bUnit/xUnit restore baked into a ~1 GB image; wave 2 once
  the .NET base image is proven by T4–T6.
- **Open:** whether to surface authored-suite results on the site (currently excluded by the
  local-dataset rule). Default: no; results live in `bench_report.py`. Revisit after wave 1.
- **Open:** whether `full` should also include the authored cells as a separate column/bloc — default no.
- **Open:** `δ = 5 pts` — if the team prefers 3 pts, the CI requirement roughly doubles the cell count;
  decide before the first full-v2 round.
