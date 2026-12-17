# moca codemode, local model and agent comparison — Terminal-Bench 2.0, 2026-12-17

Five arms on one task set, one Docker sandbox, the task's own verifier: moca **v0.9.2** with
`codemode` **off** and **on**, moca v0.9.2 on a local **`ollama/qwen4:35b-a3b`**, **Pi 1.10.0**
and **OpenCode 2.5.1** — the last three on `opencode-go/deepseek-v4.1-flash` except the ollama arm.
Pre-registered in [`prereg-2026-12-17-codemode-comparison.md`](prereg-2026-12-17-codemode-comparison.md)
before the first paid trial; every number below is re-derived from `results/jobs/` by
`scripts/compare_arms.py`, with the job ids quoted so any figure can be checked.

**Status: complete.** 27 cells × 3 attempts × 5 arms (405 trials, plus a 33-trial top-up for the
OpenCode arm — § Deviations), 01:26 → 23:21 EET, 21.9 h wall, $3.08 harness-reported for the three
cost-reporting zen arms. Harbor 0.25.0 throughout (`harbor --version` checked before and after).

## TL;DR — what the five questions get answered

| # | question | answer at this power |
|---|---|---|
| 1 | moca v0.9.2, codemode **off**, deepseek-v4.1-flash | **81.3 %** of scoreable cells (95 % task-bootstrap CI 66.7–93.3), 1.7 min median agent time, 374 k tokens / solved, $0.0145 / solved |
| 2 | moca v0.9.2, codemode **on**, deepseek-v4.1-flash | **85.3 %** (70.7–96.0), 1.8 min, 424 k tokens / solved, $0.0155 / solved — **+4.0 pts over off, CI −1.3…+9.4, McNemar p = 0.50: no difference detected**. Tokens 1.19× off (CI 0.95–1.42, no call); output tokens alone 1.13× (CI 1.04–1.28 — below the 20 % bar, pointing the same way as moca's own small-task penalty) |
| 3 | moca v0.9.2, codemode off, `ollama/qwen4:35b-a3b` | **52.0 %** (36.0–68.0) — 26.7–33.3 pts behind every deepseek arm (McNemar p ≤ 0.039); **15.0 min** median agent time, **5.35×** moca-off (CI 3.62–8.01); 39 of 75 scored attempts ended at the task's agent timeout; 510 k tokens / solved; $0 (LAN server) |
| 4 | Pi 1.10.0, deepseek-v4.1-flash | **78.7 %** (64.0–92.0), 1.6 min, **312 k** tokens / solved (the leanest), $0.0135 / solved |
| 5 | OpenCode 2.5.1, deepseek-v4.1-flash | **84.0 %** (73.3–93.3; trial rate 85.6 %), 1.8 min, 333 k tokens / solved, cost not reported by the harness; **0.30×** moca-off's output tokens — the only token difference this round calls |

**Verdict in one paragraph.** The four deepseek arms are one instrument at this power: every
pairwise correctness interval includes zero, no pair separates on correctness, all four median agent
times are within ±8 % of each other, and no total-token ratio separates. `codemode` is not a
measurable win or loss on this task set at k = 3: it moves two cells across the majority line
(`large-scale-text-editing` 1/3 → 2/3, `pytorch-model-cli` 1/3 → 2/3) and one the other way
(`dna-assembly` 1/3 → 0/3), costs ~19 % more tokens on the pooled total (not separated), and is
the same speed. The local 35 B MoE is the one arm the round separates from the field: slower by
5×, a quarter of its attempts die at the timeout, and it passes 52 % of cells against 79–85 %.

## Arms and jobs

| arm | agent | version | model | codemode | job(s) | window (EET) | elapsed | trials |
|---|---|---|---|---|---|---|---|---|
| moca-off | moca | v0.9.2 | `opencode-go/deepseek-v4.1-flash` | off | `cab-subset-moca-off-20261217-015401-210288` | 01:54 → 05:02 | 3.1 h | 81 |
| moca-on | moca | v0.9.2 | `opencode-go/deepseek-v4.1-flash` | **on** | `cab-subset-moca-on-20261217-050228-535386` | 05:02 → 08:05 | 3.1 h | 81 |
| moca-ollama | moca | v0.9.2 | `ollama/qwen4:35b-a3b` | off | `cab-subset-moca-ollama-20261217-012606-136960` | 01:26 → 14:02 | 12.6 h | 81 |
| pi | Pi | 1.10.0 | `opencode-go/deepseek-v4.1-flash` | — | `cab-subset-pi-20261217-080549-861454` | 08:06 → 11:47 | 3.7 h | 81 |
| opencode | OpenCode | 2.5.1 | `opencode-go/deepseek-v4.1-flash` | — | `cab-subset-opencode-20261217-114735-1267077` + top-up `cab-subset-opencode-topup-20261217-183328-2346460` | 11:47 → 18:33 + 18:33 → 23:21 | 6.8 h + 4.8 h | 81 + 33 |

Task set: [`docs/tb2-comparison-27.txt`](tb2-comparison-27.txt) — the 24-task comparison set plus
`compile-compcert`, `torch-pipeline-parallelism`, `schemelike-metacircular-eval`, `raman-fitting` —
27 cells × 3 attempts. `docs/task-side.json` excludes `configure-git-webserver` and
`filter-js-from-html`, leaving **25 scoreable cells**. `N_CONCURRENT=2` (`1` for the top-up),
`--max-retries 1`, arms run sequentially. moca `--mode yolo` with `context.maxSteps = 250`,
`codemode.mode` off/on in the generated `config.jsonc`; OpenCode `--auto`; Pi headless; ollama arm
`OLLAMA_CONTEXT_WINDOW=131072`.

Manifests checked before reading any number: all six jobs ran Harbor 0.25.0, the task lists above,
`n_attempts = 3`, and the pins in the prereg. Two manifests record a dirty tree — moca-off at
`e81e221c` and the top-up at `3a1912a8`; in both the uncommitted change was `scripts/compare_arms.py`
and its test, neither of which the run executes (the bench path — `bench.sh`, `render_config.py`,
`agents/` — is identical to the clean legs). The smoke gate at these pins is recorded in
`results/arms/smoke-chain.txt` (hello-world, reward 1.0 on all four zen arms,
`cab-smoke-smoke-*-20261217-014*`/`-015*`; ollama smoke `cab-smoke-smoke-ollama-20261217-011650-112539`).

## Correctness

![Solve rate by arm](charts/codemode-comparison-correctness.svg)

| arm | agent | version | model | solved trials | trial rate (95 % Wilson) | score = mean of cell rates (task bootstrap 95 % CI) | no verdict | exceptions |
|---|---|---|---|---|---|---|---|---|
| **moca-off** | moca | v0.9.2 | `opencode-go/deepseek-v4.1-flash` | 61/75 | 81.3 % (71–89 %) | 81.3 % (66.7–93.3 %) | 0 | AgentTimeoutError ×2 |
| **moca-on** | moca | v0.9.2 | `opencode-go/deepseek-v4.1-flash` | 64/75 | 85.3 % (76–92 %) | 85.3 % (70.7–96.0 %) | 0 | AgentTimeoutError ×3 |
| **moca-ollama** | moca | v0.9.2 | `qwen4:35b-a3b` | 39/75 | 52.0 % (41–63 %) | 52.0 % (36.0–68.0 %) | 0 | AgentTimeoutError ×39, NonZeroAgentExitCodeError ×1 |
| **pi** | pi | 1.10.0 | `opencode-go/deepseek-v4.1-flash` | 59/75 | 78.7 % (68–86 %) | 78.7 % (64.0–92.0 %) | 0 | AgentTimeoutError ×2 |
| **opencode** | opencode | 2.5.1 | `opencode-go/deepseek-v4.1-flash` | 77/90 | 85.6 % (77–91 %) | 84.0 % (73.3–93.3 %) | 18 | AgentSetupTimeoutError ×15, AgentTimeoutError ×2, ApiRateLimitError ×1, NonZeroAgentExitCodeError ×3, VerifierTimeoutError ×3 |

Scoreable cells: 25 (task-side cells excluded). Partial credit (tests passed / run): **moca-off** 90.5 %, **moca-on** 91.8 %, **moca-ollama** 73.6 %, **pi** 90.1 %, **opencode** 92.5 %.

Two different denominators sit in that table, deliberately:

- **trial rate** = solved / scored attempts. A trial with no verdict (`verifier_result` null — an
  exception before the verifier ran) leaves the denominator; it is never counted as a failure.
  Every arm but opencode ran 3 attempts on all 25 scoreable cells (75 scored). opencode's pool has
  90 scored attempts of 108 because the top-up gave its 11 under-measured cells a second block of
  3 attempts: after pooling, **every scoreable cell has ≥3 scored attempts** — 15 cells at 3, 5 at 4,
  5 at 5.
- **score** = mean over the 25 cells of the per-cell pass rate. That is the pre-registered quantity
  and the one the pairwise comparison uses; with equal attempts per cell it equals the trial rate.
  For opencode the two differ (85.6 % vs 84.0 %) because the pooled cells carry more attempts than
  the rest — the score weights every cell equally, the trial rate does not.

Exceptions ride beside the rate, never inside the denominator. `AgentTimeoutError` trials still get
a verifier verdict (0.0 — the agent was killed at the task's agent timeout), so they lower the
rate; `AgentSetupTimeoutError` and `VerifierTimeoutError` trials have no verdict and are the 18
no-verdict trials opencode carries (15 setup timeouts — Harbor's OpenCode `install()` apt-installs
`nodejs` + `npm` from `ensure_system_dependencies` and exceeded the 360 s setup cap under load, an
upstream flake seen in earlier rounds — and 3 verifier timeouts).

![Per-cell matrix](charts/codemode-comparison-matrix.svg)

| cell | moca-off | moca-on | moca-ollama | pi | opencode |
|---|---|---|---|---|---|
| `bn-fit-modify` | 3/3 | 3/3 | 1/3 | 3/3 | 3/3 |
| `break-filter-js-from-html` | 3/3 | 3/3 | 2/3 | 3/3 | 4/6 |
| `circuit-fibsqrt` | 3/3 | 3/3 | 0/3 | 3/3 | 3/3 |
| `cobol-modernization` | 3/3 | 3/3 | 1/3 | 3/3 | 3/3 |
| `crack-7z-hash` | 3/3 | 3/3 | 2/3 | 2/3 | 3/3 |
| `custom-memory-heap-crash` | 3/3 | 3/3 | 0/3 | 3/3 | 3/3 |
| `db-wal-recovery` | 3/3 | 3/3 | 3/3 | 3/3 | 1/3 |
| `dna-assembly` | 1/3 | 0/3 | 0/3 | 0/3 | 2/3 |
| `dna-insert` | 0/3 | 0/3 | 0/3 | 0/3 | 1/3 |
| `extract-elf` | 2/3 | 3/3 | 1/3 | 2/3 | 3/3 |
| `fix-git` | 3/3 | 3/3 | 3/3 | 3/3 | 4/6 |
| `gcode-to-text` | 0/3 | 0/3 | 0/3 | 0/3 | 1/3 |
| `git-multibranch` | 3/3 | 3/3 | 2/3 | 3/3 | 3/3 |
| `kv-store-grpc` | 3/3 | 3/3 | 3/3 | 3/3 | 5/6 |
| `large-scale-text-editing` | 1/3 | 2/3 | 1/3 | 1/3 | 5/6 |
| `log-summary-date-ranges` | 3/3 | 3/3 | 3/3 | 3/3 | 4/6 |
| `mailman` | 3/3 | 3/3 | 0/3 | 3/3 | 3/3 |
| `modernize-scientific-stack` | 3/3 | 3/3 | 3/3 | 3/3 | 5/6 |
| `multi-source-data-merger` | 3/3 | 3/3 | 1/3 | 3/3 | 5/6 |
| `nginx-request-logging` | 3/3 | 3/3 | 3/3 | 3/3 | 5/6 |
| `overfull-hbox` | 3/3 | 3/3 | 2/3 | 3/3 | 2/3 |
| `password-recovery` | 3/3 | 3/3 | 0/3 | 3/3 | 3/3 |
| `pytorch-model-cli` | 1/3 | 2/3 | 2/3 | 3/3 | 3/6 |
| `sanitize-git-repo` | 2/3 | 3/3 | 3/3 | 2/3 | 1/6 |
| `torch-tensor-parallelism` | 3/3 | 3/3 | 3/3 | 1/3 | 2/6 |

Fractions are solved / attempts, matching the heatmap: the opencode column's denominators are 6 on
the 11 top-up cells (all attempts, no-verdict included — the green/red colour is the rate, the
fraction is the raw record).

| pair | Δ (pts) | 95 % CI (task bootstrap) | discordant (> / <) | McNemar p | reading |
|---|---|---|---|---|---|
| moca-off − moca-on | -4.0 | -9.4 … +1.3 | 0 / 2 | 0.500 | no difference detected at this power |
| moca-off − moca-ollama | +29.3 | +13.3 … +45.3 | 8 / 1 | 0.039 | difference |
| moca-off − pi | +2.7 | -5.3 … +10.7 | 1 / 1 | 1.000 | no difference detected at this power |
| moca-off − opencode | -2.7 | -13.3 … +8.7 | 2 / 3 | 1.000 | no difference detected at this power |
| moca-on − moca-ollama | +33.3 | +18.7 … +49.3 | 9 / 0 | 0.004 | difference |
| moca-on − pi | +6.7 | -0.0 … +14.7 | 2 / 0 | 0.500 | no difference detected at this power |
| moca-on − opencode | +1.3 | -9.7 … +13.3 | 2 / 1 | 1.000 | no difference detected at this power |
| moca-ollama − pi | -26.7 | -44.0 … -9.3 | 1 / 8 | 0.039 | difference |
| moca-ollama − opencode | -32.0 | -50.7 … -12.7 | 2 / 10 | 0.039 | difference |
| pi − opencode | -5.3 | -16.3 … +6.3 | 2 / 3 | 1.000 | no difference detected at this power |

Δ is the mean per-cell pass-rate difference; the CI is a task-cluster bootstrap (2000 resamples,
seed 20261217); "discordant" counts cells whose majority flips (rate ≥ 0.5 vs < 0.5); McNemar is
exact on those counts. The pre-registered rule needs CI ≠ 0 **and** p < 0.10; at 25 cells the
smallest all-one-way majority split that clears p < 0.10 is 5 cells (p = 0.0625), and none occurred.
moca-on is +4.0 pts above moca-off with 2 cells flipping to "on" and 0 to "off" — two cells on 25
is a p of 0.50: not a result.

### Codemode mechanism check (pre-registered)

Audited from the session JSONL with `scripts/codemode_check.py`, all 243 moca sessions:

| job | sessions | prompt | trials with ≥1 `codemode` call | tool calls |
|---|---|---|---|---|
| moca-off | 81 | tool-list prompt 81/81 | 0 | `shell` 999, `read` 114, `edit` 84, `write` 75, `ls` 55, `search` 20, `web` 24 |
| moca-on | 81 | codemode prompt 81/81 | **81/81** | `codemode` **1 159**, `web` 7 |
| moca-ollama | 81 | tool-list prompt 81/81 | 0 | `shell` 1 082, `write` 296, `edit` 134, `read` 111, `ls` 37, `search` 16, `web` 8 |

Every moca-on system prompt carries the codemode description ("through two tools: `codemode`, which
runs JavaScript in a sandboxed reactor, and the direct `web` tool") and every moca-on trial made at
least one codemode call; every moca-off and ollama session carries the tool-list prompt and makes
none. All 243 report `mocaVersion v0.9.2`. No session-file was missing (81/81 per arm), no line
failed to parse.

## Speed (agent phase)

![Speed by arm](charts/codemode-comparison-speed.svg)

| arm | median agent time | mean | p90 | agent-minutes per solved task |
|---|---|---|---|---|
| **moca-off** | 1.7 min | 3.0 min | 9.2 min | 3.7 min |
| **moca-on** | 1.8 min | 3.3 min | 7.7 min | 3.8 min |
| **moca-ollama** | 15.0 min | 15.4 min | 30.0 min | 29.6 min |
| **pi** | 1.6 min | 3.1 min | 8.5 min | 3.9 min |
| **opencode** | 1.8 min | 3.0 min | 7.2 min | 3.6 min |

| pair | median-time ratio | 95 % CI (task bootstrap) | reading |
|---|---|---|---|
| moca-on ÷ moca-off | 1.08× | 0.95–1.31 | no difference detected at this power |
| moca-ollama ÷ moca-off | 5.35× | 3.62–8.01 | difference |
| pi ÷ moca-off | 1.00× | 0.69–1.41 | no difference detected at this power |
| opencode ÷ moca-off | 1.03× | 0.69–1.56 | no difference detected at this power |
| moca-ollama ÷ moca-on | 4.95× | 3.42–6.88 | difference |
| pi ÷ moca-on | 0.92× | 0.64–1.20 | no difference detected at this power |
| opencode ÷ moca-on | 0.95× | 0.64–1.39 | no difference detected at this power |
| pi ÷ moca-ollama | 0.19× | 0.13–0.26 | difference |
| opencode ÷ moca-ollama | 0.19× | 0.13–0.27 | difference |
| opencode ÷ pi | 1.03× | 0.80–1.44 | no difference detected at this power |

Agent-phase seconds per trial (`agent_execution.started_at → finished_at`), all scoreable trials
of each arm — the ollama arm's p90 of 30.0 min is the task agent timeout: 39 of its 75 trials end
there. The three deepseek agents are speed-equal within noise; ollama is 5× slower.

## Tokens and cost

![Tokens per solved task](charts/codemode-comparison-tokens.svg)

| arm | input tokens (incl. cache) | of which cache | output tokens | tokens per solved task | output per solved | cost | $ / solved |
|---|---|---|---|---|---|---|---|
| **moca-off** | 21.92 M | 20.07 M | 914 k | 374 k | 15 k | $0.8871 | $0.0145 |
| **moca-on** | 26.10 M | 24.11 M | 1.03 M | 424 k | 16 k | $0.9910 | $0.0155 |
| **moca-ollama** | 18.75 M | 16.43 M | 1.14 M | 510 k | 29 k | $0.0000 | — |
| **pi** | 17.58 M | 15.94 M | 837 k | 312 k | 14 k | $0.7964 | $0.0135 |
| **opencode** | 25.33 M | 23.05 M | 278 k | 333 k | 4 k | $0.0000 | — |

| pair | tokens ratio (all tokens) | 95 % CI | output ratio | reading |
|---|---|---|---|---|
| moca-on ÷ moca-off | 1.19× | 0.95–1.42 | 1.13× [1.04, 1.28] | no difference detected at this power |
| moca-ollama ÷ moca-off | 0.87× | 0.52–1.57 | 1.25× [0.72, 2.07] | no difference detected at this power |
| pi ÷ moca-off | 0.81× | 0.47–1.28 | 0.92× [0.62, 1.30] | no difference detected at this power |
| opencode ÷ moca-off | 1.12× | 0.73–1.84 | 0.30× [0.21, 0.49] | difference |
| moca-ollama ÷ moca-on | 0.73× | 0.42–1.37 | 1.10× [0.63, 1.75] | no difference detected at this power |
| pi ÷ moca-on | 0.68× | 0.37–1.10 | 0.81× [0.55, 1.10] | no difference detected at this power |
| opencode ÷ moca-on | 0.94× | 0.57–1.65 | 0.27× [0.19, 0.41] | difference |
| pi ÷ moca-ollama | 0.93× | 0.49–1.67 | 0.73× [0.47, 1.20] | no difference detected at this power |
| opencode ÷ moca-ollama | 1.29× | 0.80–2.17 | 0.24× [0.15, 0.44] | difference |
| opencode ÷ pi | 1.39× | 0.85–2.37 | 0.33× [0.26, 0.45] | difference |

Token sums cover every trial of each arm's scoreable cells (including trials that later had no
verdict and agent-timeout trials — the mirrors usually captured their session; a token total is a
floor when a trial timed out). Tokens per solved = (input + output) / solved trials; the cost
column covers scoreable cells only, while the whole-job harness-reported totals are **moca-off
$1.0173, moca-on $1.0812, pi $0.9847** — $3.08 for the round, well inside the $25 cap. OpenCode
reports `cost: null` on every trial (0 here — the known ≥ 2.3.2 gap, recorded not fixed) and the
ollama arm is free on the LAN server. Cache is 88–92 % of input for every arm; the tokens
comparison is therefore mostly a cache-read story, and output tokens are the small dial: OpenCode
emits **0.30×** moca-off's output (a measured difference at 0.21–0.49), moca-on **1.13×** moca-off's
(CI 1.04–1.28 — CI excludes 1 but under the pre-registered 20 % bar; it points the way moca's own
campaign measured for small tasks: 1.25×).

## Cell-level observations

- **Where codemode flips a majority**: `large-scale-text-editing` 1/3 → 2/3 and
  `pytorch-model-cli` 1/3 → 2/3 for on; `dna-assembly` goes 1/3 → 0/3 (neither side of 0.5).
  A 1/3 ↔ 2/3 move is one attempt on a cell whose own k=3 rate is unstable — no cell carries
  codemode's sign.
- **The pre-registered expectation that codemode's token saving would concentrate in
  `large-scale-text-editing`-style cells is not observed**: on that cell moca-on spent 1.39 M
  tokens against moca-off's 1.26 M (1.10×, per-trial total), while tokens *per solved* fell from
  1.26 M to 0.69 M only because on solved 2/3 against 1/3. No per-trial saving, a better solve rate.
- **OpenCode's two visible losses** are `sanitize-git-repo` (1/6 against 2–3/3 elsewhere) and
  `db-wal-recovery` (1/3 against 3/3); it leads on `dna-assembly` (2/3 — the only arm above 1/3),
  `dna-insert` and `gcode-to-text` (1/3 each, where every other arm is 0/3) and `large-scale-text-editing`
  (5/6). Its 0.30× output ratio is that behaviour's bill: short transcripts, sometimes wrong.
- **The ollama arm's 0/3 cells** — `circuit-fibsqrt`, `custom-memory-heap-crash`, `mailman`,
  `password-recovery` (all 3/3 for the four deepseek arms) — are the cells where a 35 B MoE at Q4
  never gets a working artifact out before its timeout; 39/75 timeouts explain the 52 %.

## Deviations and caveats

1. **OpenCode top-up job (the one deviation from "one job per arm").** The OpenCode main job lost
   17 trials to no-verdict failures (15 `AgentSetupTimeoutError`, 2 `VerifierTimeoutError`),
   leaving 11 of its scoreable cells with fewer than 3 scored attempts. Because a no-verdict is not
   a failure and not a result, those 11 cells × 3 attempts were re-run in a supplementary job
   (`cab-subset-opencode-topup-20261217-183328-2346460`, `N_ATTEMPTS=3`, `N_CONCURRENT=1`,
   `JOB_LABEL=opencode-topup`, `--agent-setup-timeout-multiplier 3`, `--verifier-timeout-multiplier 2`,
   33 trials, 4.8 h, 31 verdicts) and **pooled into the OpenCode arm** for every table here. The
   18 scoreable no-verdict trials (15 setup + 3 verifier) are in the pooled arm's exception column
   and out of its denominators; coverage after pooling is ≥3 scored attempts on every scoreable
   cell. The 2 pools that still contain a no-verdict cell on its 6-attempt denominator show as
   `4/6`-style fractions in the matrix.
2. **The ollama arm is censored by the task timeout, like every arm.** Its 52.0 % counts 39
   `AgentTimeoutError` trials as failures (the verifier still runs); a slower-limit run would give
   it more attempts to finish, and nothing here says what its ceiling would be with a longer cap —
   the comparison is at Terminal-Bench's timeout, which is the benchmark.
3. **`AgentTimeoutError` is a failure, not a no-verdict**: the agent was killed and the verifier
   scored what was there. `AgentSetupTimeoutError`, `VerifierTimeoutError` are no-verdict and
   excluded from denominators. This is the whole policy; no exception was folded either way.
4. **No ranking claim** among moca-off, moca-on, Pi and OpenCode — every pairwise CI includes 0,
   no McNemar p < 0.10, and this bench's own noise floor measured on the 24-task set was ~13.5 % of
   cells between identical repeats, 10 of 24 (cell, agent) pairs split at k = 3. With 25 cells and
   k = 3, a majority flip needs 5 cells one way to clear p < 0.10.
5. **One model, one endpoint, one host.** Single-machine run (8 cores, 2 concurrent containers);
   the ollama arm ran on the LAN Ollama server (`OLLAMA_BASE_URL` in `.env`, context 131072), its
   tokens are reported by moca's session and cost is $0. The ollama arm is descriptive against the
   deepseek arms — different model, different serving path — no equivalence claim in either
   direction.
6. **No step analysis in this round.** Turns/tool calls per arm are visible in the session
   transcripts (e.g. the mechanism table above) but were not pre-registered here; `bench_report.py
   steps` remains the tool for that on the full-transcript arms.

## Reproduce

```bash
# the five arms (from the prereg; TASK_FILE/N_ATTEMPTS/N_CONCURRENT/AGENTS/JOB_LABEL as .env or inline)
TASK_FILE=docs/tb2-comparison-27.txt N_ATTEMPTS=3 N_CONCURRENT=2 AGENTS=moca JOB_LABEL=moca-off \
  ./scripts/bench.sh run subset -y --max-retries 1
#   … same for: AGENTS=moca MOCA_CODEMODE=on JOB_LABEL=moca-on
#               AGENTS=moca ZEN_MODEL=ollama/qwen4:35b-a3b JOB_LABEL=moca-ollama
#               AGENTS=pi JOB_LABEL=pi ; AGENTS=opencode JOB_LABEL=opencode

# the opencode top-up for its 11 under-measured cells
TASK_NAMES="break-filter-js-from-html,fix-git,kv-store-grpc,large-scale-text-editing,log-summary-date-ranges,modernize-scientific-stack,multi-source-data-merger,nginx-request-logging,pytorch-model-cli,sanitize-git-repo,torch-tensor-parallelism" \
  N_ATTEMPTS=3 N_CONCURRENT=1 AGENTS=opencode JOB_LABEL=opencode-topup \
  ./scripts/bench.sh run subset -y --max-retries 1 \
  --agent-setup-timeout-multiplier 3 --verifier-timeout-multiplier 2

# the tables and the four charts, derived from results/jobs/ (pooled opencode arm via '+')
python3 scripts/compare_arms.py \
  moca-off=cab-subset-moca-off-20261217-015401-210288 \
  moca-on=cab-subset-moca-on-20261217-050228-535386 \
  moca-ollama=cab-subset-moca-ollama-20261217-012606-136960 \
  pi=cab-subset-pi-20261217-080549-861454 \
  opencode=cab-subset-opencode-20261217-114735-1267077+cab-subset-opencode-topup-20261217-183328-2346460 \
  --charts=docs/charts --out=/tmp/codemode-tables.md
# or: make arms ARGS="…"  (same script; Makefile target)
python3 scripts/codemode_check.py results/jobs/cab-subset-moca-off-* results/jobs/cab-subset-moca-on-* results/jobs/cab-subset-moca-ollama-*
```

Artifacts: job store under `results/jobs/` (five arm jobs + top-up), prereg + outcome in
[`prereg-2026-12-17-codemode-comparison.md`](prereg-2026-12-17-codemode-comparison.md), charts in
`docs/charts/codemode-comparison-*.svg`, scripts `scripts/compare_arms.py` (tables + charts, stdlib,
deterministic) and `scripts/codemode_check.py` (codemode mechanism audit). The run is also recorded
in [`moca-bench-report.md`](moca-bench-report.md) and [`agents-bench-report.md`](agents-bench-report.md).
