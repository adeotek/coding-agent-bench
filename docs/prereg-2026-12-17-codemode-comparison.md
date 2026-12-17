# Pre-registration — moca codemode / model / agent comparison (2026-12-17)

**Status: PRE-RUN. Written and committed before the first trial. Nothing above the Outcome section
may be edited once the run starts; the outcome is appended below a rule and any deviation is listed
there.**

## Why this round exists

- **moca v0.9.0 shipped `codemode`** — an experimental, opt-in tool surface that replaces the eight
  built-in tools with one `codemode` tool the model drives with a JavaScript program. moca's own
  campaign (336 sessions, two fixtures, `opencode-go/deepseek-v4.1-flash`, $6.66) measured **0.74
  tokens per solved task** on a 97-file bulk change and **1.25** on a small read-only join. Nothing
  here has measured the switch on Terminal-Bench tasks.
- **The pins are stale.** moca `v0.8.3`, OpenCode `2.3.2`, Pi `1.6.0` date from 2026-11-21, and the
  v0.8.3 release-check round was never finished: its ranking-cell arm
  (`cab-subset-20261121-031727-2823938`) hit the Go monthly usage limit and scored 18/18
  zero-token trials. So no v0.8.x or v0.9.x rate is a measured release result here.
- **A local model arm was requested**: `ollama/qwen4:35b-a3b` on the LAN Ollama server
  (`OLLAMA_BASE_URL` and `OLLAMA_CONTEXT_WINDOW=131072` live in `.env`, not in tracked files — the
  server's `serving_context_length` is 131072, its Modelfile reports no `num_ctx`).

## Arms (all pinned; one job per arm; the only difference inside a pair is the named knob)

| arm | `JOB_LABEL` | agent | version | model | codemode |
|---|---|---|---|---|---|
| A | `moca-off` | moca | `v0.9.2` | `opencode-go/deepseek-v4.1-flash` | off |
| B | `moca-on` | moca | `v0.9.2` | `opencode-go/deepseek-v4.1-flash` | **on** |
| C | `moca-ollama` | moca | `v0.9.2` | `ollama/qwen4:35b-a3b` | off |
| D | `pi` | Pi | `1.10.0` | `opencode-go/deepseek-v4.1-flash` | — |
| E | `opencode` | OpenCode | `2.5.1` | `opencode-go/deepseek-v4.1-flash` | — |

moca is driven `--mode yolo` with `context.maxSteps = 250` in every arm; OpenCode `--auto`; Pi
headless. Harbor stays `0.25.0`. `N_CONCURRENT=2`, arms run sequentially, `--max-retries 1`.

## Task set and size

`docs/tb2-comparison-27.txt`: the 24-task comparison set (`docs/tb2-subset-24.txt`, byte-identical
first 24 tasks) plus four never-run measurable cells (`torch-tensor-parallelism`,
`pytorch-model-cli`, `modernize-scientific-stack`, `bn-fit-modify` — cells in `docs/tb2-all.txt`
with no agent trial in the store and not on `docs/tb2-watch.txt`).

The watch-list filter drops `build-cython-ext` (broken task), leaving **27 cells × 3 attempts = 81
trials per arm, 405 trials expected**. `configure-git-webserver` and `filter-js-from-html` run
but stay excluded from scores by `docs/task-side.json` (same set as every previous round).

## Metrics (computed from `results/jobs/`, never from a run log by hand)

1. **Correctness** — a trial is solved at `reward >= 1`; a cell's rate is solved attempts / 3; an
   arm's rate is the mean over the 27 cells with a Wilson 95 % interval. Secondary: partial credit
   (tests passed / run, `skipped` excluded) from `verifier/ctrf.json`. Exceptions are reported
   beside the rate, never inside the denominator; a `None` verdict is a no-verdict, never a fail.
2. **Speed** — median and mean **agent-phase seconds** per trial (`result.json`
   `agent_execution.started_at → finished_at`), p90, and agent-phase minutes per solved task.
   Trial wall time is reported too but the agent phase is the comparison number (it excludes
   image pull, setup and verifier).
3. **Token efficiency** — input tokens (including cache), cache tokens and output tokens per
   trial and per solved task; total tokens per solved task = (input + output) / solved count over
   the arm; `cost_usd` where the harness emitted one (zen arms; OpenCode ≥ 2.3.2 has been reporting
   `cost: 0` → `None` — an instrument gap recorded, not a reason to hold the pin). The ollama arm is
   free (moca reports `$0.0000` → `cost_usd` is `None`).

## Pairings and decision rules (fixed before the first trial)

- Pairs are compared **by task** (both arms ran every cell, k = 3 each): Δ = mean per-cell pass-rate
  difference; 95 % CI from a **task-cluster bootstrap** (2000 resamples, seed `20261217`); exact
  **McNemar** on the discordant cells only. A correctness difference is called only when the CI
  excludes 0 **and** McNemar p < 0.10; otherwise it is written as *no difference detected at this
  power*. With 27 cells the smallest all-one-direction split that clears p < 0.10 is **5 cells**
  (p = 0.0625; 4 cells is p = 0.125).
- **Tokens on vs off**: paired per-cell ratio of tokens per trial (input + output); a difference is
  called only at **≥ 20 % separation with the bootstrap CI excluding 1.0**. Ratios under 20 % are
  reported as numbers with "no change detected at this power".
- **Speed**: called only at **≥ 20 % median separation with non-overlapping bootstrap CIs**.
- **No ranking is claimed between arms whose intervals overlap** — the bench's own noise floor on
  this set is 13.5 % of cells per identical repeat.
- **Ollama arm** is descriptive against the deepseek arms: different model, different endpoint,
  zero price. No equivalence claim is made in either direction.

## Canaries and void conditions

- Smoke at each pin before a paid trial: moca v0.9.2 + ollama (`cab-smoke-smoke-ollama-20261217-011650-112539`,
  1/1, 7 388 input tokens parsed) and the deepseek arms verified through `make dry-run` and
  `make doctor` (model id listed by the provider catalog).
- A completed trial with 0 tokens and no timeout exception is a setup failure: the arm is **void**
  and re-run, not scored.
- **Codemode mechanism check**: every moca-on session's `session.systemPrompt` must carry the
  codemode tool description (`runs JavaScript in a sandboxed reactor`) and its transcript must
  contain `codemode` tool calls; every moca-off session must carry the eight-tool prompt. Counts go
  in the report. If an on-arm session shows the eight-tool prompt, that arm is void.
- Harbor must report 0.25.0 before and after the run; a mismatch voids the round.
- Every arm's manifest must agree with this file on model, version, `codemode`, task list and
  `n_attempts` before its numbers are read.

## Cost cap

**$25 total**, **$5 per zen arm preferred**; stop when exceeded and report partials as partials.
The ollama arm spends $0 (LAN server).

## Commands (one job per arm, sequential)

```bash
TASK_FILE=docs/tb2-comparison-27.txt N_ATTEMPTS=3 N_CONCURRENT=2 AGENTS=moca \
  JOB_LABEL=moca-off ./scripts/bench.sh run subset -y --max-retries 1

TASK_FILE=docs/tb2-comparison-27.txt N_ATTEMPTS=3 N_CONCURRENT=2 AGENTS=moca MOCA_CODEMODE=on \
  JOB_LABEL=moca-on ./scripts/bench.sh run subset -y --max-retries 1

TASK_FILE=docs/tb2-comparison-27.txt N_ATTEMPTS=3 N_CONCURRENT=2 AGENTS=moca \
  ZEN_MODEL=ollama/qwen4:35b-a3b JOB_LABEL=moca-ollama ./scripts/bench.sh run subset -y --max-retries 1

TASK_FILE=docs/tb2-comparison-27.txt N_ATTEMPTS=3 N_CONCURRENT=2 AGENTS=pi \
  JOB_LABEL=pi ./scripts/bench.sh run subset -y --max-retries 1

TASK_FILE=docs/tb2-comparison-27.txt N_ATTEMPTS=3 N_CONCURRENT=2 AGENTS=opencode \
  JOB_LABEL=opencode ./scripts/bench.sh run subset -y --max-retries 1
```

## Expected outcome (recorded before the run)

- **Correctness**: no pair among the four deepseek arms resolves at 27 × 3 attempts unless ≥ 5
  cells flip one way; ollama/qwen4 solves materially fewer cells than the deepseek arms (a 56 B MoE
  at Q4_K_M behind a 131 072-token window, driven by the same harness).
- **Tokens**: moca-on is expected to be **at parity or slightly dearer** than moca-off on this
  mixed set (the codemode campaign's own small-task penalty of 1.25), with the saving concentrated
  in `large-scale-text-editing`-style cells; moca is expected to use fewer tokens per solved task
  than Pi and OpenCode because of its smaller tool surface.
- **Speed**: ollama slowest; the three deepseek agents within ±30 % of one another.

## Reporting

`docs/bench-2026-12-17-codemode-comparison.md` (tables + SVG charts, derived by
`scripts/compare_arms.py` from `results/jobs/`), plus a row/column in `docs/moca-bench-report.md`
and `docs/agents-bench-report.md` in the same commit as the run.

---

## Outcome (written after the run — nothing above was edited)

**Complete.** Five arm jobs + one top-up job, 2026-12-17 01:26 → 23:21 EET (21.9 h wall), 438 trials,
$3.08 harness-reported for the three zen arms that report cost (moca-off $1.0173, moca-on $1.0812,
pi $0.9847; OpenCode reports `cost: null` on every trial; ollama $0). Harbor 0.25.0 before and after;
all six manifests agree with this file on pins, task lists and `n_attempts = 3`. Full tables, charts
and cell notes: [`bench-2026-12-17-codemode-comparison.md`](bench-2026-12-17-codemode-comparison.md).

| arm | job | scored trials | score (95 % task-bootstrap CI) | median agent time | tokens / solved | $ / solved |
|---|---|---|---|---|---|---|
| moca-off | `cab-subset-moca-off-20261217-015401-210288` | 61/75 | 81.3 % (66.7–93.3) | 1.7 min | 374 k | $0.0145 |
| moca-on | `cab-subset-moca-on-20261217-050228-535386` | 64/75 | 85.3 % (70.7–96.0) | 1.8 min | 424 k | $0.0155 |
| moca-ollama | `cab-subset-moca-ollama-20261217-012606-136960` | 39/75 | 52.0 % (36.0–68.0) | 15.0 min | 510 k | — |
| pi | `cab-subset-pi-20261217-080549-861454` | 59/75 | 78.7 % (64.0–92.0) | 1.6 min | 312 k | $0.0135 |
| opencode (pooled: main + top-up) | `cab-subset-opencode-20261217-114735-1267077` + `cab-subset-opencode-topup-20261217-183328-2346460` | 77/90 | 84.0 % (73.3–93.3; trial rate 85.6 %) | 1.8 min | 333 k | not reported |

**Decision rules, applied:**

- **Correctness** — no deepseek pair resolves: moca-on − moca-off **+4.0 pts** (CI −1.3…+9.4; majority
  flips 2 to on / 0 to off; McNemar p = 0.50); moca-off − pi +2.7; moca-off − opencode −2.7;
  pi − opencode −5.3; moca-on − pi +6.7 — all *no difference detected at this power*. On vs off flips
  `large-scale-text-editing` (1/3 → 2/3) and `pytorch-model-cli` (1/3 → 2/3) to on and `dna-assembly`
  (1/3 → 0/3) to off, none clear of the noise. moca-ollama is the round's only correctness difference:
  −29.3 pts vs moca-off (p = 0.039), −33.3 vs on (p = 0.004), −26.7 vs pi (p = 0.039), −32.0 vs
  opencode (p = 0.039).
- **Tokens on vs off** — 1.19× (CI 0.95–1.42): not called (under 20 % bar and CI covers 1). Output
  tokens alone 1.13× (CI 1.04–1.28): CI excludes 1 but below the bar — recorded, not called. The one
  token difference the round calls is OpenCode's output: 0.30× moca-off (CI 0.21–0.49).
- **Speed** — deepseek arms within noise (on ÷ off 1.08×, CI 0.95–1.31; all pair ratios 0.92–1.08).
  moca-ollama 5.35× moca-off (CI 3.62–8.01): difference, as expected.
- **Canaries** — smoke reward 1.0 on all four zen arms at these pins (`results/arms/smoke-chain.txt`);
  ollama smoke `cab-smoke-smoke-ollama-20261217-011650-112539`. No arm was void.
- **Codemode mechanism check** — moca-on: 81/81 sessions carry the codemode system prompt and 81/81
  trials made ≥1 `codemode` call (1 159 total, +7 `web`); moca-off: 81/81 tool-list prompt, 0
  codemode calls; moca-ollama: 81/81 tool-list prompt. All 243 sessions report `mocaVersion v0.9.2`
  (`scripts/codemode_check.py`).

**Against the expectations recorded above:**

- *No deepseek pair resolves at 27 × 3 unless ≥ 5 cells flip one way* — held (none did: max 2
  majority flips); *ollama solves materially fewer* — held, and by mechanism too (39/75 agent
  timeouts, 5.35× slower).
- *moca-on at parity or slightly dearer in tokens, saving concentrated in
  `large-scale-text-editing`-style cells* — the "parity or slightly dearer" half held (1.19×), the
  concentration half did **not**: per-trial total tokens on that cell were 1.10× (1.39 M vs 1.26 M);
  the per-solved drop there (1.26 M → 0.69 M) is 2/3 vs 1/3 solved, not cheaper trials.
- *moca fewer tokens per solved than Pi and OpenCode because of its smaller tool surface* — **not
  confirmed**: Pi 312 k is the leanest, OpenCode 333 k, moca-off 374 k, moca-on 424 k; no pair
  separates (all total-token CIs cover 1). The ordering is the opposite of the expectation but not
  resolvable at this power.
- *Speed: ollama slowest; three deepseek agents within ±30 %* — held (all deepseek pair ratios
  0.92–1.08; ollama 4.95–5.35×).

**Deviations from this pre-registration (the complete list):**

1. **A sixth job — the OpenCode top-up.** The opencode arm's job lost 17 trials to no-verdict
   failures (15 `AgentSetupTimeoutError` — Harbor's OpenCode `install()` apt-installs `nodejs`+`npm`
   from `ensure_system_dependencies`, which exceeded the 360 s setup cap under load — and 2
   `VerifierTimeoutError`), leaving 11 scoreable cells with fewer than 3 scored attempts. Those 11
   cells × 3 attempts were re-run in `cab-subset-opencode-topup-20261217-183328-2346460`
   (`N_ATTEMPTS=3`, `N_CONCURRENT=1`, `JOB_LABEL=opencode-topup`, `--agent-setup-timeout-multiplier 3`,
   `--verifier-timeout-multiplier 2`; 33 trials, 4.8 h, 31 verdicts: scoreable no-verdicts pooled =
   15 setup + 3 verifier). The two jobs are pooled as one arm in every table (compare_arms `+`
   pool); after pooling every scoreable cell has ≥3 scored attempts (15 at 3, 5 at 4, 5 at 5) and
   the pooled arm carries 90 scored attempts of 108. The arm's *score* is the mean of its 25 cell
   rates (84.0 %); its *trial rate* is 77/90 = 85.6 % — they differ because the pooled cells carry
   more attempts, and the score is the pre-registered quantity.
2. **No-verdict handling as registered**: the 18 scoreable no-verdict trials are excluded from
   denominators, not scored as failures; `AgentTimeoutError` trials (verifier still ran) count in
   the denominator as 0.0 — the ollama arm's 39 timeouts are inside its 52.0 %.
3. Nothing else moved: same task list, same pins, same Harbor, same knobs, no harness change while
   an arm ran (the comparison script's pooling/table fixes were committed after the arms closed and
   do not touch the bench path; two manifests record the tree dirty for that reason and only that).

**One-line answer.** At k = 3 on 25 scoreable cells, moca v0.9.2's `codemode` is not measurably
better or worse than the default tool surface on correctness (+4.0 pts, p = 0.50), speed (1.08×) or
total tokens (1.19×, CI 0.95–1.42); moca v0.9.2, Pi 1.10.0 and OpenCode 2.5.1 are one instrument on
this set (78.7–85.3 %, no pair separable); and a local `qwen4:35b-a3b` behind the same harness is
measured slower (5.35×) and behind (52.0 %, every pair p ≤ 0.039).

