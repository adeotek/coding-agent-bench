# Plan — Token Accounting Parity, Timeout Telemetry, and Capability Audits (2026-12-30)

Status: **proposed** (grounded in the `full-v3` four-arm audit, `docs/bench-2026-12-29-full-v3.md`, 672 trials across moca `v0.9.8`, OpenCode `2.6.7`, Pi `1.11.0`, and Hermes `v1.1.0`).

## Goals

Make cross-arm token and cost comparisons in `coding-agent-bench` **apples-to-apples across all four agents**, eliminate silent zero-token drops on timeouts, and surface capability mismatches (such as vision support) before spending money on a multi-hundred-trial round.

## Empirical Diagnosis (`full-v3` Evidence)

Auditing the 661 scored trials in `results/jobs/cab-full-*-full-v3-*` and `results/jobs/cab-full-*-topup-2026122[89]*` uncovered **three measurement defects** in the benchmark harness that distort token and cost comparisons across arms:

1. **OpenCode omits reasoning tokens from `n_output_tokens` and `final_metrics.total_completion_tokens` (critical):**
   - Harbor 0.25.0's upstream `opencode.py` (`_convert_events_to_trajectory`, lines 675–745) sums `tokens.output` into `total_output_tokens` and stores `tokens.reasoning` separately in per-step `metrics.extra["reasoning_tokens"]`, never adding it to `total_completion_tokens` or `context.n_output_tokens`.
   - Meanwhile **moca**, **Pi**, and **Hermes** all report reasoning tokens **inside** `n_output_tokens` (matching how providers bill output tokens).
   - Effect in `full-v3`: OpenCode was reported at **1.05 M output** (`9 k / solved`, `0.21×` moca) and `~$2.0355 est.` (`~$0.0175 / solved`), when its actual output + reasoning was **1.05 M + 3.26 M = 4.30 M** (`37.1 k / solved`, `0.85×` moca) and its uniform-priced cost was **$3.9875 ($0.0344 / solved)** — nearly **2×** the published figure.

2. **Hermes silently reports `0` tokens on every `AgentTimeoutError` trial (critical):**
   - Harbor 0.25.0's upstream `hermes.py` (`run()`, lines 739–765) runs `hermes sessions export /logs/agent/hermes-session.jsonl` only inside a `finally:` block *after* `hermes chat` exits.
   - When Harbor cancels the agent phase on `AgentTimeoutError` (`asyncio.CancelledError`), the post-exit export does not complete and `/logs/agent/hermes-session.jsonl` is left **0 bytes** (verified on `caffe-cifar-10__5ZyrAuy`: `hermes-session.jsonl = 0 B`, `hermes.txt = 467 B`).
   - Effect in `full-v3`: all **6 of Hermes's `AgentTimeoutError` trials reported 0 tokens** (hiding an estimated ~10–15 M input tokens), whereas moca's 5-second background mirror (`agents/moca.py:179-202`) faithfully captured **29.07 M input / 1.64 M fresh / 0.95 M output** across its 12 timeout trials.

3. **Silent capability parity gaps & unflagged missing telemetry:**
   - Nothing in `make doctor` or `scripts/compare_arms.py` flagged that moca v0.9.8 had `SupportsVision = false` on `opencode-go/deepseek-v4.1-flash` while OpenCode, Pi, and Hermes all used vision on 4 of the 28 tasks (`install-windows-3.11`, `gcode-to-text`, `video-processing`, `chess-best-move`), creating a 116.65 M vs 40.20 M–83.13 M token gap on those 4 cells alone.
   - `scripts/compare_arms.py` and `scripts/build_site.py` do not report how many scored trials (especially timeouts) had `n_input_tokens == 0`, so zero-token Hermes timeouts quietly deflate Hermes's `tokens/solved` and `$/solved` without warning on the site.

---

## Design Principles (Preserving Bench Contracts)

- **Never mutate frozen job outputs or rewrite historical reports:** `full-v3` (`results/jobs/cab-full-*-full-v3-*`, `docs/bench-2026-12-29-full-v3.md`) stays untouched as the historical record of that harness commit (`cf06db7`). Optional backfill/re-derivation in `compare_arms.py` must be strictly additive or clearly labeled when reading older `trajectory.json` files.
- **Never patch external agents to make one look better:** Adapter fixes only normalize **metric accounting** and **telemetry persistence** across Harbor's built-in adapters so every arm follows the same measurement contract.
- **Stdlib-only Python, unit-tested contracts, PR-only `main`:** Every change gets deterministic tests in `test/` verified by `make test`, updates `README.md` / `AGENTS.md` in the same PR, and lands via a branch + PR.

---

## Workstreams

### Workstream 1 — Normalize OpenCode Output & Reasoning Token Accounting (Priority: P0)

**Files:** `agents/opencode_v2.py`, `test/opencode_accounting_test.py` (new)

1. **Override `populate_context_post_run` in `OpenCodeV2` (`agents/opencode_v2.py`):**
   - Call `super().populate_context_post_run(context)` so upstream writes `trajectory.json` and populates `n_input_tokens`, `n_cache_tokens`, and `cost_usd` as before.
   - Read the generated `trajectory.json` (or sum `step.metrics.extra.reasoning_tokens` directly from the parsed events) to obtain `total_reasoning_tokens`.
   - Add `total_reasoning_tokens` into:
     - `context.n_output_tokens` (so `result.json` matches moca, Pi, and Hermes: `n_output_tokens` = all billed completion tokens including reasoning), and
     - `trajectory.json` `final_metrics.total_completion_tokens`, while storing `final_metrics.extra["reasoning_tokens"] = total_reasoning_tokens` and `final_metrics.extra["visible_output_tokens"] = visible_output` (matching Pi's and Hermes's exact `final_metrics` convention!).
   - Guard against double-counting if a future Harbor or OpenCode release begins including reasoning inside `tokens.output`: inspect raw `opencode.txt` `step_finish.part.tokens` (`output` vs `reasoning`) and document the exact v2.6.7 wire invariant (`part.tokens.output` excludes `part.tokens.reasoning`, verified against `step_finish` JSON).
   - Check `context.cost_usd`: when OpenCode reports `cost: 0` (the case on `opencode-go`, where `step_finish.part.cost == 0`), leave `cost_usd = None` so `compare_arms.py` / `build_site.py` compute the standardized estimate from the now-accurate `(fresh_in, cache_read, n_output_tokens)` using `docs/model-pricing.json`.
2. **Unit tests (`test/opencode_accounting_test.py`):**
   - Feed a real-shaped `opencode.txt` `step_start`/`reasoning`/`text`/`step_finish` fixture (including `tokens: {input, output, reasoning, cache: {read, write}}`) through `OpenCodeV2.populate_context_post_run` and assert:
     - `context.n_input_tokens == input + cache.read` (+ `cache.write` if nonzero — verify convention with moca/Hermes),
     - `context.n_output_tokens == output + reasoning`,
     - `context.n_cache_tokens == cache.read`,
     - `trajectory.json` `final_metrics` matches `context` and retains `extra.reasoning_tokens`.

### Workstream 2 — Capture Hermes Token Telemetry Across `AgentTimeoutError` (Priority: P0)

**Files:** `agents/hermes.py`, `test/hermes_timeout_mirror_test.py` (new)

1. **Add a background session-export mirror inside `Hermes.run()` (mirroring `agents/moca.py`'s proven pattern):**
   - Override `run()` in `agents/hermes.py` (or wrap the `run_cmd` shell command cleanly with a pure testable helper `hermes_run_command(...)`, matching `agents/moca.py`'s `run_command(...)`).
   - While `hermes --yolo chat ...` is running, spawn a lightweight background subshell inside the container that periodically (every 10 s) exports the active session to a temp file and atomically replaces `/logs/agent/hermes-session.jsonl`:
     ```bash
     ( while :; do
         sleep 10
         hermes sessions export /tmp/hermes-mirror.jsonl --source oneshot 2>/dev/null || \
           hermes sessions export /tmp/hermes-mirror.jsonl --source cli 2>/dev/null || true
         [ -s /tmp/hermes-mirror.jsonl ] && mv -f /tmp/hermes-mirror.jsonl /logs/agent/hermes-session.jsonl
       done ) 2>/dev/null &
     hermes_mirror_pid=$!
     ```
   - Kill `$hermes_mirror_pid` on clean exit and still run the final export in `finally:` so clean runs get the exact final record while killed/timed-out runs keep the latest flushed snapshot (within ≤10 s of timeout).
   - **Also investigate SQLite WAL fallback:** verify in a smoke container whether `hermes sessions export` can read the live SQLite session DB mid-run while `hermes chat` holds it open (SQLite WAL allows concurrent readers). If `hermes sessions export` blocks or sees 0 rows until session end, copy `/tmp/hermes/state.db*` (or query the session row directly via `python3 -c 'import sqlite3...'` in read-only mode) into `/logs/agent/hermes-state.db` and add a fallback reader in `agents/hermes.py::populate_context_post_run()`.
2. **Unit tests (`test/hermes_timeout_mirror_test.py`):**
   - Pin the generated shell command shape (atomic `mv`, background mirror cleanup, exit-code preservation across `tee`, `--source oneshot` with `cli` fallback).
   - Pin `populate_context_post_run` reading a mirrored partial `hermes-session.jsonl` (and SQLite fallback if used) after a simulated timeout.

### Workstream 3 — Telemetry Integrity Indicators & Consistent Reporting (Priority: P1)

**Files:** `scripts/compare_arms.py`, `scripts/build_site.py`, `scripts/bench_report.py`, `test/compare_arms_test.py`, `test/build_site_test.py`

1. **Surface missing-telemetry trials explicitly:**
   - In `scripts/compare_arms.py`: track `zero_token_scored_trials` and `zero_token_timeouts` per arm (scored trials where `n_input_tokens == 0 and n_output_tokens == 0`).
   - Print a clear warning / footnote in `compare_arms.py` and in the `site/index.html` / `site/runs/<job>.html` reliability strip whenever an arm has `zero_token_timeouts > 0` (e.g., `6 timeouts missing token telemetry — token totals are a lower bound`), so incomplete timeout accounting is never mistaken for lower token usage.
2. **Transparent reasoning-token & standardized-cost audit column:**
   - In `scripts/bench_report.py steps` and `scripts/compare_arms.py`: read `trajectory.json` `extra.reasoning_tokens` when present to detect and flag any legacy job where `n_output_tokens < reasoning_tokens` (as in historical `full-v3` OpenCode jobs) rather than silently presenting unadjusted output ratios as apples-to-apples.
   - Keep `docs/model-pricing.json` standardized cost (`fresh_in`, `cache_read`, `output`) clearly labeled on every arm so `$ / solved` is always comparable on the same rate card even when one harness reports `cost_usd = None`.
3. **Optional preflight capability check (`scripts/probe-auth.sh` / `make doctor`):**
   - Add a lightweight non-fatal check to `make doctor` (or `--probe`) reporting each arm's detected model capabilities (notably vision support when `ZEN_MODEL` is multimodal) and noting any capability mismatch across arms in the pre-run summary before a paid `full` sweep starts.

### Workstream 4 — Documentation & Governance Updates (Priority: P2)

**Files:** `README.md`, `AGENTS.md`

- Document the normalized output-token contract (`n_output_tokens` includes reasoning tokens on all four arms) and Hermes's live timeout-mirror contract in `AGENTS.md` (Layout & contracts) and `README.md` (Metrics / Troubleshooting).
- Do **not** alter `docs/bench-2026-12-29-full-v3.md` or frozen lists (`docs/tb2-core-v2.txt`, `docs/tb2-full-v3.txt`); record any addendum or next-round pre-registration in a new dated file.

---

## Verification Plan

Execute in order (cheapest first):

1. **Syntax & unit tests (zero spend):**
   ```bash
   bash -n scripts/bench.sh scripts/probe-auth.sh
   python3 -m py_compile agents/opencode_v2.py agents/hermes.py scripts/compare_arms.py scripts/build_site.py scripts/bench_report.py
   make test
   make dry-run ARGS=smoke
   make site
   ```
2. **Targeted 1-task live smoke (cents, explicit user approval):**
   - Run `AGENTS=opencode,hermes make smoke` (1 cell, `N_ATTEMPTS=1`):
     - Verify OpenCode's `result.json` `n_output_tokens == visible_output + reasoning_tokens` (matching `opencode.txt` `step_finish` sums) and `trajectory.json` `final_metrics` agrees.
     - Verify Hermes's mirror loop runs cleanly, exits without orphan processes, and leaves valid `hermes-session.jsonl` + non-zero `n_input_tokens` / `n_output_tokens`.
   - Run one short forced-timeout check on Hermes (e.g., `--agent-timeout-multiplier 0.05` on a slow task) and verify `AgentTimeoutError` now records **non-zero** `n_input_tokens`, `n_output_tokens`, and `n_cache_tokens` instead of `0`.
3. **PR & review:**
   - Commit on a feature branch (`git checkout -b fix/token-accounting-parity`), verify `git status` / `git diff`, rebuild `site/`, and open a PR against `main` (never commit directly to `main`).
