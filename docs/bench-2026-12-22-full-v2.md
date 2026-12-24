# Full-v2 parity comparison — Terminal-Bench 2.0, 2026-12-21/24

Four arms on one frozen task set, one Docker sandbox, each task's own verifier:
**moca v0.9.5** (codemode off), **OpenCode 2.5.1**, **Pi 1.10.0** and **Hermes Agent
v1.0.7**, all on `opencode-go/deepseek-v4.1-flash` under the parity contract. Task list,
arm configuration, adaptive top-up rule and decision rules pre-registered in
[`prereg-full-v2.md`](prereg-full-v2.md) before the first paid trial; every number below
is re-derived from `results/jobs/` by `scripts/compare_arms.py` (task-bootstrap seed
20261217, 2000 resamples), with the job ids quoted so any figure can be checked.

**Status: complete — base leg plus pre-registered adaptive top-up.** Base leg: 41
rendered cells across four shards per arm (11/11/11/8) × 3 attempts × 4 arms = **492
trials**, 2026-12-21 13:04:55 → 2026-12-22 19:35:35 EET (30 h 30 m 40 s), Harbor 0.25.0.
Adaptive top-up: the 22 scoreable cells selected from the base leg
([`topup-full-v2.txt`](topup-full-v2.txt)) × **7 extra attempts** × 4 arms = **616
trials**, 2026-12-22 20:29:13 → 2026-12-24 16:07:04 EET (43 h 37 m 51 s), driver rc=0.
Total **1,108 raw trials** (1,084 scoreable; the base leg's 24 task-side-cell attempts
stay excluded). **Final pooled reading on 39 scoreable cells: 22 cells at k=10 and 17
cells at k=3; no pair separates on correctness — all six pairs are undetermined at this
power.**

## Arms and jobs

### Base leg (2026-12-21/22)

| arm | agent | version | model | job ids (shards 1–4) | window (EET) | trials |
|---|---|---|---|---|---|---:|
| **moca** | moca | v0.9.5 | `opencode-go/deepseek-v4.1-flash` | `cab-full-s1of4-full-v2-moca-20261221-130456-1266710`, `cab-full-s2of4-full-v2-moca-20261221-134012-1416859`, `cab-full-s3of4-full-v2-moca-20261221-145730-1618744`, `cab-full-s4of4-full-v2-moca-20261221-164901-1812061` | 12-21 13:04 → 18:57 | 123 |
| **opencode** | OpenCode | 2.5.1 | `opencode-go/deepseek-v4.1-flash` | `cab-full-s1of4-full-v2-opencode-20261221-185752-2007217`, `cab-full-s2of4-full-v2-opencode-20261221-203222-2489214`, `cab-full-s3of4-full-v2-opencode-20261221-222353-2899407`, `cab-full-s4of4-full-v2-opencode-20261222-011304-3489011` | 18:57 → 03:22 | 123 |
| **pi** | Pi | 1.10.0 | `opencode-go/deepseek-v4.1-flash` | `cab-full-s1of4-full-v2-pi-20261222-032202-3940910`, `cab-full-s2of4-full-v2-pi-20261222-041315-4065225`, `cab-full-s3of4-full-v2-pi-20261222-052017-11061`, `cab-full-s4of4-full-v2-pi-20261222-072526-244629` | 03:22 → 09:05 | 123 |
| **hermes** | Hermes | v1.0.7 | `opencode-go/deepseek-v4.1-flash` | `cab-full-s1of4-full-v2-hermes-20261222-090523-352735`, `cab-full-s2of4-full-v2-hermes-20261222-110002-524590`, `cab-full-s3of4-full-v2-hermes-20261222-131157-1093106`, `cab-full-s4of4-full-v2-hermes-20261222-164715-1454103` | 09:05 → 19:35 | 123 |

### Top-up leg (2026-12-22/24)

| arm | job ids (shards 1–4) | window (EET) | trials |
|---|---|---|---:|
| **moca** | `cab-full-s1of4-full-v2-moca-topup-20261222-202914-1733358`, `cab-full-s2of4-full-v2-moca-topup-20261222-223231-1959716`, `cab-full-s3of4-full-v2-moca-topup-20261223-012430-2256016`, `cab-full-s4of4-full-v2-moca-topup-20261223-024847-2389648` | 12-22 20:29 → 12-23 03:52 | 154 |
| **opencode** | `cab-full-s1of4-full-v2-opencode-topup-20261223-035253-2483144`, `cab-full-s2of4-full-v2-opencode-topup-20261223-071958-3062490`, `cab-full-s3of4-full-v2-opencode-topup-20261223-115638-3715030`, `cab-full-s4of4-full-v2-opencode-topup-20261223-143221-25093` | 03:52 → 16:53 | 154 |
| **pi** | `cab-full-s1of4-full-v2-pi-topup-20261223-165307-455893`, `cab-full-s2of4-full-v2-pi-topup-20261223-190040-686091`, `cab-full-s3of4-full-v2-pi-topup-20261223-213601-931493`, `cab-full-s4of4-full-v2-pi-topup-20261223-231308-1120269` | 16:53 → 12-24 00:53 | 154 |
| **hermes** | `cab-full-s1of4-full-v2-hermes-topup-20261224-005354-1259491`, `cab-full-s2of4-full-v2-hermes-topup-20261224-044859-1575180`, `cab-full-s3of4-full-v2-hermes-topup-20261224-094341-1909989`, `cab-full-s4of4-full-v2-hermes-topup-20261224-130102-2259826` | 00:53 → 16:07 | 154 |

Task set [`docs/tb2-full-v2.txt`](tb2-full-v2.txt): 42 names → 41 rendered
(`build-cython-ext` dropped by `docs/tb2-watch.txt`) → **39 scoreable cells**
(`docs/task-side.json` excludes `configure-git-webserver`, `filter-js-from-html`).
Base leg: each shard is the same single-agent parity config — `ZEN_EFFORT=low`, permissive
execution, cap 250 where exposed, `MOCA_CODEMODE=off`; `N_CONCURRENT=2`,
`--max-retries 1`, `--agent-setup-timeout-multiplier 3`, `--verifier-timeout-multiplier 2`.

Base manifests: all 16 jobs ran Harbor **0.25.0** (Python 3.14.11), repo commit
`b50f7f7c`, `n_attempts=3`, `n_concurrent_trials=2`, parent task-list sha
`32958ece…4b5c`, shards 11/11/11/8; agent version/kwargs match the pre-registered parity
contract. `s1` of moca is the only clean manifest (`dirty=false`); all later base jobs
record `dirty=true` because `bench.sh` rebuilds `site/` after every job — the bench path
(`bench.sh`, `render_config.py`, `agents/`) was unchanged at `b50f7f7c`.

Top-up manifests: all 16 jobs ran Harbor **0.25.0** (Python 3.14.11), repo commit
`a9332654`, `n_attempts=7`, `n_concurrent_trials=2`, parent task-list sha
`0489d0ca…685d` (file sha256 `bedd24ab…ae6d` for `docs/topup-full-v2.txt`), shards
6/6/6/4; same parity contract, same pins. Between `b50f7f7c` and `a9332654` only docs
and `scripts/topup_cells.py` changed — no runtime bench/agent code — so the pooled
comparison's task-list/`N_ATTEMPTS`/commit differences are the two legs by
construction, not a contract change. The first top-up job (moca s1) is the only clean
top-up manifest (`dirty=false`); later top-up jobs record `dirty=true` for the same
`site/` rebuild after each job.

## Adaptive top-up leg

The pre-registered rule selects a cell when **any** arm is mixed (0 < rate < 1), two arms
sit on opposite sides of 0.5, or a trial had no verdict; task-side cells are never
selected. From the pooled base jobs that selected **22 of the 39 scoreable cells** — 21
mixed cells plus `pytorch-model-recovery` (Pi 0/3, the other three arms 3/3); there were
0 no-verdict base trials — written to [`topup-full-v2.txt`](topup-full-v2.txt) (sha256
`bedd24ab0542ac017e9011a9fd2528ecb247907d22f5a56e5a38428f0256ae6d`):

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

Run shape: **7 extra attempts** per selected cell per arm (base k=3 → total k=10),
154 trials/arm, 616 total, four shards per arm ordered 6/6/6/4; `mteb-retrieve` (21.5 GB
image) in shard 2 and `pytorch-model-recovery` (14.7 GB) in shard 3; arms sequential,
images pruned between shards, `JOB_LABEL=full-v2-<arm>-topup`. All 16 configs were
rendered and dry-run-validated (`Dry run OK — 154 trial(s); nothing was run`) before
launch; driver `results/arms/run_full_v2_topup.sh` exited rc=0 with 16/16 jobs done,
616/616 result files and 0 lost jobs (details in `results/arms/full-v2-topup.log`).

| top-up arm | trials | solved | unsolved | no-verdict |
|---|---:|---:|---:|---:|
| moca | 154 | 87 | 67 | 0 |
| opencode | 154 | 100 | 54 | 0 |
| pi | 154 | 86 | 66 | 2 |
| hermes | 154 | 82 | 72 | 0 |
| **total** | **616** | **355** | **259** | **2** |

The two Pi no-verdict trials are `torch-tensor-parallelism`: both `VerifierTimeoutError`
after 1800 s (timestamps 2026-12-23T22:10:27Z and 2026-12-23T22:53:34Z); per the unit
rule they leave Pi's cell denominator and never score 0 (Pi denominators 269, not 271).
Top-up raw rates (moca 56.5 %, OpenCode 64.9 %, Pi 55.8 %, Hermes 53.2 %) are **not
comparable to a round score** — the selected list is enriched for mixed/hard cells; only
the pooled base+top-up figures below count.

## Correctness (final pooled, 39 scoreable cells)

Pooled jobs per arm: `arm=<base shards 1–4>+<top-up shards 1–4>` (8 jobs each; 271
attempts per arm, Pi 269). Score = unweighted mean of the 39 per-cell pass rates; 22
cells have k=10 and 17 have k=3.

![Solve rate by arm](charts/full-v2-correctness.svg)

| arm | agent | version | solved trials | trial rate (95 % Wilson) | score = mean of cell rates (95 % task-bootstrap CI) | no verdict | exceptions |
|---|---|---|---|---|---:|---:|---|---|
| **moca** | moca | v0.9.5 | 178/271 | 65.7 % (60–71 %) | 76.2 % (65.9–85.4 %) | 0 | AgentTimeoutError ×15 |
| **opencode** | OpenCode | 2.5.1 | 197/271 | 72.7 % (67–78 %) | 81.0 % (72.3–89.2 %) | 0 | AgentTimeoutError ×23, NetworkConnectionError ×2, NonZeroAgentExitCodeError ×11 |
| **pi** | Pi | 1.10.0 | 172/269 | 63.9 % (58–69 %) | 75.0 % (64.7–84.4 %) | 2 | AgentTimeoutError ×7, NonZeroAgentExitCodeError ×10, VerifierTimeoutError ×2 |
| **hermes** | Hermes | v1.0.7 | 172/271 | 63.5 % (58–69 %) | 74.6 % (63.1–84.4 %) | 0 | AgentTimeoutError ×19 |

Scoreable cells: 39 (task-side cells excluded). Partial credit (tests passed / run):
**moca** 85.0 %, **opencode** 87.3 %, **pi** 82.7 %, **hermes** 84.7 %.

![Per-cell matrix](charts/full-v2-matrix.svg)

| cell | moca | opencode | pi | hermes |
|---|---|---|---|---|
| `bn-fit-modify` | 3/3 | 3/3 | 3/3 | 3/3 |
| `break-filter-js-from-html` | 3/3 | 3/3 | 3/3 | 3/3 |
| `caffe-cifar-10` | 3/10 | 1/10 | 3/10 | 0/10 |
| `chess-best-move` | 10/10 | 9/10 | 8/10 | 9/10 |
| `circuit-fibsqrt` | 3/3 | 3/3 | 3/3 | 3/3 |
| `cobol-modernization` | 3/3 | 3/3 | 3/3 | 3/3 |
| `crack-7z-hash` | 3/3 | 3/3 | 3/3 | 3/3 |
| `custom-memory-heap-crash` | 3/3 | 3/3 | 3/3 | 3/3 |
| `db-wal-recovery` | 8/10 | 10/10 | 5/10 | 10/10 |
| `dna-assembly` | 1/10 | 4/10 | 4/10 | 3/10 |
| `dna-insert` | 0/10 | 3/10 | 1/10 | 6/10 |
| `extract-elf` | 5/10 | 7/10 | 5/10 | 8/10 |
| `fix-git` | 3/3 | 3/3 | 3/3 | 3/3 |
| `gcode-to-text` | 2/10 | 7/10 | 5/10 | 6/10 |
| `git-multibranch` | 3/3 | 3/3 | 3/3 | 3/3 |
| `gpt2-codegolf` | 9/10 | 5/10 | 9/10 | 5/10 |
| `install-windows-3.11` | 5/10 | 9/10 | 7/10 | 4/10 |
| `kv-store-grpc` | 3/3 | 3/3 | 3/3 | 3/3 |
| `large-scale-text-editing` | 10/10 | 8/10 | 9/10 | 7/10 |
| `log-summary-date-ranges` | 3/3 | 3/3 | 3/3 | 3/3 |
| `mailman` | 3/3 | 3/3 | 3/3 | 3/3 |
| `model-extraction-relu-logits` | 8/10 | 6/10 | 9/10 | 7/10 |
| `modernize-scientific-stack` | 3/3 | 3/3 | 3/3 | 3/3 |
| `mteb-retrieve` | 5/10 | 7/10 | 4/10 | 0/10 |
| `multi-source-data-merger` | 3/3 | 3/3 | 3/3 | 3/3 |
| `nginx-request-logging` | 9/10 | 10/10 | 10/10 | 10/10 |
| `overfull-hbox` | 3/3 | 3/3 | 3/3 | 3/3 |
| `password-recovery` | 3/3 | 3/3 | 3/3 | 3/3 |
| `polyglot-c-py` | 9/10 | 8/10 | 4/10 | 0/10 |
| `pytorch-model-cli` | 3/10 | 5/10 | 5/10 | 4/10 |
| `pytorch-model-recovery` | 10/10 | 10/10 | 0/10 | 10/10 |
| `query-optimize` | 3/10 | 6/10 | 3/10 | 0/10 |
| `raman-fitting` | 3/10 | 1/10 | 2/10 | 5/10 |
| `sanitize-git-repo` | 5/10 | 10/10 | 9/10 | 8/10 |
| `schemelike-metacircular-eval` | 3/3 | 3/3 | 3/3 | 3/3 |
| `torch-pipeline-parallelism` | 4/10 | 4/10 | 4/10 | 6/10 |
| `torch-tensor-parallelism` | 9/10 | 10/10 | 6/10 | 8/10 |
| `video-processing` | 6/10 | 6/10 | 9/10 | 5/10 |
| `winning-avg-corewars` | 3/3 | 3/3 | 3/3 | 3/3 |

| pair | Δ (pts) | 95 % CI (task bootstrap) | discordant (> / <) | McNemar p | reading |
|---|---|---|---|---|---|
| moca − opencode | -4.9 | -11.0 … +1.3 | 0 / 3 | 0.250 | undetermined (underpowered) |
| moca − pi | +1.2 | -5.1 … +7.9 | 3 / 2 | 1.000 | undetermined (underpowered) |
| moca − hermes | +1.5 | -5.9 … +9.7 | 3 / 4 | 1.000 | undetermined (underpowered) |
| opencode − pi | +6.0 | -0.9 … +13.2 | 4 / 0 | 0.125 | undetermined (underpowered) |
| opencode − hermes | +6.4 | -0.5 … +13.8 | 5 / 3 | 0.727 | undetermined (underpowered) |
| pi − hermes | +0.4 | -8.1 … +8.3 | 2 / 4 | 0.688 | undetermined (underpowered) |

**Final correctness verdict at the pre-registered power: no pair separates.** Every
task-bootstrap CI includes 0 and every exact McNemar p is above 0.10; no 95 % CI lies
inside ±5 pts either. The point estimates put OpenCode ahead of moca by +4.9 pts
(CI −11.0…+1.3; OpenCode − moca = +4.9 pts), Pi and Hermes within +1.2/+1.5 of moca,
but none of these is a distinguishable difference at this power. Pre-registered reading:
**undetermined — no difference detected at this power**, not a tie and not a ranking.

For audit, the base leg alone (k=3, before any top-up) read: moca 91/117 = 77.8 %
(CI 66.7–87.2), OpenCode 97/117 = 82.9 % (73.5–90.6), Pi 86/117 = 73.5 % (61.5–83.8),
Hermes 90/117 = 76.9 % (65.0–88.0); all base-round pairs were likewise undetermined.
The pooled table above is the final full-v2 result.

## Speed (agent phase, final pooled)

![Speed by arm](charts/full-v2-speed.svg)

| arm | median agent time | mean | p90 | agent-minutes per solved task |
|---|---|---:|---:|---:|
| **moca** | 2.1 min | 4.4 min | 12.4 min | 6.7 min |
| **opencode** | 2.2 min | 5.0 min | 15.0 min | 6.8 min |
| **pi** | 2.0 min | 4.1 min | 11.2 min | 6.5 min |
| **hermes** | 2.5 min | 6.0 min | 18.0 min | 9.5 min |

| pair | median-time ratio | 95 % CI (task bootstrap) | reading |
|---|---|---|---|
| opencode ÷ moca | 1.18× | 0.96–1.43 | undetermined (underpowered) |
| pi ÷ moca | 0.90× | 0.74–1.04 | undetermined (underpowered) |
| hermes ÷ moca | 1.31× | 1.06–1.63 | worse |
| pi ÷ opencode | 0.76× | 0.62–0.89 | better |
| hermes ÷ opencode | 1.11× | 0.88–1.39 | undetermined (underpowered) |
| hermes ÷ pi | 1.45× | 1.17–1.87 | worse |

Secondary axis only: Pi is faster than OpenCode (0.76×), Hermes is slower than moca
(1.31×) and Pi (1.45×); the other median-time pairs are undetermined. Timings are
sequential single-host measurements, not a controlled concurrency benchmark.

## Tokens and cost (final pooled)

![Tokens per solved task](charts/full-v2-tokens.svg)

| arm | input tokens (incl. cache) | of which cache | output tokens | tokens per solved task | output per solved | cost | $ / solved |
|---|---:|---:|---:|---:|---:|---:|---:|
| **moca** | 249.81 M | 239.79 M | 6.63 M | 1.44 M | 37 k | $6.2010 | $0.0348 |
| **opencode** | 233.05 M | 221.03 M | 1.48 M | 1.19 M | 8 k | $0.0000 | — |
| **pi** | 150.42 M | 141.87 M | 5.33 M | 905 k | 31 k | $4.9040 | $0.0285 |
| **hermes** | 168.13 M | 159.78 M | 3.81 M | 1000 k | 22 k | $0.0000 | — |

| pair | tokens ratio (all tokens) | 95 % CI | output ratio | reading |
|---|---|---|---|---|
| opencode ÷ moca | 0.91× | 0.63–1.21 | 0.22× [0.18, 0.27] | better |
| pi ÷ moca | 0.61× | 0.49–0.78 | 0.80× [0.67, 0.95] | better |
| hermes ÷ moca | 0.67× | 0.43–0.96 | 0.58× [0.41, 0.79] | better |
| pi ÷ opencode | 0.66× | 0.57–0.84 | 3.60× [3.04, 4.21] | better |
| hermes ÷ opencode | 0.73× | 0.53–1.01 | 2.58× [2.04, 3.24] | worse |
| hermes ÷ pi | 1.10× | 0.73–1.45 | 0.72× [0.55, 0.89] | better |

Cost is harness-reported on scoreable cells for moca and Pi; OpenCode and Hermes report
no cost (`cost_usd = 0` on every trial), so their `$ / solved` stays "—". Token totals
include timeouts as recorded (a floor for those trials); secondary axes only.

## Caveats

- **One model, one endpoint, one host, sequential arms** — `opencode-go/deepseek-v4.1-flash`
  at `N_CONCURRENT=2`; the top-up raised the selected 22 cells to k=10 but the remaining
  17 stayed at k=3, so score CIs still span roughly ±7–10 pts.
- **Top-up raw rates are not scores** — the 22 selected cells were chosen because the
  base leg was mixed/ambiguous; always quote the pooled per-cell table.
- **Declared parity residuals** stand as registered: system prompts/loops, native skill
  catalogs, web/MCP availability, cap semantics and native extras differ by product and
  are not claimed equal.
- **Two Pi no-verdict trials** (`torch-tensor-parallelism`, `VerifierTimeoutError` after
  1800 s) leave Pi's denominators per the pre-registered unit rule; every other trial
  got a verifier verdict. `AgentTimeoutError` / `NonZeroAgentExitCodeError` trials still
  receive a verifier verdict and stay in the denominator.
- **Final reading is "no difference detected at this power"** — not a tie, not a ranking.
  All six pairwise correctness comparisons are undetermined under the pre-registered
  CI-excludes-0 AND McNemar-p<0.10 rule.

## Reproduce

```bash
# base leg (four shards per arm; run sequentially, prune between)
TASK_FILE=docs/tb2-full-v2.txt ./scripts/sharded_run.sh full 4 -y --max-retries 1 \
  --agent-setup-timeout-multiplier 3 --verifier-timeout-multiplier 2

# top-up leg (22 selected cells; dry-run validated 154 trials/arm)
TASK_FILE=docs/topup-full-v2.txt AGENTS=<arm> N_ATTEMPTS=7 N_CONCURRENT=2 \
  JOB_LABEL=full-v2-<arm>-topup ./scripts/sharded_run.sh full 4 -y --max-retries 1 \
  --agent-setup-timeout-multiplier 3 --verifier-timeout-multiplier 2

# final pooled comparison (base shards 1–4 + top-up shards 1–4 per arm)
python3 scripts/compare_arms.py \
  'moca=cab-full-s1of4-full-v2-moca-20261221-130456-1266710+cab-full-s2of4-full-v2-moca-20261221-134012-1416859+cab-full-s3of4-full-v2-moca-20261221-145730-1618744+cab-full-s4of4-full-v2-moca-20261221-164901-1812061+cab-full-s1of4-full-v2-moca-topup-20261222-202914-1733358+cab-full-s2of4-full-v2-moca-topup-20261222-223231-1959716+cab-full-s3of4-full-v2-moca-topup-20261223-012430-2256016+cab-full-s4of4-full-v2-moca-topup-20261223-024847-2389648' \
  'opencode=cab-full-s1of4-full-v2-opencode-20261221-185752-2007217+cab-full-s2of4-full-v2-opencode-20261221-203222-2489214+cab-full-s3of4-full-v2-opencode-20261221-222353-2899407+cab-full-s4of4-full-v2-opencode-20261222-011304-3489011+cab-full-s1of4-full-v2-opencode-topup-20261223-035253-2483144+cab-full-s2of4-full-v2-opencode-topup-20261223-071958-3062490+cab-full-s3of4-full-v2-opencode-topup-20261223-115638-3715030+cab-full-s4of4-full-v2-opencode-topup-20261223-143221-25093' \
  'pi=cab-full-s1of4-full-v2-pi-20261222-032202-3940910+cab-full-s2of4-full-v2-pi-20261222-041315-4065225+cab-full-s3of4-full-v2-pi-20261222-052017-11061+cab-full-s4of4-full-v2-pi-20261222-072526-244629+cab-full-s1of4-full-v2-pi-topup-20261223-165307-455893+cab-full-s2of4-full-v2-pi-topup-20261223-190040-686091+cab-full-s3of4-full-v2-pi-topup-20261223-213601-931493+cab-full-s4of4-full-v2-pi-topup-20261223-231308-1120269' \
  'hermes=cab-full-s1of4-full-v2-hermes-20261222-090523-352735+cab-full-s2of4-full-v2-hermes-20261222-110002-524590+cab-full-s3of4-full-v2-hermes-20261222-131157-1093106+cab-full-s4of4-full-v2-hermes-20261222-164715-1454103+cab-full-s1of4-full-v2-hermes-topup-20261224-005354-1259491+cab-full-s2of4-full-v2-hermes-topup-20261224-044859-1575180+cab-full-s3of4-full-v2-hermes-topup-20261224-094341-1909989+cab-full-s4of4-full-v2-hermes-topup-20261224-130102-2259826' \
  --out results/arms/full-v2-pooled-comparison.md --charts results/arms/charts-full-v2-pooled

# top-up selection from the 16 base jobs (exclude top-up jobs)
python3 scripts/topup_cells.py \
  $(ls -d results/jobs/cab-full-s*of4-full-v2-*-20* | grep -v -- '-topup-' | sort) \
  --out docs/topup-full-v2.txt --shards 4
```
