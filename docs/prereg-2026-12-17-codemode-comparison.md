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
