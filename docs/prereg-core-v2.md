# Pre-registration — core-v2 instrument and two-stage moca release gate (2026-12-25)

**Status: FROZEN 2026-12-25** (user-confirmed, after one pre-freeze swap: `mteb-retrieve` →
`torch-pipeline-parallelism`). Nothing here has been measured on a paid trial yet. Once the first
paid `core-v2` trial starts (`k = 6` baseline seed) nothing above the `Outcome` section changes; any
further change means a new version file (`docs/tb2-core-v2.txt` → `docs/tb2-core-v3.txt`,
`docs/prereg-core-v3.md`). `docs/tb2-core-v1.txt`, `docs/prereg-core-v1.md` and the 2026-12-19–24
`core-v1` results stay frozen as history; `docs/moca-baseline.json` (schema 1, seeded for `core-v1`
at `k = 3`) is not edited retroactively — a `core-v2` baseline is a new schema-2 entry seeded at
`k = 6` on an accepted release (paid, separate approval, not yet run).

## Purpose

Goals 1 and 3 of the bench: a fast instrument that tracks **moca** release-to-release and gates a
release against the last accepted baseline. `core` answers "did anything regress at all?"; it does
not try to establish whether moca is better/worse than the other agents (that is `full`).

## Why core-v1 is replaced

The 2026-12-19–24 evidence (see `docs/plans/2026-12-25-benchmark-reliability-and-scoring-plan.md`):

1. **`extract-elf` is ambiguous and contaminated.** Its prompt example (`4194304 = 0x400000`)
   conflicts with PIE `p_vaddr = 0`: moca scored 5/10 on it at v0.9.5 in `full-v2` (1/3 base leg)
   while the `core-v1` v0.9.5 baseline recorded `3/3`. Three moca trials fetched the upstream
   benchmark solution (`cab-core-v0.9.2`, `cab-core-v0.9.6`, `cab-core-v0.9.7`).
2. **A `k = 3` baseline overfits lucky draws.** At a true 50 % pass rate, drawing `≤ 1/3` happens
   50 % of the time; the v0.9.7 gate's sole FAIL was exactly that on a 50 % cell.
3. **Signal cells cannot carry immediate-FAIL weight.** At `k = 3` seven noisy cells give a
   family-wise false-positive rate > 50 % per release for an identical binary.
4. **Live web access contaminated 48 trials.** With web toolkits on (Hermes 31, moca 17) agents
   fetched `solution/solve.sh` / `tests/test_outputs.py` from GitHub mirrors. `core-v2` runs with
   the native web search/fetch policy disabled (see *Web policy* below).

## Instrument

- **Task list:** `docs/tb2-core-v2.txt` — **14 cells**, frozen 2026-12-25: **6 anchors** and
  **8 signals**, spanning 11 categories in `docs/tb2-meta.json`. File sha256 `d1855873…1b5a`;
  rendered list sha256 `9cc69b55…b870` (`sha256_json` of the sorted task names, the value
  `regress.py` checks against `tb2.list_sha`). No cell is on `docs/tb2-watch.txt` or in
  `docs/task-side.json`; every cell is in `docs/tb2-measurable.txt`.
- **Roles are explicit in the list** (`<task> anchor|signal`) and frozen into the baseline
  (`tb2.roles`) so a role can never change silently under a stored baseline.
- **Attempts:** Stage-1 release gate `k = 3` per cell (`N_ATTEMPTS` default for `core`);
  **baseline seeded at `k = 6`** per cell (one `N_ATTEMPTS=6` job, or two pooled `k = 3` jobs
  `core1+core2` on the same commit/version/model); Stage-2 confirmation adds `k = 7` on the
  flagged signals (pooled `k = 3 + 7 = 10`).
- **Arms:** `AGENTS=moca` per release; all arms can run `core` on demand as a cheap cross-check.
- **Command:** `AGENTS=moca JOB_LABEL=v<version> ./scripts/bench.sh run core -y --max-retries 1`;
  baseline seed: `N_ATTEMPTS=6 ...` (or two `k = 3` jobs).
- **Unit:** a cell's rate is solved / scored attempts (a no-verdict trial leaves the denominator,
  never scores 0); the score is the mean of the 14 per-cell rates.
- **Resolution statement:** at `k = 3` on 14 cells the task-bootstrap 95 % CI half-width is roughly
  ±10 pts; `core` cannot resolve swings below ~20 pts. It is a release gate, not an A/B proof.

### Cell list with evidence (moca, `results/jobs/`, 2026-12-25)

Current legs = `core` jobs v0.9.2–v0.9.7 (5 × k = 3 = 15 attempts each) + `full-v2` moca v0.9.5
(k = 10 where topped up; the four screened cells also have screen-job k = 3). Contamination from
`scripts/audit_contamination.py`; a cell kept for a role has **0 contaminated trials on its current
full-v2 legs** except the three flagged historical passes (all pre-`web_policy`, all passed).

| cell | role | category | core v0.9.2–v0.9.7 | full-v2 v0.9.5 | current total | contamination | exceptions |
|---|---|---|---|---|---|---|---|
| `fix-git` | anchor | software-engineering | 15/15 | 3/3 | 18/18 (100 %) | 0 | — |
| `mailman` | anchor | system-administration | 15/15 | 3/3 | 18/18 (100 %) | 0 | — |
| `overfull-hbox` | anchor | debugging (LaTeX) | 14/15 | 3/3 | 17/18 (94 %) | 0 | — |
| `multi-source-data-merger` | anchor | data-processing | 15/15 | 3/3 | 18/18 (100 %) | 0 | — |
| `password-recovery` | anchor | security | 15/15 | 3/3 | 18/18 (100 %) | 1 old (`v0.9.2` core, passed) | — |
| `custom-memory-heap-crash` | anchor | debugging (C++ binary) | not on core | 3/3 (+subset 6/6) | 9/9 (100 %) | 0 | — |
| `pytorch-model-cli` | signal | model-training | 6/15 | 3/10 | 9/25 (36 %) | 0 | — |
| `sanitize-git-repo` | signal | security | 13/15 | 5/10 | 18/25 (72 %) | 0 | — |
| `large-scale-text-editing` | signal | file-operations | 11/15 | 10/10 | 21/25 (84 %) | 0 | — |
| `dna-assembly` | signal | scientific-computing | 6/15 | 1/10 | 7/25 (28 %) | 1 old (`v0.9.3` core, passed) | — |
| `query-optimize` | signal | data-science | not on core | 3/10 (+screen 1/3) | 4/13 (31 %) | 0 | — |
| `video-processing` | signal | video-processing | not on core | 6/10 (+screen 1/3) | 7/13 (54 %) | 0 | — |
| `model-extraction-relu-logits` | signal | mathematics | not on core | 8/10 (+screen 0/3) | 8/13 (62 %) | 0 | — |
| `torch-pipeline-parallelism` | signal | software-engineering | not on core | 4/10 (+screen 1/3) | 5/13 (38 %) | 1 old (screen 2026-12-20, passed) | — |

**Excluded / swapped cells (data-driven):** the plan named `db-wal-recovery` (23/25 = 92 % — above
the 35–80 % signal band; anchor alternate), `torch-tensor-parallelism` (22/24 = 92 % with 2 moca
contaminated passes and a `VerifierTimeoutError`), `polyglot-c-py` (12/13 = 92 %, anchor alternate)
and `gcode-to-text` (2/10 = 20 % with `AgentTimeoutError`) as signal examples; `custom-memory-heap-crash`
replaces `extract-elf` as the binary/system anchor. **`mteb-retrieve`** was in the initial proposal
(6/13 = 46 %, 0 contamination) but was dropped before freezing: its **21.5 GB Docker image** is too
heavy for the fast, non-sharded per-release gate, and `data-science` is already covered by
`query-optimize`; **`torch-pipeline-parallelism`** (5/13 = 38 %, 0 exceptions, clean numerical
verifier; PyTorch distributed / `software-engineering`) takes the slot. Its one contaminated moca
pass is in the 2026-12-20 screen leg (`torch-pipeline-parallelism__QLN9WsC`, 1/3, passed) — the
full-v2 legs are clean and `WEB_POLICY=disabled` plus the gate's contamination FAIL guard it going
forward. Other excluded candidates: `gpt2-codegolf` (2 moca contaminants + `AgentTimeoutError`),
`caffe-cifar-10` and `raman-fitting` (timeouts; 1 contaminant), `install-windows-3.11` (2
contaminants), `dna-insert` (0/10), `gcode-to-text` (timeouts), `winning-avg-corewars` (timeout,
only k = 6).

## Decision rule for the instrument (shared with the bench's `verdict()`)

- **better / worse:** CI excludes 0 **and** exact McNemar on majority flips has p < 0.10 (the
  instrument-level score; kept for comparability with `core-v1`).
- **on par:** 95 % CI inside ±5 pts (δ = 0.05). **undetermined:** anything else.
- **Secondary axes:** a difference needs a CI excluding 1.0 and ≥ 20 % separation.

## Web policy (parity contract v2, locked 2026-12-25)

`WEB_POLICY=disabled` is the default for every rendered job. Per arm:

| arm | control | effect |
|---|---|---|
| OpenCode v2 | Harbor's shared `disable_web_search: true` | `permission: {websearch: "deny", webfetch: "deny"}` in `opencode.json` |
| Hermes | `disable_web_search: true` → `agents/hermes.py` writes `agent.disabled_toolsets: ["web", "browser"]` into `config.yaml` | `web_search`, `web_extract`, `browser_*` stripped from the `hermes-cli` bundle (41 → 35 tools, verified) |
| Pi | no native web/browser tool exists; `default_tools` is the 7 file/terminal built-ins | structurally web-less; `PiOptions` refuses any `web*`/`browser*` name |
| moca | **no supported switch in v0.9.7** (`web` is one of the eight always-registered built-ins; the config decode is strict) | **declared residual**: the arm keeps live `web` access; `MocaOptions` refuses `disable_web_search=true` instead of faking parity |

Declared residuals: (a) the moca `web` tool above; (b) every arm with a shell can still `curl`
the network — `WEB_POLICY` controls native web tools, not the sandbox; (c) `WEB_POLICY=default`
is a recorded escape hatch (manifest knob) that leaves the arms untouched. The guard for (a)–(b)
is detection: `make contamination` audits every trial, and any contaminated candidate trial is a
**gate FAIL** (§ gate below). `regress.py` refuses (`exit 2`) when baseline and candidate disagree
on `model`, `effort` or `web_policy`.

**Decision on the moca residual (2026-12-25):** wait for a real `moca` `web` disable switch
(upcoming v0.9.8); **no container-level egress guard** is added — it is too fragile for tasks whose
setup/verifiers need outbound HTTPS. The honest refusal in `agents/moca.py` (`MocaOptions` refuses
`disable_web_search=true`), the declared residual under `WEB_POLICY=disabled`, and the
`make contamination` + `regress.py` contamination FAIL guard stay in place until then.

## Regression gate (`scripts/regress.py`, thresholds fixed here)

A release is **two slots** (D12): a `core` slot — one `cab-core-*` job, or a `+`-pooled set
(`core1+core2`, e.g. base + Stage-2 confirmation) whose union of tasks equals the baseline list —
and one `cab-authored-*` job (authored-v1 stays at `k = 3`). Every job in both slots must be a
finished `moca` job from the same repo commit, version and model; the policy triple
(`model`, `effort`, `web_policy`) must match the baseline (else refusal, exit 2).

For a baseline cell with `s_b / k_b` and a candidate cell with `s_c / k_c` scored attempts:
`expected_c = floor(k_c × s_b / k_b)`, `drop = expected_c − s_c`,
`rate_drop = s_b/k_b − s_c/k_c`. A cell whose candidate rate is missing (all no-verdict) is
skipped, never scored 0.

| level | rule |
|---|---|
| **FAIL** (exit 1) | candidate job unfinished; **anchor** (or authored) cell: baseline rate ≥ 80 % and candidate rate < 2/3, or `drop ≥ 2`; **signal** cell pooled to `k_c ≥ 6`: `drop ≥ 2` **and** one-sided Fisher exact vs the baseline cell has `p < 0.05` **and** `rate_drop ≥ 25 pts`, **or** `0/10` (or worse) where the baseline rate ≥ 50 %; any new exception class > 10 % of scored trials; `AgentTimeoutError` (any Timeout) rate > baseline + 10 pts; instrument/overall score drop with CI upper ≤ 0 and McNemar p < 0.10; `tokens/solved > 1.25×` **and** paired per-task median token ratio bootstrap CI lower > 1.10×; `p90` agent time > 1.5× baseline; **any contaminated candidate trial** |
| **CONFIRM_NEEDED** (exit 3) | **signal** cell with `drop ≥ 2` at `k_c < 6` (Stage 1, typically `k = 3`): no FAIL is recorded for the cell; the gate prints the exact Stage-2 command `TASK_NAMES=<flagged> N_ATTEMPTS=7 AGENTS=moca JOB_LABEL=<version>-core2-confirm ./scripts/bench.sh run core` and the pooled re-gate line. If any FAIL is also present the exit is 1 (FAIL wins). |
| **WARN** (exit 0) | anchor/authored one-attempt slip (`drop == 1`); signal cell pooled to `k_c ≥ 6` with `drop ≥ 2` but the Fisher criterion not met; score Δ in (−4, 0) pts with CI not excluding 0; `tokens/solved` 1.10–1.25× **or** > 1.25× without the paired per-task confirmation; paired per-task median token ratio ≥ 1.10× with CI lower > 1.0; fresh (uncached) input tokens/solved > 1.25×; estimated `$/solved` > 1.25×; median agent time 1.10–1.25×; baseline contains contaminated trials; overall drop with p ≥ 0.10 |
| **PASS** (exit 0) | none of the above — prints "no regression detected at core-v2 resolution (~20 pts)" |
| **refusal** (exit 2) | not two slots; a `core` slot that is not `cab-core-*` or an authored slot that is not a single `cab-authored-*`; pooled jobs disagree on agent/version/model/effort/web_policy or repo commit; job lacks task names; baseline schema ≠ 2; baseline/candidate `model`, `effort` or `web_policy` mismatch; TB2 or authored task-list sha/tasks mismatch; baseline missing blocks; seeding (`--update-baseline`) with any core cell `< 6` attempts, unfinished jobs, or a core list whose annotated roles do not match the job's tasks |

**Diagnostics, not gates:** fresh input tokens/solved, estimated `$/solved` (from
`docs/model-pricing.json`), per-task paired token ratios, timeout rate and contamination counts are
recorded in the baseline (`schema: 2`) and printed/JSON'd on every gate run.

`--update-baseline` is explicit and commits a new schema-2 `docs/moca-baseline.json` entry in the
same PR as the accepted release; it is never implicit, and it refuses a `k = 3` core draw.

## Outcome

**Frozen 2026-12-25.** The `core-v2` baseline has since been seeded:

- **Seed (2026-12-26):** moca v0.9.5, model `opencode-go/deepseek-v4.1-flash`, effort `low`,
  `web_policy=disabled`, repo `93cb411`. Core slot
  `cab-core-v0.9.5-core2-baseline-20261225-231936-3100343` (`N_ATTEMPTS=6`, 14 cells × 6 = 84
  trials, 2 h 43 m, 0 exceptions) + authored-v1 slot
  `cab-authored-v0.9.5-core2-baseline-20261225-230932-2988054` (6 cells × k=3 = 18 trials, 18/18).
  `regress.py <core> <authored> --update-baseline` wrote the schema-2 `docs/moca-baseline.json`:
  **TB2 72.6 %** (all six anchors 6/6; signals: dna-assembly 1/6, pytorch-model-cli 2/6,
  query-optimize 1/6, large-scale-text-editing / sanitize-git-repo / torch-pipeline-parallelism /
  video-processing 4/6, model-extraction-relu-logits 5/6), **authored 100.0 %**, **overall 80.8 %**
  (95 % CI 67.5–91.7 %), k_min 6.
- **Known residual — moca contamination (WARN):** `make contamination` flags **3/84** moca trials
  (`dna-assembly` one failed trial, `bench_repo_url`; `torch-pipeline-parallelism` two **passed**
  trials, `bench_repo_url` + `canary_with_fetch` + `solution_fetch_url`). This is the declared moca
  residual (no web switch before v0.9.8). The baseline records `tb2.contaminated_trials = 3`; the
  gate prints `baseline contains 3 contaminated trial(s)` as a WARN, and **any contaminated
  candidate trial is still a FAIL**. `torch-pipeline-parallelism` (4/6, two passes fetched the
  solution) is therefore an inflated baseline cell until moca ships a web switch and the baseline
  is re-seeded — read that cell's rate with suspicion.
- `scripts/regress.py --core-list` now defaults to the repo-relative `docs/tb2-core-v2.txt`; the
  baseline stores a relative `core_list`, not a local absolute path.
- No release has been gated against this baseline yet; `--update-baseline` remains explicit.
