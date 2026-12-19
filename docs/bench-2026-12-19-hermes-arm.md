# Hermes Agent arm — Terminal-Bench 2.0, 2026-12-19 (extension of the 2026-12-17 comparison)

**Not pre-registered.** After the 2026-12-17 round closed, Hermes Agent v1.0.7 was added on request as a
fourth comparison arm on the *same* frozen task list, model and attempts (27 cells × 3, k = 3). This
note is descriptive, not a confirmatory test: the pre-registered readings of
[`bench-2026-12-17-codemode-comparison.md`](bench-2026-12-17-codemode-comparison.md) stand as written.
Every number below is re-derived from `results/jobs/cab-subset-hermes-20261219-121608-260489` and the
five-arm pooling by `scripts/compare_arms.py` (bootstrap seed 20261217).

| field | value |
|---|---|
| job | `cab-subset-hermes-20261219-121608-260489` |
| agent / model | Hermes Agent v1.0.7 (`agents/hermes.py`), `opencode-go/deepseek-v4.1-flash` |
| task set | [`docs/tb2-comparison-27.txt`](tb2-comparison-27.txt), 27 cells × 3 attempts, sha `7afa8e…` (same as 2026-12-17) |
| window | 2026-12-19 12:16 → 17:14 EET (4 h 58 m), Harbor 0.25.0, repo `b01fd8e` (clean) |
| trials | 81 — **0 exceptions, 0 no-verdict** |

## Correctness

| arm | solved trials | trial rate (95 % Wilson) | score = mean of cell rates (95 % task-bootstrap CI) | exceptions | partial credit |
|---|---|---|---|---|---|
| moca-off v0.9.2 | 61/75 | 81.3 % (71–89) | 81.3 % (66.7–93.3) | AgentTimeoutError ×2 | 90.5 % |
| moca-on v0.9.2 | 64/75 | 85.3 % (76–92) | 85.3 % (70.7–96.0) | AgentTimeoutError ×3 | 91.8 % |
| opencode 2.5.1 | 77/90 | 85.6 % (77–91) | 84.0 % (73.3–93.3) | AgentSetupTimeoutError ×15, AgentTimeoutError ×2, ApiRateLimitError ×1, NonZeroAgentExitCodeError ×3, VerifierTimeoutError ×3 | 92.5 % |
| pi 1.10.0 | 59/75 | 78.7 % (68–86) | 78.7 % (64.0–92.0) | AgentTimeoutError ×2 | 90.1 % |
| **hermes v1.0.7** | **65/75** | **86.7 % (77–93)** | **86.7 % (73.3–97.3)** | **—** | **93.8 %** |

Scoreable cells: 25 (task-side cells `configure-git-webserver` and `filter-js-from-html` excluded).
Hermes scored 65 of 75 scoreable attempts and 67 of 81 including the two excluded cells.

| pair | Δ (pts) | 95 % CI (task bootstrap) | discordant (> / <) | McNemar p | reading |
|---|---|---|---|---|---|
| moca-off − hermes | −5.3 | −16.0 … +2.7 | 0 / 2 | 0.500 | no difference detected at this power |
| moca-on − hermes | −1.3 | −12.0 … +5.3 | 1 / 1 | 1.000 | no difference detected at this power |
| opencode − hermes | −2.7 | −16.3 … +9.7 | 2 / 3 | 1.000 | no difference detected at this power |
| pi − hermes | −8.0 | −20.0 … +4.0 | 1 / 3 | 0.625 | no difference detected at this power |

At k = 3 on 25 cells the four deepseek arms remain one instrument: every pairwise CI includes 0 and no
McNemar test clears p < 0.10. Hermes's point estimate is the highest of the field (86.7 %), 5.3 pts over
moca-off; the interval and flip counts describe a 6-point gap as noise at this power, not a ranking.

## Speed and tokens

| arm | median agent time | mean | p90 | agent-minutes per solved task |
|---|---|---|---|---|
| moca-off | 1.7 min | 3.0 min | 9.2 min | 3.7 min |
| moca-on | 1.8 min | 3.3 min | 7.7 min | 3.8 min |
| opencode | 1.8 min | 3.0 min | 7.2 min | 3.6 min |
| pi | 1.6 min | 3.1 min | 8.5 min | 3.9 min |
| **hermes** | **1.8 min** | **3.0 min** | **6.9 min** | **3.5 min** |

| pair | median-time ratio | 95 % CI (task bootstrap) | reading |
|---|---|---|---|
| hermes ÷ moca-off | 0.87× | 0.70–1.11 | no difference detected at this power |
| hermes ÷ moca-on | 0.80× | 0.64–1.00 | difference (Hermes faster) |
| hermes ÷ opencode | 0.84× | 0.57–1.31 | no difference detected at this power |
| hermes ÷ pi | 0.87× | 0.57–1.39 | no difference detected at this power |

| arm | input tokens (incl. cache) | of which cache | output tokens | tokens / solved | output / solved | $ / solved |
|---|---|---|---|---|---|---|
| **hermes** | 25.76 M | 23.60 M | 782 k | 408 k | 12 k | — (cost not reported) |

| pair | tokens ratio (all tokens) | 95 % CI | output ratio | reading |
|---|---|---|---|---|
| hermes ÷ moca-off | 1.16× | 0.82–1.73 | 0.86× [0.61, 1.21] | no difference detected at this power |
| hermes ÷ moca-on | 0.98× | 0.63–1.60 | 0.76× [0.54, 1.04] | no difference detected at this power |
| hermes ÷ opencode | 1.04× | 0.76–1.36 | 2.81× [2.11, 3.58] | difference (output) |
| hermes ÷ pi | 1.44× | 0.87–2.27 | 0.93× [0.75, 1.15] | no difference detected at this power |

Hermes, like OpenCode, reports no cost (`cost_usd = 0` on every trial), so `$ / solved` stays "—".

## Cells and caveats

- **Where Hermes differs:** alone in solving `gcode-to-text` 3/3 (every other arm ≤ 1/3); 2/3 on
  `large-scale-text-editing` and `custom-memory-heap-crash`; misses `dna-assembly` 0/3, `dna-insert`
  0/3 and `pytorch-model-cli` 1/3. Its two task-side cells (not scored) were
  `configure-git-webserver` 2/3 and `filter-js-from-html` 0/3.
- **Clean run:** no exception and no no-verdict trial — all 75 scoreable attempts received a verifier
  verdict (the only arm of the five in that state).
- **Same limits as the 2026-12-17 round:** one model, one endpoint, one host, `N_CONCURRENT = 2`;
  k = 3 on 25 cells cannot resolve differences below ~20 pts; the repeat noise floor measured on the
  24-task set was ~13.5 % of cells. No confirmatory claim is made here.
- **Cost:** the run's API spend was not available from Hermes; the earlier three zen arms were
  $3.08 harness-reported for the whole 2026-12-17 round.

## Reproduce

```bash
TASK_FILE=docs/tb2-comparison-27.txt N_ATTEMPTS=3 N_CONCURRENT=2 AGENTS=hermes JOB_LABEL=hermes \
  ./scripts/bench.sh run subset -y --max-retries 1

python3 scripts/compare_arms.py \
  moca-off=cab-subset-moca-off-20261217-015401-210288 \
  moca-on=cab-subset-moca-on-20261217-050228-535386 \
  opencode=cab-subset-opencode-20261217-114735-1267077+cab-subset-opencode-topup-20261217-183328-2346460 \
  pi=cab-subset-pi-20261217-080549-861454 \
  hermes=cab-subset-hermes-20261219-121608-260489
```

The Summary, Overall and Runs pages of the site (and `site/runs/cab-subset-hermes-20261219-121608-260489.html`)
render this arm from the job store.
