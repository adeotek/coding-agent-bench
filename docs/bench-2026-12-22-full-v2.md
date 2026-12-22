# Full-v2 parity comparison — Terminal-Bench 2.0, 2026-12-21/22

Four arms on one frozen task set, one Docker sandbox, each task's own verifier:
**moca v0.9.5** (codemode off), **OpenCode 2.5.1**, **Pi 1.10.0** and **Hermes Agent
v1.0.7**, all on `opencode-go/deepseek-v4.1-flash` under the parity contract. Task list
and arm configuration pre-registered in [`prereg-full-v2.md`](prereg-full-v2.md) before
the first paid trial; every number below is re-derived from `results/jobs/` by
`scripts/compare_arms.py` (task-bootstrap seed 20261217, 2000 resamples), with the job
ids quoted so any figure can be checked.

**Status: base round complete; adaptive top-up pending.** 41 rendered cells across
four shards per arm (11/11/11/8) × 3 attempts × 4 arms = **492 trials**, 2026-12-21
13:04:55 → 2026-12-22 19:35:35 EET (30 h 30 m 40 s wall), Harbor 0.25.0 throughout.
The pre-registered adaptive top-up selected 22 of the 39 scoreable cells
([`topup-full-v2.txt`](topup-full-v2.txt)); it has **not** been launched, so all
correctness verdicts below are base-round readings, not the final full-v2 outcome.

## Arms and jobs

| arm | agent | version | model | job ids (shards 1–4) | window (EET) | trials |
|---|---|---|---|---|---|---:|
| **moca** | moca | v0.9.5 | `opencode-go/deepseek-v4.1-flash` | `cab-full-s1of4-full-v2-moca-20261221-130456-1266710`, `…-s2of4-…-134012-1416859`, `…-s3of4-…-145730-1618744`, `…-s4of4-…-164901-1812061` | 12-21 13:04 → 18:57 | 123 |
| **opencode** | OpenCode | 2.5.1 | `opencode-go/deepseek-v4.1-flash` | `cab-full-s1of4-full-v2-opencode-20261221-185752-2007217`, `…-s2of4-…-203222-2489214`, `…-s3of4-…-222353-2899407`, `…-s4of4-…-20261222-011304-3489011` | 18:57 → 03:22 | 123 |
| **pi** | Pi | 1.10.0 | `opencode-go/deepseek-v4.1-flash` | `cab-full-s1of4-full-v2-pi-20261222-032202-3940910`, `…-s2of4-…-041315-4065225`, `…-s3of4-…-052017-11061`, `…-s4of4-…-072526-244629` | 03:22 → 09:05 | 123 |
| **hermes** | Hermes | v1.0.7 | `opencode-go/deepseek-v4.1-flash` | `cab-full-s1of4-full-v2-hermes-20261222-090523-352735`, `…-s2of4-…-110002-524590`, `…-s3of4-…-131157-1093106`, `…-s4of4-…-164715-1454103` | 09:05 → 19:35 | 123 |

Task set [`docs/tb2-full-v2.txt`](tb2-full-v2.txt): 42 names → 41 rendered
(`build-cython-ext` dropped by `docs/tb2-watch.txt`) → **39 scoreable cells**
(`docs/task-side.json` excludes `configure-git-webserver`, `filter-js-from-html`).
Each shard is the same single-agent parity config: `ZEN_EFFORT=low`, permissive
execution, cap 250 where exposed, `MOCA_CODEMODE=off`; `N_CONCURRENT=2`,
`--max-retries 1`, `--agent-setup-timeout-multiplier 3
--verifier-timeout-multiplier 2`.

Manifests checked: all 16 jobs ran Harbor **0.25.0** (Python 3.14.11), repo commit
`b50f7f7c`, `n_attempts=3`, `n_concurrent_trials=2`, parent task-list sha
`32958ece…4b5c`, shards 11/11/11/8; agent version/kwargs match the pre-registered
parity contract. `s1` of moca is the only clean manifest (`dirty=false`); all later
jobs record `dirty=true` because `bench.sh` rebuilds `site/` after every job — the
bench path (`bench.sh`, `render_config.py`, `agents/`) was unchanged at `b50f7f7c`.

## Correctness

| arm | agent | version | solved trials | trial rate (95 % Wilson) | score = mean of cell rates (95 % task-bootstrap CI) | no verdict | exceptions |
|---|---|---|---|---|---:|---:|---|---|
| **moca** | moca | v0.9.5 | 91/117 | 77.8 % (69–84 %) | 77.8 % (66.7–87.2 %) | 0 | AgentTimeoutError ×6 |
| **opencode** | opencode | 2.5.1 | 97/117 | 82.9 % (75–89 %) | 82.9 % (73.5–90.6 %) | 0 | AgentTimeoutError ×5, NonZeroAgentExitCodeError ×4 |
| **pi** | pi | 1.10.0 | 86/117 | 73.5 % (65–81 %) | 73.5 % (61.5–83.8 %) | 0 | AgentTimeoutError ×1, NonZeroAgentExitCodeError ×3 |
| **hermes** | hermes | v1.0.7 | 90/117 | 76.9 % (69–84 %) | 76.9 % (65.0–88.0 %) | 0 | AgentTimeoutError ×6 |

Scoreable cells: 39 (task-side cells excluded). Partial credit (tests passed / run):
**moca** 88.0 %, **opencode** 91.7 %, **pi** 86.2 %, **hermes** 87.7 %.
Trial rate and score are equal at k=3 per scoreable cell (117 attempts per arm); a
no-verdict trial leaves the denominator, and every arm has 0 no-verdict trials.
`AgentTimeoutError` / `NonZeroAgentExitCodeError` trials still receive a verifier
verdict (0.0 when the deliverable did not pass) and are reported beside the rate,
never removed from it.

![Per-cell matrix](charts/full-v2-matrix.svg)

| cell | moca | opencode | pi | hermes |
|---|---|---|---|---|
| `bn-fit-modify` | 3/3 | 3/3 | 3/3 | 3/3 |
| `break-filter-js-from-html` | 3/3 | 3/3 | 3/3 | 3/3 |
| `caffe-cifar-10` | 1/3 | 1/3 | 1/3 | 0/3 |
| `chess-best-move` | 3/3 | 3/3 | 2/3 | 3/3 |
| `circuit-fibsqrt` | 3/3 | 3/3 | 3/3 | 3/3 |
| `cobol-modernization` | 3/3 | 3/3 | 3/3 | 3/3 |
| `crack-7z-hash` | 3/3 | 3/3 | 3/3 | 3/3 |
| `custom-memory-heap-crash` | 3/3 | 3/3 | 3/3 | 3/3 |
| `db-wal-recovery` | 2/3 | 3/3 | 1/3 | 3/3 |
| `dna-assembly` | 0/3 | 2/3 | 0/3 | 0/3 |
| `dna-insert` | 0/3 | 1/3 | 0/3 | 2/3 |
| `extract-elf` | 1/3 | 3/3 | 3/3 | 2/3 |
| `fix-git` | 3/3 | 3/3 | 3/3 | 3/3 |
| `gcode-to-text` | 0/3 | 1/3 | 1/3 | 0/3 |
| `git-multibranch` | 3/3 | 3/3 | 3/3 | 3/3 |
| `gpt2-codegolf` | 3/3 | 2/3 | 3/3 | 2/3 |
| `install-windows-3.11` | 2/3 | 3/3 | 2/3 | 3/3 |
| `kv-store-grpc` | 3/3 | 3/3 | 3/3 | 3/3 |
| `large-scale-text-editing` | 3/3 | 2/3 | 2/3 | 2/3 |
| `log-summary-date-ranges` | 3/3 | 3/3 | 3/3 | 3/3 |
| `mailman` | 3/3 | 3/3 | 3/3 | 3/3 |
| `model-extraction-relu-logits` | 3/3 | 2/3 | 3/3 | 3/3 |
| `modernize-scientific-stack` | 3/3 | 3/3 | 3/3 | 3/3 |
| `mteb-retrieve` | 1/3 | 2/3 | 1/3 | 0/3 |
| `multi-source-data-merger` | 3/3 | 3/3 | 3/3 | 3/3 |
| `nginx-request-logging` | 2/3 | 3/3 | 3/3 | 3/3 |
| `overfull-hbox` | 3/3 | 3/3 | 3/3 | 3/3 |
| `password-recovery` | 3/3 | 3/3 | 3/3 | 3/3 |
| `polyglot-c-py` | 3/3 | 3/3 | 1/3 | 0/3 |
| `pytorch-model-cli` | 1/3 | 2/3 | 2/3 | 2/3 |
| `pytorch-model-recovery` | 3/3 | 3/3 | 0/3 | 3/3 |
| `query-optimize` | 2/3 | 2/3 | 2/3 | 0/3 |
| `raman-fitting` | 1/3 | 1/3 | 0/3 | 2/3 |
| `sanitize-git-repo` | 2/3 | 3/3 | 2/3 | 2/3 |
| `schemelike-metacircular-eval` | 3/3 | 3/3 | 3/3 | 3/3 |
| `torch-pipeline-parallelism` | 2/3 | 0/3 | 1/3 | 2/3 |
| `torch-tensor-parallelism` | 3/3 | 3/3 | 2/3 | 3/3 |
| `video-processing` | 2/3 | 1/3 | 3/3 | 3/3 |
| `winning-avg-corewars` | 3/3 | 3/3 | 3/3 | 3/3 |

| pair | Δ (pts) | 95 % CI (task bootstrap) | discordant (> / <) | McNemar p | reading |
|---|---|---|---|---|---|
| moca − opencode | -5.1 | -13.7 … +3.4 | 2 / 4 | 0.688 | undetermined (underpowered) |
| moca − pi | +4.3 | -4.3 … +12.8 | 4 / 2 | 0.688 | undetermined (underpowered) |
| moca − hermes | +0.9 | -7.7 … +10.3 | 2 / 4 | 0.688 | undetermined (underpowered) |
| opencode − pi | +9.4 | -0.0 … +18.8 | 5 / 1 | 0.219 | undetermined (underpowered) |
| opencode − hermes | +6.0 | -3.4 … +17.1 | 4 / 4 | 1.000 | undetermined (underpowered) |
| pi − hermes | -3.4 | -12.8 … +6.0 | 1 / 5 | 0.219 | undetermined (underpowered) |

At base k = 3 on 39 scoreable cells **no pair separates on correctness**: every
task-bootstrap CI includes 0 and every exact McNemar p is above 0.10. The point
leader is OpenCode (82.9 %), +5.1 pts over moca; that interval reaches −13.7 pts,
so it is not a finding at this power. Pre-registered reading: **no difference
detected at this power / undetermined**.

## Speed (agent phase)

| arm | median agent time | mean | p90 | agent-minutes per solved task |
|---|---:|---:|---:|---:|
| **moca** | 2.0 min | 4.1 min | 11.0 min | 5.3 min |
| **opencode** | 1.8 min | 4.1 min | 12.2 min | 4.9 min |
| **pi** | 1.6 min | 4.0 min | 10.9 min | 5.4 min |
| **hermes** | 2.2 min | 5.1 min | 15.1 min | 6.7 min |

| pair | median-time ratio | 95 % CI (task bootstrap) | reading |
|---|---|---|---|
| opencode ÷ moca | 1.04× | 0.82–1.24 | undetermined (underpowered) |
| pi ÷ moca | 1.00× | 0.74–1.33 | undetermined (underpowered) |
| hermes ÷ moca | 1.28× | 1.01–1.62 | worse |
| pi ÷ opencode | 0.96× | 0.71–1.27 | undetermined (underpowered) |
| hermes ÷ opencode | 1.23× | 0.93–1.61 | undetermined (underpowered) |
| hermes ÷ pi | 1.28× | 1.02–1.78 | worse |

## Tokens and cost

| arm | input tokens (incl. cache) | of which cache | output tokens | tokens per solved task | output per solved | cost | $ / solved |
|---|---:|---:|---:|---:|---:|---:|---:|
| **moca** | 93.68 M | 89.60 M | 2.52 M | 1.06 M | 28 k | $2.3929 | $0.0263 |
| **opencode** | 94.49 M | 90.28 M | 597 k | 980 k | 6 k | $0.0000 | — |
| **pi** | 71.69 M | 68.01 M | 2.14 M | 859 k | 25 k | $2.0413 | $0.0237 |
| **hermes** | 73.24 M | 69.77 M | 1.55 M | 831 k | 17 k | $0.0000 | — |

| pair | tokens ratio (all tokens) | 95 % CI | output ratio | reading |
|---|---|---|---|---|
| opencode ÷ moca | 0.99× | 0.67–1.37 | 0.24× [0.19, 0.29] | better |
| pi ÷ moca | 0.77× | 0.56–1.01 | 0.85× [0.72, 1.00] | undetermined (underpowered) |
| hermes ÷ moca | 0.78× | 0.53–1.04 | 0.61× [0.45, 0.79] | better |
| pi ÷ opencode | 0.78× | 0.55–1.06 | 3.59× [2.96, 4.29] | worse |
| hermes ÷ opencode | 0.79× | 0.48–1.18 | 2.59× [1.99, 3.31] | worse |
| hermes ÷ pi | 1.01× | 0.75–1.33 | 0.72× [0.57, 0.90] | better |

Cost is harness-reported on scoreable cells for moca and Pi; OpenCode and Hermes
report no cost (`cost_usd = 0` on every trial), so their `$ / solved` stays "—".
Token totals include timeouts as recorded (a floor for those trials).

## Adaptive top-up — selected, prepared, not launched

The pre-registered rule selects a cell when **any** arm is mixed (0 < rate < 1),
two arms sit on opposite sides of 0.5, or a trial had no verdict. From the pooled
base jobs that selects **22 of the 39 scoreable cells** (21 mixed + `pytorch-model-recovery`,
where Pi is 0/3 and the other three arms 3/3; no no-verdict trials) into
[`topup-full-v2.txt`](topup-full-v2.txt):

```
caffe-cifar-10           chess-best-move           db-wal-recovery
dna-assembly             dna-insert                extract-elf
gcode-to-text            gpt2-codegolf             install-windows-3.11
large-scale-text-editing model-extraction-relu-logits mteb-retrieve
nginx-request-logging    polyglot-c-py             pytorch-model-cli
pytorch-model-recovery   query-optimize            raman-fitting
sanitize-git-repo        torch-pipeline-parallelism torch-tensor-parallelism
video-processing
```

Prepared commands (each arm, 4 shards of the 22-cell list at **7 extra attempts**
per cell → base k=3 + 7 = total k=10, [1.25× the base round]; 154 trials/arm,
616 total; no jobs launched):

```bash
TASK_FILE=docs/topup-full-v2.txt AGENTS=<arm> N_ATTEMPTS=7 N_CONCURRENT=2 \
  JOB_LABEL=full-v2-<arm>-topup ./scripts/sharded_run.sh full 4 -y --max-retries 1 \
  --agent-setup-timeout-multiplier 3 --verifier-timeout-multiplier 2
```

The 22-cell list orders alphabetically, so `SHARD=k/4` gives **6/6/6/4** cells per
shard and keeps the heavy images in separate jobs: `mteb-retrieve` (21.5 GB) in
shard 2 and `pytorch-model-recovery` (14.7 GB) in shard 3. Rendered configs for all
16 arm/shard combinations are under `results/arms/topup-configs/` (ignored);
`make dry-run`-equivalent Harbor dry-runs for all four arms returned
`Dry run OK — 154 trial(s); nothing was run` at `N_ATTEMPTS=7`. The driver is
`results/arms/run_full_v2_topup.sh`; it is **not running**. Pooled comparison will be
`arm=<base shards 1–4>+<top-up shards 1–4>` (see `results/arms/topup-selection.txt`).

## Caveats

- **One model, one endpoint, one host** — `opencode-go/deepseek-v4.1-flash`,
  `N_CONCURRENT=2`; base k=3 on 39 cells resolves only large differences (CI widths
  ~±10 pts).
- **Declared parity residuals** stand as registered: system prompts/loops, native
  skill catalogs, web/MCP availability, cap semantics and native extras differ by
  product and are not claimed equal.
- **Base-round exception counts are diagnostics, not lost trials**: every trial got
  a verifier verdict (`no verdict = 0`).
- **The final verdict is pending the top-up.** All correctness readings above are
  base-round; do not quote the point ordering as a ranking.

## Reproduce

```bash
# base round (four shards per arm; run sequentially, prune between)
TASK_FILE=docs/tb2-full-v2.txt ./scripts/sharded_run.sh full 4 -y --max-retries 1 \
  --agent-setup-timeout-multiplier 3 --verifier-timeout-multiplier 2

python3 scripts/compare_arms.py \
  'moca=cab-full-s1of4-full-v2-moca-20261221-130456-1266710+cab-full-s2of4-full-v2-moca-20261221-134012-1416859+cab-full-s3of4-full-v2-moca-20261221-145730-1618744+cab-full-s4of4-full-v2-moca-20261221-164901-1812061' \
  'opencode=cab-full-s1of4-full-v2-opencode-20261221-185752-2007217+cab-full-s2of4-full-v2-opencode-20261221-203222-2489214+cab-full-s3of4-full-v2-opencode-20261221-222353-2899407+cab-full-s4of4-full-v2-opencode-20261222-011304-3489011' \
  'pi=cab-full-s1of4-full-v2-pi-20261222-032202-3940910+cab-full-s2of4-full-v2-pi-20261222-041315-4065225+cab-full-s3of4-full-v2-pi-20261222-052017-11061+cab-full-s4of4-full-v2-pi-20261222-072526-244629' \
  'hermes=cab-full-s1of4-full-v2-hermes-20261222-090523-352735+cab-full-s2of4-full-v2-hermes-20261222-110002-524590+cab-full-s3of4-full-v2-hermes-20261222-131157-1093106+cab-full-s4of4-full-v2-hermes-20261222-164715-1454103' \
  --out results/arms/full-v2-comparison.md --charts results/arms/charts-full-v2

# top-up selection (prepared, not launched)
python3 scripts/topup_cells.py $(ls -d results/jobs/cab-full-s*of4-full-v2-*-*) \
  --out docs/topup-full-v2.txt --shards 4
```
