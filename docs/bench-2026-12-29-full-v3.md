# Full-v3 four-arm comparison — Terminal-Bench 2.0, 2026-12-28/29

Four arms on one frozen task set, one Docker sandbox, each task's own verifier:
**moca v0.9.8**, **OpenCode 2.6.7**, **Pi 1.11.0** and **Hermes Agent v1.1.0**, all on
`opencode-go/deepseek-v4.1-flash` under the parity contract, **`WEB_POLICY=disabled` on
all four arms** (moca's `web.enabled` switch, D14 — the first round with complete web
parity; base and top-up audits: 0 contaminated trials). Task list, arm configuration,
priority top-up rule and the verdict-v2 decision rules were pre-registered in
[`prereg-full-v3.md`](prereg-full-v3.md) before the first paid trial; every number below
is re-derived from `results/jobs/` by `scripts/compare_arms.py` (task-bootstrap seed
20261217, 2000 resamples; permutation test 20,000 draws), with the job ids quoted so any
figure can be checked.

**Status: complete — base leg plus pre-registered priority top-up.** Base leg: 28
scoreable cells in four contiguous shards of 7, `N_ATTEMPTS=3` × 4 arms = **336 trials**,
run **interleaved across arms** (`INTERLEAVE_ARMS=1`, arm order rotated per shard),
2026-12-28 01:30:16 → 22:14:45 EET (20 h 44 m 28 s), Harbor 0.25.0. Adaptive top-up: the
**12 priority-ranked cells** selected from the pooled base jobs
([`topup-full-v3.txt`](topup-full-v3.txt), sha256
`c8901db48269434a9ec320c5d77ea98b094c25f78810dd0a109df72e90c20ae3`) × **7 extra
attempts** × 4 arms = **336 trials**, one job per arm, 2026-12-28 23:32:27 →
2026-12-29 23:54:59 EET (24 h 22 m 32 s), driver rc=0. Total **672 raw trials** (661 with
a verifier verdict; 11 no-verdict). **Final pooled reading on 28 scoreable cells: 12
cells at k=10 and 16 cells at k=3; no pair separates on correctness — all six pairs are
undetermined at this power.**

## Arms and jobs

### Base leg (2026-12-28, interleaved)

| shard | arm | job id | window (EET) | trials |
|---|---|---|---|---:|
| 1/4 | **moca** | `cab-full-s1of4-full-v3-moca-20261228-013236-1916729` | 01:32 → 01:51 | 21 |
| 1/4 | **opencode** | `cab-full-s1of4-full-v3-opencode-20261228-015203-1961444` | 01:52 → 02:29 | 21 |
| 1/4 | **pi** | `cab-full-s1of4-full-v3-pi-20261228-022933-2166782` | 02:29 → 02:55 | 21 |
| 1/4 | **hermes** | `cab-full-s1of4-full-v3-hermes-20261228-025521-2238171` | 02:55 → 04:08 | 21 |
| 2/4 | **opencode** | `cab-full-s2of4-full-v3-opencode-20261228-040817-2334673` | 04:08 → 05:33 | 21 |
| 2/4 | **pi** | `cab-full-s2of4-full-v3-pi-20261228-053325-2591143` | 05:33 → 06:28 | 21 |
| 2/4 | **hermes** | `cab-full-s2of4-full-v3-hermes-20261228-062901-2709186` | 06:29 → 08:59 | 21 |
| 2/4 | **moca** | `cab-full-s2of4-full-v3-moca-20261228-085927-2877042` | 08:59 → 09:56 | 21 |
| 3/4 | **pi** | `cab-full-s3of4-full-v3-pi-20261228-095634-2977396` | 09:56 → 11:15 | 21 |
| 3/4 | **hermes** | `cab-full-s3of4-full-v3-hermes-20261228-111557-3058285` | 11:16 → 13:24 | 21 |
| 3/4 | **moca** | `cab-full-s3of4-full-v3-moca-20261228-132440-3185823` | 13:24 → 14:57 | 21 |
| 3/4 | **opencode** | `cab-full-s3of4-full-v3-opencode-20261228-145753-3278744` | 14:57 → 16:27 | 21 |
| 4/4 | **hermes** | `cab-full-s4of4-full-v3-hermes-20261228-162744-3505798` | 16:27 → 18:29 | 21 |
| 4/4 | **moca** | `cab-full-s4of4-full-v3-moca-20261228-183010-3682404` | 18:30 → 19:35 | 21 |
| 4/4 | **opencode** | `cab-full-s4of4-full-v3-opencode-20261228-193516-3786495` | 19:35 → 20:58 | 21 |
| 4/4 | **pi** | `cab-full-s4of4-full-v3-pi-20261228-205856-4068184` | 20:59 → 22:14 | 21 |

### Top-up leg (2026-12-28/29, one job per arm)

| arm | job id | window (EET) | trials |
|---|---|---|---:|
| **hermes** | `cab-full-hermes-topup-20261228-233223-49104` | 12-28 23:32 → 12-29 08:40 | 84 |
| **moca** | `cab-full-moca-topup-20261229-084102-730350` | 08:41 → 14:06 | 84 |
| **opencode** | `cab-full-opencode-topup-20261229-140628-1181797` | 14:06 → 20:05 | 84 |
| **pi** | `cab-full-pi-topup-20261229-200611-2385078` | 20:06 → 23:54 | 84 |

Task set [`docs/tb2-full-v3.txt`](tb2-full-v3.txt) (FROZEN 2026-12-27; file sha256
`a1d36bbd…2aa9`, sorted-list sha256 `964940e4…e7f7`): 28 names = 22 full-v2
discriminating cells + 6 saturated anchors (one per category), all scoreable. Shards
(7 cells each): s1 `fix-git, mailman, password-recovery, multi-source-data-merger,
custom-memory-heap-crash, bn-fit-modify, pytorch-model-recovery`; s2 `polyglot-c-py,
mteb-retrieve, dna-insert, query-optimize, db-wal-recovery, install-windows-3.11,
sanitize-git-repo`; s3 `gcode-to-text, gpt2-codegolf, raman-fitting, video-processing,
dna-assembly, extract-elf, large-scale-text-editing`; s4 `model-extraction-relu-logits,
caffe-cifar-10, torch-tensor-parallelism, pytorch-model-cli, chess-best-move,
torch-pipeline-parallelism, nginx-request-logging`.

Every job ran the single-agent parity config: `ZEN_EFFORT=low`, permissive execution, cap
250 where exposed, `WEB_POLICY=disabled`, `N_CONCURRENT=2`, `--max-retries 1`,
`--agent-setup-timeout-multiplier 3`, `--verifier-timeout-multiplier 2`, plus the pins
passed explicitly (`MOCA_VERSION=v0.9.8`, `OPENCODE_VERSION=2.6.7`, `PI_VERSION=1.11.0`,
`HERMES_VERSION=v1.1.0`) and `TASK_FILE=docs/tb2-full-v3.txt` so the manifests carry the
parent fingerprint.

Manifests: all 20 jobs ran Harbor **0.25.0** (Python 3.14.11), repo commit `cf06db7`;
base `n_attempts=3`, shards 7/7/7/7, `shard.parent_task_list_sha256 = 964940e4…e7f7`
(`docs/tb2-full-v3.txt`, 28 names); top-up jobs `n_attempts=7`,
`dataset.task_list_sha256 = f69b2bff…` (12 names), `TASK_FILE=docs/topup-full-v3.txt`.
`s1` of moca is the only clean base manifest (`dirty=false`); later jobs record
`dirty=true` because `bench.sh` rebuilds `site/` after every job — the bench path
(`bench.sh`, `render_config.py`, `agents/`) was unchanged at `cf06db7`. Image pruning
between legs kept free disk at ≥ 12 G (unused cell images were pruned twice mid-job, with
no effect on any trial).

## Adaptive top-up leg

The pre-registered rule selects a cell when **any** arm is mixed (0 < rate < 1), two arms
sit on opposite sides of 0.5, or a trial had no verdict (no-verdict cells are always
kept); with more than **12** eligible cells the list is capped at 12 by
`priority = cross-arm spread + Σ p(1−p)` and **no-verdict cells are always kept**. From
the pooled base jobs 28 cells were eligible; the cap kept these **12**
([`topup-full-v3.txt`](topup-full-v3.txt)):

```
db-wal-recovery           gcode-to-text             gpt2-codegolf
install-windows-3.11      model-extraction-relu-logits
polyglot-c-py             pytorch-model-cli         pytorch-model-recovery
query-optimize            torch-pipeline-parallelism
torch-tensor-parallelism  video-processing
```

Run shape: **7 extra attempts** per selected cell per arm (base k=3 → total k=10), 84
trials/arm, 336 total, **one job per arm** (hermes → moca → opencode → pi), the 12 cells
are not sharded; `JOB_LABEL=<arm>-topup`; arms sequential, images pruned between jobs.

| top-up arm | trials | solved | unsolved | no-verdict |
|---|---:|---:|---:|---:|
| moca | 84 | 59 | 25 | 0 |
| opencode | 84 | 58 | 25 | 1 |
| pi | 84 | 46 | 29 | 9 |
| hermes | 84 | 57 | 27 | 0 |
| **total** | **336** | **220** | **106** | **10** |

Top-up raw rates are **not comparable to a round score** — the selected list is enriched
for mixed/hard cells; only the pooled base+top-up figures below count.

**No-verdict trials (leave the cell denominator, never score 0):**

- **Pi, 9 trials — npm registry failure at the pi install step** (first 9 trials of the pi
  top-up job, 19:54:31–19:56:25 EET 2026-12-29): 3 × `npm error code ETARGET` ("No
  matching version found for `@aws-sdk/core@^3.982.4`") and 6 × `npm error 404
  '@aws-sdk/nested-clients@…3.998.12.tgz' is not in this registry`. The trials failed
  before the agent ran (`NonZeroAgentExitCodeError`, ~28 s each); the remaining 75 trials
  of the job installed fine. One cell each across 9 of the 12 top-up cells.
- **Pi, 1 trial — `VerifierTimeoutError`** (1800 s) on `torch-tensor-parallelism` in base
  shard 4.
- **OpenCode, 1 trial — `VerifierTimeoutError`** (1800 s) in the opencode top-up job.

Base leg: moca 49/84, opencode 58/84, pi 54/83 (+1 no-verdict), hermes 47/84; 208 solved /
127 unsolved / 1 no-verdict of 336.

## Correctness (final pooled, 28 scoreable cells)

Pooled jobs per arm: `arm=<base shards 1–4>+<arm>-topup` (5 jobs each; 168 attempts per
arm, pi 158 attempted-with-verdict after 10 no-verdicts). Score = unweighted mean of the
28 per-cell pass rates; 12 cells have k=10 and 16 have k=3.

![Solve rate by arm](charts/full-v3-correctness.svg)

| arm | agent | version | solved trials | trial rate (95 % Wilson) | score = mean of cell rates (95 % task-bootstrap CI) | no verdict | exceptions |
|---|---|---|---|---|---:|---:|---|---|
| **moca** | moca | v0.9.8 | 108/168 | 64.3 % (57–71 %) | 64.4 % (52.3–76.6 %) | 0 | AgentTimeoutError ×12 |
| **opencode** | OpenCode | 2.6.7 | 116/167 | 69.5 % (62–76 %) | 68.5 % (57.6–79.3 %) | 1 | AgentTimeoutError ×5, VerifierTimeoutError ×1 |
| **pi** | Pi | 1.11.0 | 100/158 | 63.3 % (56–70 %) | 63.7 % (51.3–76.5 %) | 10 | AgentTimeoutError ×4, NonZeroAgentExitCodeError ×18, VerifierTimeoutError ×1 |
| **hermes** | Hermes | v1.1.0 | 104/168 | 61.9 % (54–69 %) | 63.8 % (51.0–77.3 %) | 0 | AgentTimeoutError ×6 |

Scoreable cells: 28 (task-side cells excluded). Partial credit (tests passed / run):
**moca** 87.4 %, **opencode** 88.8 %, **pi** 82.4 %, **hermes** 87.2 %.

![Per-cell matrix](charts/full-v3-matrix.svg)

| cell | moca | opencode | pi | hermes |
|---|---|---|---|---|
| `bn-fit-modify` | 3/3 | 2/3 | 3/3 | 3/3 |
| `caffe-cifar-10` | 0/3 | 1/3 | 1/3 | 0/3 |
| `chess-best-move` | 3/3 | 2/3 | 2/3 | 3/3 |
| `custom-memory-heap-crash` | 3/3 | 3/3 | 2/3 | 3/3 |
| `db-wal-recovery` | 8/10 | 3/10 | 6/10 | 6/10 |
| `dna-assembly` | 0/3 | 0/3 | 0/3 | 0/3 |
| `dna-insert` | 0/3 | 1/3 | 0/3 | 1/3 |
| `extract-elf` | 1/3 | 1/3 | 0/3 | 0/3 |
| `fix-git` | 3/3 | 3/3 | 3/3 | 3/3 |
| `gcode-to-text` | 3/10 | 7/10 | 9/10 | 9/10 |
| `gpt2-codegolf` | 6/10 | 8/10 | 8/10 | 9/10 |
| `install-windows-3.11` | 7/10 | 8/10 | 8/10 | 7/10 |
| `large-scale-text-editing` | 3/3 | 2/3 | 3/3 | 2/3 |
| `mailman` | 2/3 | 3/3 | 3/3 | 3/3 |
| `model-extraction-relu-logits` | 6/10 | 8/10 | 8/10 | 6/10 |
| `mteb-retrieve` | 1/3 | 1/3 | 1/3 | 1/3 |
| `multi-source-data-merger` | 3/3 | 3/3 | 3/3 | 3/3 |
| `nginx-request-logging` | 3/3 | 3/3 | 3/3 | 3/3 |
| `password-recovery` | 3/3 | 3/3 | 3/3 | 3/3 |
| `polyglot-c-py` | 10/10 | 8/10 | 5/10 | 2/10 |
| `pytorch-model-cli` | 5/10 | 4/10 | 4/10 | 2/10 |
| `pytorch-model-recovery` | 10/10 | 10/10 | 0/10 | 10/10 |
| `query-optimize` | 2/10 | 6/10 | 7/10 | 1/10 |
| `raman-fitting` | 1/3 | 1/3 | 1/3 | 1/3 |
| `sanitize-git-repo` | 2/3 | 3/3 | 3/3 | 3/3 |
| `torch-pipeline-parallelism` | 4/10 | 4/10 | 4/10 | 3/10 |
| `torch-tensor-parallelism` | 9/10 | 9/10 | 5/10 | 8/10 |
| `video-processing` | 7/10 | 9/10 | 5/10 | 9/10 |

Presence of `x/10` marks the 12 topped-up cells (k=10); `x/3` are the 16 base-only cells
(k=3). Matrix denominators count every attempt (the pre-existing display convention):
Pi's `torch-tensor-parallelism` reads 5/10 with 8 scored attempts (2 no-verdicts — one
`VerifierTimeoutError`, one install failure), and the other 8 cells Pi lost a trial on
count one no-verdict each.

| pair | Δ (pts) | 95 % CI (task bootstrap) | hierarchical CI | permutation p | McNemar p (2°) | discordant (> / <) | reading |
|---|---|---|---|---|---|---|---|
| moca − opencode | -4.0 | -12.7 … +4.5 | -15.6 … +7.9 | 0.389 | 1.000 | 2 / 2 | undetermined (underpowered) |
| moca − pi | +0.7 | -11.4 … +13.3 | -13.1 … +15.4 | 0.913 | 1.000 | 2 / 2 | undetermined (underpowered) |
| moca − hermes | +0.6 | -9.2 … +10.8 | -11.2 … +12.1 | 0.929 | 1.000 | 2 / 1 | undetermined (underpowered) |
| opencode − pi | +4.8 | -4.2 … +15.7 | -8.0 … +18.1 | 0.401 | 1.000 | 1 / 1 | undetermined (underpowered) |
| opencode − hermes | +4.6 | -3.1 … +13.2 | -6.8 … +16.2 | 0.296 | 1.000 | 2 / 1 | undetermined (underpowered) |
| pi − hermes | -0.1 | -11.1 … +10.6 | -13.1 … +12.6 | 0.989 | 1.000 | 2 / 1 | undetermined (underpowered) |

**Final correctness verdict at the pre-registered power: no pair separates.** Every
task-bootstrap CI includes 0, every paired sign-flip permutation p is far above 0.10, and
no 95 % CI lies inside ±5 pts either. Point estimates put OpenCode ahead of moca by +4.0
pts (CI −12.7…+4.5; OpenCode − moca = +4.0 pts) and within +4.8/+4.6 of Pi/Hermes, but
none of these is a distinguishable difference at this power. Pre-registered reading:
**undetermined — no difference detected at this power**, not a tie and not a ranking.

For audit, the **base leg alone (k=3, before any top-up)** read: moca 58.3 %
(45.2–72.6), OpenCode 69.0 % (59.5–78.6), Pi 64.3 % (50.0–78.6), Hermes 56.0 %
(41.7–71.4). At k=3 one pair passed the verdict-v2 bar — `opencode − hermes` +13.1 pts
(CI +2.4…+23.8, permutation p 0.045) — and `moca − opencode` was −10.7 pts (CI
−21.4…+0.0, permutation p 0.094). After the top-up neither survives: the pooled numbers
above are the final full-v3 result. The same 12-cell priority budget concentrated on the
ambiguous cells also shows how much of the full-v2 "discriminating" spread was small-k
noise: cells like `db-wal-recovery` (moca 8/10 vs opencode 3/10 at k=10) remain real
gaps, while many others converged.

## Speed (agent phase, final pooled)

![Speed by arm](charts/full-v3-speed.svg)

| arm | median agent time | mean | p90 | agent-minutes per solved task |
|---|---|---:|---:|---:|
| **moca** | 2.3 min | 5.3 min | 15.0 min | 8.2 min |
| **opencode** | 2.6 min | 4.7 min | 12.1 min | 6.8 min |
| **pi** | 2.0 min | 3.8 min | 10.9 min | 6.0 min |
| **hermes** | 2.8 min | 6.6 min | 15.4 min | 10.6 min |

| pair | median-time ratio | 95 % CI (task bootstrap) | reading |
|---|---|---|---|
| opencode ÷ moca | 0.89× | 0.68–1.14 | undetermined (underpowered) |
| pi ÷ moca | 0.80× | 0.61–1.03 | undetermined (underpowered) |
| hermes ÷ moca | 1.19× | 0.93–1.51 | undetermined (underpowered) |
| pi ÷ opencode | 0.89× | 0.77–0.98 | undetermined (underpowered) |
| hermes ÷ opencode | 1.33× | 0.96–1.78 | undetermined (underpowered) |
| hermes ÷ pi | 1.49× | 1.07–2.05 | worse |

Secondary axis only: Hermes is slower than Pi (1.49×); the other median-time pairs are
undetermined. Timings are sequential single-host measurements, not a controlled
concurrency benchmark.

## Tokens and cost (final pooled)

![Tokens per solved task](charts/full-v3-tokens.svg)

| arm | input tokens (incl. cache) | fresh in (cache %) | output tokens | tokens per solved task | output per solved | cost | $ / solved |
|---|---:|---:|---:|---:|---:|---:|---:|
| **moca** | 165.98 M | 7.85 M (95.3 %) | 5.09 M | 1.58 M | 47 k | $4.7038 | $0.0436 |
| **opencode** | 156.81 M | 6.36 M (95.9 %) | 1.05 M | 1.36 M | 9 k | ~$2.0355 est. | ~$0.0175 est. |
| **pi** | 92.63 M | 5.28 M (94.3 %) | 3.24 M | 959 k | 32 k | $2.9952 | $0.0300 |
| **hermes** | 126.86 M | 5.05 M (96.0 %) | 2.95 M | 1.25 M | 28 k | ~$2.8944 est. | ~$0.0278 est. |

| pair | tokens ratio (all tokens) | 95 % CI | output ratio | reading |
|---|---|---|---|---|
| opencode ÷ moca | 0.92× | 0.63–1.53 | 0.21× [0.15, 0.29] | better |
| pi ÷ moca | 0.56× | 0.37–1.01 | 0.64× [0.45, 0.89] | better |
| hermes ÷ moca | 0.76× | 0.57–1.18 | 0.58× [0.43, 0.79] | better |
| pi ÷ opencode | 0.61× | 0.43–0.90 | 3.08× [2.34, 3.88] | better |
| hermes ÷ opencode | 0.82× | 0.66–1.03 | 2.81× [2.23, 3.53] | worse |
| hermes ÷ pi | 1.35× | 0.99–1.80 | 0.91× [0.74, 1.08] | undetermined (underpowered) |

Cost is harness-reported for moca and Pi; OpenCode here reports an est. cost
(`~$… est.`, Harbor's own estimate) and Hermes `~$… est.` via the adapter's model price —
displayed, not scored. Token totals include timeouts as recorded (a floor for those
trials); secondary axes only.

## Caveats and deviations

- **One model, one endpoint, one host** — `opencode-go/deepseek-v4.1-flash` at
  `N_CONCURRENT=2`; the top-up raised the selected 12 cells to k=10 but the remaining 16
  stayed at k=3, so score CIs still span roughly ±10–12 pts. The base leg was interleaved
  across arms (per prereg); the top-up ran one job per arm in sequence.
- **Pi's 10 no-verdict trials** (9 npm-registry install failures + 1 verifier timeout) and
  OpenCode's 1 (`VerifierTimeoutError`) leave their cells' denominators per the
  pre-registered unit rule; the npm failure is an environment flake, not an agent
  result, and it hit 9 of pi's 12 top-up cells once each. `AgentTimeoutError` /
  `NonZeroAgentExitCodeError` trials that did get a verifier verdict stay in the
  denominator as recorded.
- **One aborted launch** (recorded): the first launch of the base leg
  (`cab-full-s1of4-full-v3-moca-20261228-013016-1911740`) rendered without the shard
  parent task-list sha because `TASK_FILE` was unset and recorded empty pin knobs; it was
  aborted after ~2 minutes, the partial job removed, and the round relaunched at 01:32:16
  with the explicit env (pins, `TASK_FILE`, `N_ATTEMPTS`, `N_CONCURRENT`, `WEB_POLICY`).
  The 2 cancelled trials are not in any result.
- **Declared parity residuals** stand as registered: system prompts/loops, native skill
  catalogs, cap semantics and native extras differ by product and are not claimed equal.
  Web is no longer a residual (moca v0.9.8 + `WEB_POLICY=disabled` on all four arms).
- **Final reading is "no difference detected at this power"** — not a tie, not a ranking.
  All six pairwise correctness comparisons are undetermined under the pre-registered
  CI-excludes-0 AND permutation-p<0.10 rule.

## Reproduce

```bash
# base leg — interleaved 4 shards × 4 arms (explicit pins so the manifests record them)
MOCA_VERSION=v0.9.8 OPENCODE_VERSION=2.6.7 PI_VERSION=1.11.0 HERMES_VERSION=v1.1.0 \
MOCA_MAX_STEPS=250 MOCA_MODE=yolo ZEN_MODEL=opencode-go/deepseek-v4.1-flash \
ZEN_EFFORT=low WEB_POLICY=disabled N_ATTEMPTS=3 N_CONCURRENT=2 \
TASK_FILE=docs/tb2-full-v3.txt JOB_LABEL=full-v3 INTERLEAVE_ARMS=1 \
AGENTS=moca,opencode,pi,hermes ./scripts/sharded_run.sh full 4 -y --max-retries 1 \
  --agent-setup-timeout-multiplier 3 --verifier-timeout-multiplier 2

# top-up selection from the 16 base jobs (priority budget, cap 12)
python3 scripts/topup_cells.py \
  $(ls -d results/jobs/cab-full-s?of4-full-v3-* | xargs -n1 basename) \
  --target-k 10 --max-cells 12 --out docs/topup-full-v3.txt

# top-up leg — 7 extra attempts, one job per arm
for arm in hermes moca opencode pi; do
  TASK_FILE=docs/topup-full-v3.txt N_ATTEMPTS=7 N_CONCURRENT=2 AGENTS=$arm \
  JOB_LABEL=${arm}-topup MOCA_VERSION=v0.9.8 OPENCODE_VERSION=2.6.7 PI_VERSION=1.11.0 \
  HERMES_VERSION=v1.1.0 MOCA_MAX_STEPS=250 MOCA_MODE=yolo \
  ZEN_MODEL=opencode-go/deepseek-v4.1-flash ZEN_EFFORT=low WEB_POLICY=disabled \
  ./scripts/bench.sh run full -y --max-retries 1 \
    --agent-setup-timeout-multiplier 3 --verifier-timeout-multiplier 2
done

# final pooled comparison (base shards 1–4 + top-up job per arm)
python3 scripts/compare_arms.py \
  "moca=$(ls -d results/jobs/cab-full-s?of4-full-v3-moca-* | xargs -n1 basename | paste -sd+)+$(ls -d results/jobs/cab-full-moca-topup-* | xargs -n1 basename)" \
  "opencode=$(ls -d results/jobs/cab-full-s?of4-full-v3-opencode-* | xargs -n1 basename | paste -sd+)+$(ls -d results/jobs/cab-full-opencode-topup-* | xargs -n1 basename)" \
  "pi=$(ls -d results/jobs/cab-full-s?of4-full-v3-pi-* | xargs -n1 basename | paste -sd+)+$(ls -d results/jobs/cab-full-pi-topup-* | xargs -n1 basename)" \
  "hermes=$(ls -d results/jobs/cab-full-s?of4-full-v3-hermes-* | xargs -n1 basename | paste -sd+)+$(ls -d results/jobs/cab-full-hermes-topup-* | xargs -n1 basename)"

python3 scripts/audit_contamination.py \
  $(ls -d results/jobs/cab-full-s?of4-full-v3-* results/jobs/cab-full-*-topup-2026122[89]* | xargs -n1 basename)
```
