# moca on Terminal-Bench 2.0 — every run, cross-version

The moca side of this benchmark: one fixed task set, one model, one protocol, every
release measured on it. The numbers are re-derived from `results/jobs/` with
`scripts/bench_report.py`; the job ids are quoted so any figure can be checked without
trusting this prose. The cross-agent comparison lives in
[`agents-bench-report.md`](agents-bench-report.md); the one-off forensic write-ups that
produced the diagnoses below are [`bench-2026-10-11-…`](bench-2026-10-11-moca-claude-code-pi.md)
and [`bench-2026-10-16-…`](bench-2026-10-16-moca-claude-code-pi-opencode.md).

> **Pin vs measurement.** `MOCA_VERSION` is **v0.9.2** (released 2026-12-15) and its measured round is
> the pre-registered five-arm **codemode comparison of 2026-12-17** ([`bench-2026-12-17-codemode-comparison.md`](bench-2026-12-17-codemode-comparison.md)):
> on the 25 scoreable cells of `docs/tb2-comparison-27.txt` at k = 3, moca v0.9.2 solves **81.3 %** with
> `codemode` off and **85.3 %** with it on (+4.0 pts, CI −1.3…+9.4, McNemar p = 0.50 — no difference
> detected), at 374 k / 424 k tokens per solved task. Pi 1.10.0 (78.7 %) and OpenCode 2.5.1 (84.0 %) on
> the same model are inside the same noise; moca on a local `qwen4:35b-a3b` (52.0 %, 5.35× slower) is a
> measured step down. The 12-task subset has **not** been re-run since v0.7.10 — its newest number is
> **11/12 on 2026-10-25** (`…20261025-014057-1313816`), and that round also changed the model and the
> step budget, so read it as a baseline: the earlier glm rows at 100 steps are history, not the other arm
> of a controlled comparison.

## Protocol

| | |
|---|---|
| Harness | Harbor **0.25.0** (pinned and enforced from 2026-10-26; all earlier rows ran 0.24.0). The upgrade changed `ModelConnectionSpec`'s API, not the trial schema — `result.json`, `verifier_result.rewards.reward` and the ATIF/moca transcripts are unchanged |
| Dataset | `terminal-bench@2.0`, the fixed 12-task subset in [`docs/tb2-subset-12.txt`](tb2-subset-12.txt) — 2 easy / 9 medium / 1 hard-medium across 6 categories. The run history and matrix below stay on that subset for continuity; 24-task rounds ([`docs/tb2-subset-24.txt`](tb2-subset-24.txt)) are recorded in their own section |
| Model | `opencode-go/deepseek-v4.1-flash` (zen key, `OPENCODE_API_KEY`) for the two v0.7.10 rows of 10-25; **every earlier row ran `glm-5.3-flash`**, which was the default until then. The 10-25 glm leg⁴ is the controlled cross-check at the same release and budget, and the 10-18 cell slice used deepseek as its second leg. |
| moca | `--mode yolo`, `context.maxSteps = 250` for the v0.7.10 rows and both one-variable legs of 10-25 (**100 for every row before those**; moca's own default is 40), 1 attempt per task, `--max-retries 1`, `N_CONCURRENT=2` |
| Scoring | the task's own verifier; PASS = reward ≥ 1, FAIL = 0.0, `?` = the verifier produced **no verdict** (an exception), which is never folded into FAIL. From 2026-10-30 a cell is quoted as `k/n` with a Wilson interval and only from ≥3 attempts — `bench_report.py matrix` refuses a single-draw job, and `docs/cell-stability.json` records which cells can rank anything |

Reproduce one round:

```bash
AGENTS=moca MOCA_VERSION=<v> MOCA_MAX_STEPS=250 \
  TASK_NAMES="$(tr '\n' ',' < docs/tb2-subset-12.txt | sed 's/,$//')" \
  ./scripts/bench.sh run subset --max-retries 1 -y
```

Two rules this report follows, learned the hard way:

- **A single-attempt round is a smoke test, not a release verdict.** 12 tasks at one attempt
  swings 6–10/12 with nothing changed in the agent; every claimed delta is paired with a
  cell run (`N_ATTEMPTS=3`) before it becomes a fix target.
- **A token total is a floor when a trial timed out.** `AgentTimeoutError` kills the agent
  before it writes its session, so that trial reports 0 tokens.

## Run history — the 12-task subset

| moca | date | job | pass | spend | input tokens | $/solved | tok/solved | slowest | exceptions |
|---|---|---|---|---|---|---|---|---|---|
| v0.3.0-beta | 10-11 | `…20261011-134651` | **10/12** | $0.1886 | 2.52 M | $0.0189 | 252 K | 8.2 min | 3 × exit 3 |
| v0.5.1-beta | 10-16 | `…20261016-004433` | 6/12 | $0.3082 | 7.63 M | $0.0514 | 1.27 M | 6.1 min | 1 × exit 3 |
| v0.6.0 | 10-17 | `…20261017-011858` | 7/12 | $0.3059 | 6.69 M | $0.0437 | 956 K | 16.7 min | 2 × exit 3 |
| v0.6.1 | 10-17 | `…20261017-140708` | **10/12** | $0.1818 | 4.15 M | **$0.0182** | **415 K** | 16.6 min | — |
| v0.6.2 | 10-17 | `…20261017-191809` | 8/12 | $0.1634 | 2.94 M¹ | $0.0204 | 368 K¹ | 20.1 min | 1 × agent timeout, 1 × verifier timeout |
| v0.6.3 | 10-17 | `…20261017-230714` | 7/12 | $0.2830 | 5.94 M | $0.0404 | 848 K | 12.7 min | 1 × exit 3 |
| v0.6.4 | 10-18 | `…20261018-124841` | **10/12** | $0.2604 | 6.07 M | $0.0260 | 607 K | 6.5 min | 1 × exit 3 |
| v0.7.4 | 10-22 | `…20261022-143907-1093976` | 8/12 | $0.4194 | 7.34 M | $0.0524 | 918 K | 19.8 min | 2 × exit 3 |
| v0.7.10² | 10-25 | `…20261025-014057-1313816` | **11/12** | $0.2142 | 8.42 M | $0.0195 | 770 K | 7.9 min | — |
| v0.7.10³ | 10-25 | `…20261025-100949-2263993` | **11/12** | $0.1826 | 8.54 M | **$0.0166** | 780 K | 8.8 min | — |
| v0.7.10⁴ | 10-25 | `…20261025-144052-3000856` | 9/12 | $0.4287 | 9.05 M | $0.0476 | 1.01 M | 10.1 min | 1 × a-timeout, 1 × v-timeout |
| v0.7.4⁵ | 10-25 | `…20261025-154917-3107095` | 7/12 | $0.2039 | 3.87 M | $0.0291 | 0.55 M | 10.7 min | — |

¹ Understated: `cobol-modernization` was killed by the 900 s agent cap before moca wrote its
session, so that trial reports 0 tokens. Treat v0.6.2's figures as a floor.

² **v0.7.10 is a new baseline, not a delta.** Three knobs moved at once: release (v0.7.4 →
v0.7.10), model (`glm-5.3-flash` → `deepseek-v4.1-flash`) and step budget (100 → 250).
The +3 cells cannot be attributed to any one of them; the cell runs below test the cells
that moved.
³ **Repeat of the same round, same settings, 2026-10-25 10:09** — run to test whether
the 11/12 holds. It does: same cell lost (`filter-js`), same pass everywhere else, and the
cheapest round on record. Details in the reproducibility paragraph below.
⁴ **The glm leg, 2026-10-25 14:40** — moca only, v0.7.10 at 250 steps, `glm-5.3-flash`
instead of deepseek: the arm that separates the model from the release and the budget.
`cobol-modernization` hit the 900 s agent cap after 169 turns (its token total is therefore
a floor); `filter-js` produced no verdict again. See the attribution section.
⁵ **The budget leg, 2026-10-25 15:49** — v0.7.4 at 250 steps, still glm: the last arm of the
decomposition (budget alone, release and model held fixed). See the attribution section.

**v0.6.5 was not benched** — docs-only by construction (no agent-loop change), so it carries
no row. That makes the current pin (v0.7.10) a **six-release jump** from the last
measurement — measured in the 10-25 round, which also changed model and budget.

## Per-task matrix

| task | v0.3.0 | v0.5.1 | v0.6.0 | v0.6.1 | v0.6.2 | v0.6.3 | v0.6.4 | v0.7.4 | v0.7.10² |
|---|---|---|---|---|---|---|---|---|---|
| build-cython-ext | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| cobol-modernization | ✅ | ❌ | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ | ✅ |
| custom-memory-heap-crash | ❌ | ❌ | ✅ | ✅ | ✅ | ❌ | ✅ | ❌ | ✅ |
| db-wal-recovery | ✅ | ❌ | ❌ | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ |
| extract-elf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| filter-js-from-html | ❌ | ❌ | ❌ | ❌ | ⏱ | ❌ | ❌ | ❌ | ❌ |
| fix-git | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |
| kv-store-grpc | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| log-summary-date-ranges | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| mailman | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| multi-source-data-merger | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| nginx-request-logging | ✅ | ✅ | ❌ | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ |

✅ pass · ❌ fail · ⏱ no verdict (the verifier itself raised — never folded into fail). Column
order is release order. The 10-25 glm leg is deliberately not a column — same release, a
different serving model; its cells live in the attribution section. A timeout that still produced a score is a ❌ here and is named in the
run-history exceptions column.

Eight tasks are effectively settled: `extract-elf`, `kv-store-grpc` and
`multi-source-data-merger` have never failed; `fix-git` failed once in eight rounds (a
model error, 6/6 in the cell run); `log-summary` and `nginx` each flip on formatting or
task-side fragility rather than capability. The four contested cells are the ones every
round's score is made of: `custom-memory`, `db-wal`, `cobol` and `mailman` — plus the
task-side `filter-js`.

## What moved, release by release

- **v0.3.0-beta → v0.5.1-beta (10 → 6): the endpoint-drift regression.** Lost cobol, db-wal,
  log-summary and mailman at **3× the tokens** (2.52 M → 7.63 M) and 1.6× the spend. Two of
  the four losses were *false success claims* (db-wal, cobol): the agent asserted recovery it
  had never verified. The root cause of the token jump was the zen endpoint: the flash
  serving variants became thinking-only and rejected the old effort maps (`reasoning_effort:
  medium|none` → HTTP 400 `[1210]`), which killed some trials mid-run.
- **v0.5.1 → v0.6.0 (6 → 7): the hardening pass.** Effort maps re-verified against the
  thinking-only variants, three working-style rules (time-boxed orientation, falsifiable
  verification, no fabricated data) and a progress nudge after 12 tool batches without a file
  write. Gained cobol, custom-memory and log-summary; lost build-cython and nginx. Tokens
  fell 12% and the fabrication stopped — db-wal's loss became an *honest* one.
- **v0.6.0 → v0.6.1 (7 → 10): the four rules plus the stateful-file guard.** The guard is the
  clearest win in this history: the shell tool refuses a `sqlite3` open that would consume an
  unparseable `-wal`/`-journal` sidecar until the run has copied it, and the refusal names the
  `cp` commands. db-wal converted on the wire (`refused: sqlite3 main.db would consume
  main.db-wal …`), build-cython and nginx converted with it, no regressions, at 62% of
  v0.6.0's tokens. Still the efficiency champion: $0.0182/solved, 415 K tok/solved.
- **v0.6.1 → v0.6.2 (10 → 8): history-correctness releases cannot move TB2.** The plan
  envelope, elision and thinking binding changed; the two behavioural changes were a
  working-style rule and an action nudge, and neither converted a cell (the nudge never
  fired — no run answered without acting). cobol hit the 900 s agent cap and the verifier
  scored the incomplete work 0.0; nginx lost a regex coin flip, filter-js degraded into a
  verifier timeout (no verdict at all).
- **v0.6.2 → v0.6.3 (8 → 7): rules written against round 4's cells did not shift them.**
  mailman set `open` again (28 mentions) and capped; cobol no longer timed out but the
  verifier disagreed with a port the agent believed byte-identical; and two cells that had
  never failed — fix-git (merge resolved by dropping one side) and custom-memory (release
  build) — failed on plain model errors.
- **v0.6.3 → v0.6.4 (7 → 10): the delivery rule.** "When a flow hands off to another service,
  the handoff is part of the task" is the one rule that moved mailman: 3/6 → **6/6** on the
  cell slice (both models), with every winner doing the Postfix/LMTP delivery work and
  verifying the mail landed in `/var/mail/<user>`. The remaining reds were diagnosed
  exceptions: filter-js (task-side) and mailman in the *round* (a step-budget truncation).
- **v0.6.4 → v0.7.4 (10 → 8): no regression attributable to the release.** v0.7.4 is 22
  commits on (v0.7.0 self-managed project skills — opt-in and off in this protocol; then
  config check/sample, permission-rule specificity, shell confinement, stream hardening).
  Both losses were diagnosed rather than assumed: `db-wal` is **variance** (cell run 3/3 at
  7–14 requests, cheaper than the round's failing attempt at 37) and `custom-memory` is a
  **search-space** failure (cell run 2/3 at 150; the flail arm consumed the entire raised
  budget — 151 requests, 6.20 M tokens, $0.3009, 17.2 min — and still ended at 5/6). The
  round's efficiency split both ways: cobol 922 K → 106 K tokens (52 → 14 requests) and
  build-cython 818 K → 481 K, while the two capped cells carried the $0.0524/solved.

## Cell diagnostics — the variance control

Every contested cell gets a dedicated job (`N_ATTEMPTS=3`) before a fix is written. Two
models are used where the question is "is this the model or the agent?".

| date | moca | cells × attempts × models | result | job(s) | spend |
|---|---|---|---|---|---|
| 10-18 | v0.6.3 | 4 × 3 × 2 | fix-git **6/6**, custom-memory **5/6**, cobol **5/6**, mailman **3/6** | `…004739` (glm $0.575), `…014310` (dsv4 $0.304) | $0.879 |
| 10-18 | v0.6.4 | 4 × 3 × 2 | fix-git 5/6, custom-memory **6/6**, cobol 5/6, mailman **6/6** | `…112017` (glm $0.230), `…114408` (dsv4 $0.479) | $0.710 |
| 10-18 | v0.6.4 | mailman × 3 × 2 @ `maxSteps=150` | **3/6** — no better than 6/6 at 100 | `…140553` (glm $0.316), `…141549` (dsv4 $0.160) | $0.476 |
| 10-22 | v0.7.4 | db-wal × 3 | **3/3** at 7–14 requests, $0.0176 | `…155632-1217193` | $0.018 |
| 10-22 | v0.7.4 | custom-memory × 3 @ 150 | **2/3** — passes at 16 and 36 requests; the third burned all 151 | `…155652-1219888` | $0.337 |
| 10-25 | v0.7.10 | mailman, custom-memory, cobol, filter-js × 3 @ 250 | **mailman 3/3**, **custom-memory 3/3**, **cobol 3/3**; filter-js **0/3 scored** (2 × verifier timeout, 1 fail) | `…033114-1747413` | $0.370 |
| 10-25 | v0.7.10 | the 24-set's five losses + `log-summary` canary × 3 @ 250 | **configure-git 0/3**, **dna-assembly 0/3**, **large-scale 1/3**, **sanitize-git 1/3**, **overfull-hbox 3/3**; canary 3/3 | `…221348-209862` | $0.263 |
| 10-25 | v0.7.4 | build-cython, extract-elf, log-summary, custom-memory × 3 @ 250, glm | **extract-elf 3/3**, **log-summary 3/3**, build-cython **2/3**, custom-memory **2/3** (one attempt burned 246 turns / 12.8 M tokens / $0.4348 and still passed) | `…165250-3205787` | $0.821 |
| 10-30 | v0.7.12 | the 8 cells that flipped between sweeps × 3, three zen agents (noise bar) | **moca 11/24** — 3 pairs split at k=3 (`dna-insert` 1/3, `large-scale-text-editing` 2/3, `sanitize-git-repo` 2/3) | `…180311-1319333` | $1.957 (all three agents) |

What the cell runs settled, and the rules that came out of them:

- **mailman is a ~50–70 % model-behaviour cell, not a lost cell.** It was 3/6 at v0.6.3,
  6/6 at v0.6.4 with the delivery rule, then capped again at v0.7.4 (`open` ×184,
  `confirm` ×188 — the task text's "set `SubscriptionPolicy.open`" wins the argument even
  when the stated behaviour needs the confirmation flow). Winners do the delivery work
  regardless of the policy they set; losers skip the MTA.
- **The step budget is not the lever.** Raising `maxSteps` 100 → 150 converted nothing and
  enabled a 5.2 M-token (mailman) and a 6.20 M-token (custom-memory) burn. Keep 100: the
  fast arm never approaches it, and the slow arm's problem is what it searches, not how long
  it may search.
- **A cap hit is a symptom.** `custom-memory` at 101 requests in the v0.7.4 round looked like
  truncation; at 150 it failed the same way with its own closing line "I have not reached a
  working fix yet". The facet/allocation angle is never found — a strategy gap, not a budget.
- **Model choice changes the tail.** deepseek-v4.1-flash was the steadier leg on the same
  slice (3/3 on three cells where glm was 2/3). A second serving family is a free validity
  check on any single-cell claim.
- **A cell run is cheap.** The 2026-10-22 slice cost $0.354, 89 % of it the one capped flail.

- **A one-attempt cell claim is worth nothing until it repeats.** Leg D (v0.7.4 at 250 with glm)
  scored 7/12 and lost `extract-elf` and `log-summary-date-ranges`, which read as "the budget lets
  glm wander into cells that passed at 100". Re-running D's four cells at D's exact settings:
  **10/12**, with `extract-elf` 3/3 in 9–10 turns and `log-summary` 3/3 in 3–6. D was a bad draw;
  the claim was written into this report and is now retracted.
- **What the budget does buy is tail cost.** One `custom-memory` attempt at 250 steps spent
  **246 turns, 12.8 M tokens and $0.4348** — 63× the cheap attempt — and still passed. Extra room
  does not make glm more accurate; it makes a non-stopping model more expensive.

- **The three moved cells are reproducible at the new settings, 3/3 each.** mailman (0-for-5
  in rounds), custom-memory (2/3 at 150, failed at 100) and cobol (a 900 s cap loss at v0.6.3)
  all pass three times out of three on v0.7.10 at 250 steps with deepseek. That retires the
  old claims — "mailman has not passed in a round since v0.3.0" and "the step budget is not
  the lever" are both false at these settings — without saying which of the three knobs did
  it.
- **`filter-js` is now unpassable *and* unstable.** Three attempts: two `VerifierTimeoutError`
  (no verdict) and one clean fail on `test_clean_html_unchanged`, the byte-exact assertion.
  Seventeen attempts across four agents and two models have produced zero passes. It is a
  task-side cell, and a flaky one; the scoreboard should not carry it in the denominator.

### The instrument's floor — 8 flapping cells, three attempts each (2026-10-30, `cab-subset-20261030-180311-1319333`)

The two 23-cell sweeps moved 6, 4 and 5 cells per zen agent on byte-identical binaries, which is why this
report refuses to rank agents on one attempt. This run measures why: the eight cells whose verdicts moved
for any zen agent (`docs/tb2-noisebar.txt`), three agents, three attempts, 72 trials, 4 h 49 m, $1.9574.
The cross-agent reading is in [`agents-bench-report.md`](agents-bench-report.md); the moca column, on the
current pin:

| cell | moca, k=3 | between the two sweeps moca went |
|---|---|---|
| `dna-assembly` | 0/3 | fail → pass |
| `dna-insert` | **1/3** | pass → fail |
| `extract-elf` | 3/3 | unchanged |
| `gcode-to-text` | 0/3 | fail → pass |
| `large-scale-text-editing` | **2/3** | pass → fail |
| `overfull-hbox` | 3/3 | pass → fail |
| `sanitize-git-repo` | **2/3** | fail → pass |
| `configure-git-webserver` | 0/3 | unchanged |

Three of the six cells moca flipped on are split at three attempts (`dna-insert`, `large-scale-text-editing`,
`sanitize-git-repo`): for those, "moca passes this cell" was always a coin flip with a verdict attached. The
other three are unanimous here — `overfull-hbox` 3/3, `dna-assembly` and `gcode-to-text` 0/3 — so their
movement is drift rather than sampling noise, and at 0/3 a cell's rate is only bounded at ≤63 %, which is
exactly why a unanimous k=3 is not a "never passes" verdict either.

The arithmetic is worth stating: from moca's own measured rates on these eight cells, two independent
one-attempt runs are expected to disagree on **1.3** cells. The sweep-level movement (6 of 23) is the same
phenomenon at three times the cell count. Nothing about moca's releases is required to explain it.

moca's 11/24 here against OpenCode's 16/24 and Pi's 13/24 is **descriptive only** — eight cells cannot rank
three agents, and moca is the one column not like-for-like in this job: it ran v0.7.12 (the pin) while the
flips were recorded at v0.7.11, and the only thing separating those releases is the truncated-turn path
(measured separately above). OpenCode and Pi ran the identical binaries both times, so they carry the
like-for-like comparison. Exceptions were counted apart from failures as always: moca 2 × `AgentTimeoutError`,
OpenCode 7 × `NonZeroAgentExitCodeError` with **5 of them scoring 1.0**.

## Ranking attempt — 2026-10-31, three arms on the v0.7.12 pin

The first run built to answer whether the bench can order the three zen agents at all, pre-registered in
[`prereg-2026-10-31-ranking.md`](prereg-2026-10-31-ranking.md) before the first trial.

**Registry cells (arm A, 54 trials across three agents, $1.80).** moca **11/18 = 61 %** [39 %, 80 %] — the
same point estimate as OpenCode (11/18) and four points above Pi (9/18), with every interval overlapping.

| cell | moca | opencode | pi |
|---|---|---|---|
| db-wal-recovery | 3/3 | 2/3 | 3/3 |
| dna-assembly | 1/3 | 1/3 | 0/3 |
| dna-insert | 1/3 | 2/3 | 1/3 |
| gcode-to-text | 1/3 | 2/3 | 2/3 |
| large-scale-text-editing | **3/3** | 1/3 | 1/3 |
| sanitize-git-repo | 2/3 | 3/3 | 2/3 |

The one cell where moca looks ahead is `large-scale-text-editing` (3/3 against 1/3 and 1/3) — and 3/3 with
n = 3 has a Wilson floor of 44 %, so it is a lead, not a result. The pre-registered verdict is **unresolved**.

**The 0/3 columns were the release, not the agent.** Earlier attempts on this pin's predecessors put moca at
0/3 on `gcode-to-text` and 0/3 on `dna-assembly`, and that was written up as a capability gap. On v0.7.12 the
same cells are 1/3 and 1/3 — level with the others. Nothing in the v0.7.12 changelog targets either task; the
honest reading is that three attempts cannot distinguish 0 % from 33 %, and the earlier story should never
have been told at n = 3.

**Repaired cells (arm B, local-only).** On the two cells whose upstream verifiers were broken,
`configure-git-webserver` and `build-cython-ext`, moca scored **6/6** where the upstream verifier had never
passed for any agent. On the five authored cells it scored **13/15 = 87 %** against OpenCode's 15/15 and Pi's
14/15 — the cell set saturates, which is a statement about the tasks, not about moca.

## What the harness does not measure

- **Task-side cells.** `filter-js-from-html` has 0 passes in 17 attempts across four agents
  and two models (2026-10-25: 2 no-verdict, 1 fail). Its prose demands byte preservation while the hidden test compares against
  `str(BeautifulSoup(original, "html.parser"))` with whitespace stripped — parser
  re-serialisation, the opposite. Verification also downloads attack vectors from GitHub and
  adjudicates them in chromium + selenium, so it is flaky by construction. `nginx`'s
  `limit_req_zone` must land in `/etc/nginx/nginx.conf` and its status field must be
  whitespace-delimited — a formatting coin flip. Read both as task-side, not agent quality.
- **n = 12 at one attempt.** Per-agent 95 % CIs are ±20 points. v0.7.4's 8/12 is 39–86 %;
  v0.6.1's 10/12 is 55–95 %. Those intervals overlap, which is the whole argument for the
  cell runs above.
- **Token floors.** Timeouts report 0 tokens (v0.6.2). Never headline a timeout-heavy round
  as the cheaper one.

## Attribution — what the legs support, and what they do not

The 10-25 round moved three things at once (release v0.7.4 → v0.7.10, model `glm` → `deepseek`,
budget 100 → 250). Two one-variable legs split the hop into three, and the first reading of them
was wrong — the cell run caught it:

| leg | release | model | steps | score | $/solved |
|---|---|---|---|---|---|
| **A** 10-22 (`…20261022-143907-1093976`, pruned) | v0.7.4 | glm | 100 | 8/12 | $0.0524 |
| **D** 10-25 (`…20261025-154917-3107095`) | v0.7.4 | glm | 250 | 7/12 | $0.0291 |
| **C** 10-25 (`…20261025-144052-3000856`) | v0.7.10 | glm | 250 | 9/12 | $0.0476 |
| **B** 10-25 (both deepseek runs) | v0.7.10 | deepseek | 250 | 11/12 | $0.0166–0.0195 |

**The retraction.** Leg D lost `extract-elf` and `log-summary-date-ranges`, so the obvious story
was "250 steps let glm wander into cells that passed at 100". Re-running D's four cells at D's
exact settings, three attempts each:

| cell | leg D (1 attempt) | 3 attempts at D's settings |
|---|---|---|
| `extract-elf` | ❌ | **3/3** (9–10 turns) |
| `log-summary-date-ranges` | ❌ | **3/3** (3–6 turns) |
| `build-cython-ext` | ❌ | **2/3** |
| `custom-memory-heap-crash` | ✅ | **2/3** |

Ten of twelve, two of them on cells that finish in single-digit turns. D's 7/12 was a low draw.
The per-knob split that this section carried for one round — "budget −1, release +2, model +2" —
is **withdrawn**: at one attempt per leg, a leg moves ±2–3 cells on a twelve-cell set, and both of
D's "regressions" dissolved the moment they were repeated. The arithmetic (8 → 7 → 9 → 11)
still adds up; it just does not mean what it looked like.

**What the legs do support:**

- **The model's economics are the one unambiguous result.** deepseek holds 11/12 twice with an
  identical cell pattern at $0.0166–$0.0195/solved; glm sits at 9/12 and $0.0476, and its losses
  in these legs include cells a competent run finishes in single-digit turns. If the release and
  budget explain any of the gain, the model still explains the cheapness and the steadiness.
- **The budget's visible effect is on the tail, not the mean.** The 3× cell run's worst attempt
  took **246 turns, 12.8 M tokens and $0.4348** for one pass at `custom-memory` — 63× the cheap
  attempt. Extra room is not accuracy for a model that keeps working; it is invoice.
- **The endpoint is solid even though the middle is soft.** 8/12 at v0.7.4/glm/100 versus 11/12
  at v0.7.10/deepseek/250, measured twice at the second endpoint and identical both times.

**What it would take to split the knobs for real:** three attempts per leg — 2 legs × 36 trials,
≈ $1.6 and ~4 h at glm prices — and the legs must hold the third knob fixed. Until someone spends
that, this report carries the total and the model's economics, and credits the budget with
nothing.

## Screening sweep — 2026-10-25, the tasks this bench had never run (moca only)

**Why this exists.** After the hold study the 12-task subset is spent as an *instrument*:
moca passes 11/11 of the passable cells, so the only possible future score is the one it
already has. Repetition cannot show an improvement, and no release can be credited with one.
So the next measurement was not more of the same — it was the opposite: run tasks moca has
never seen and collect the failures. 30 of the 77 never-run terminal-bench 2.0 tasks, three
batches of ten, moca alone at 1 attempt (`docs/tb2-screen.txt`, `make screen BATCH=N`).

| batch | tasks | pass | cost | runtime | job |
|---|---|---|---|---|---|
| 1 | 10 | 8/10 | $0.0689 | 8 m 57 s | `…20261025-134524-2830293` |
| 2 | 10 | 8/10 | $0.1725 | 19 m 42 s | `…20261025-135510-2864359` |
| 3 | 10 | 9/10 | $0.1851 | 23 m 32 s | `…20261025-141521-2919547` |
| **total** | **30** | **25/30** | **$0.4265** | **52 m** | 12.91 M input tokens |

Screening is cheap — **$0.014 per task**, against $0.019 per *solved* task on the subset —
which is the real reason to do it before any more 24-task sweeps: 30 unknown cells cost less
than a single Claude Code leg.

**The five failures, and what each one is:**

| task | turns | tools | in tokens | cost | what failed |
|---|---|---|---|---|---|
| `gcode-to-text` | 60 | 61 | 4.15 M | $0.0951 | OCR read `flag{go0d3_4_ch4LLenGiNg}`; expected `flag{gc0d3_iz_ch4LLenGiNg}` — two glyph confusions (o/c, 4/iz), converged on across renderings |
| `overfull-hbox` | 30 | 39 | 718 K | $0.0188 | replaced `unknown` → `odd`, which is not in `synonyms.txt`; the test only permits synonyms. The PDF compiled clean with zero overfull hboxes |
| `dna-insert` | 25 | 25 | 306 K | $0.0124 | primer Tm delta **5.27 °C** against a ≤ 5 °C requirement — a numeric near-miss, not a wrong approach |
| `configure-git-webserver` | 15 | 18 | 224 K | $0.0113 | verifier got **HTTP 404**; moca built git + nginx + post-receive and closed with "Configured and verified end to end" without ever requesting the URL |
| `large-scale-text-editing` | 10 | 9 | 54 K | $0.0031 | macro script produced byte-identical output (it verified with `cmp`) but ends `wq`; the task says **"Exit: `:wq` or `:x`"** |

**Taxonomy — five failures, four of them process and one capability:**

1. **Literal-requirement miss** (`large-scale-text-editing`): every functional test passes,
   the script does its job, and one required token is one character short.
2. **Constraint violation** (`overfull-hbox`, `dna-insert`): the visible objective is met and
   a stated limit is broken — a words allowlist, a 5 °C tolerance.
3. **Verification theatre** (`configure-git-webserver`): a success claim in the final message
   with no request behind it. The only one of the five that is also a *reporting* failure.
4. **Capability** (`gcode-to-text`): rasterise-then-OCR cannot resolve those glyphs; nothing
   procedural would have saved it, and it burned 4.15 M tokens proving that.

**A side finding that closes an old question:** `break-filter-js-from-html` **passes** (9
turns, $0.0054). The filter-js family is not broken — `filter-js-from-html`'s byte-exact
`test_clean_html_unchanged` is. Keep dropping that one cell; stop describing it as a family.

**What it changes.** The comparison set becomes `docs/tb2-subset-24.txt`: the fixed 12
(unchanged, for continuity) plus the five failures and seven passes that only came out with
grinding (`dna-assembly` 45 turns/$0.082, `sanitize-git-repo` 943 K tokens, `crack-7z-hash`,
`password-recovery`, `circuit-fibsqrt`, `git-multibranch`, `break-filter-js-from-html`).
Expected moca score there is ~18–20/24 — headroom a fix can actually move, which the 12-task
set no longer has.

## 24-task set — three sweeps (2026-10-25: 18/24, 2026-10-26: 19/24, 2026-10-28: 18/23)

The screening sweep produced an instrument with headroom: `docs/tb2-subset-24.txt` is the fixed
12 plus the five screening failures and seven cells that only passed by grinding. It has now been
run twice with all four agents, identical pins and one attempt per cell per run —
`cab-subset-20261025-174057-3299781` (4 h 07 m) and `cab-subset-20261026-134414-1158148` (4 h 37 m),
$1.54 and $1.53 zen cash plus $10.54 / $10.31 Claude-equivalent:

| agent | run 1 | run 2 | pooled |
|---|---|---|---|
| **Claude Code** 2.1.310 | 21/24 | **23/24** | **44/48** |
| Pi 1.4.0 | 20/24 | 20/24 | 40/48 |
| OpenCode 2.1.4 | 20/24 | 19/24 | 39/48 |
| **moca** v0.7.10 | 18/24 | 19/24 | **37/48** |

**The ordering reproduced; the cells did not.** moca is last in both runs and Claude first in
both, but **13 of 96 cells changed verdict between two identical runs (13.5 %)** — the 12-task
hold study flipped 3/48 (6 %), so the harder cells are twice as unstable. On the original twelve
moca is 11/12 in both runs; the twelve added cells are where everything moves (moca 7/12 then
8/12).

### Third sweep, the v0.7.11 pin — 2026-10-28 (`cab-subset-20261028-154055-3278028`)

Same file, all four agents, one attempt per cell, 4 h 39 m, **$14.84** ($13.27 of it Claude). One
difference: the run guard drops `build-cython-ext` as a broken task, so this sweep is **23 cells, 92
trials**, and every total below is out of 23 — not comparable to the 24-cell fractions above except
through the per-cell matrix.

| agent | solved | cost | $/solved | tok/solved | median agent run | median trial | exceptions |
|---|---|---|---|---|---|---|---|
| Claude Code 2.1.310 | **20/23** | $13.2693 | $0.6635 | 1.22 M | 227 s | 328 s | 1 timeout, 1 exit 1 |
| **moca v0.7.11** | 18/23 | $0.5335 | **$0.0296** | 1.23 M | 155 s | 205 s | 2 timeouts |
| OpenCode 2.1.4 | 18/23 | $0.5847 | $0.0325 | 1.45 M | 219 s | 320 s | 3 × exit 1 |
| Pi 1.4.0 | 18/23 | $0.4532 | **$0.0252** | **0.83 M** | **147 s** | 207 s | — |

**Nothing separates the three zen agents, and that is now measurable rather than asserted.** Against
the 2026-10-26 sweep, restricted to the same 23 cells, the verdict changed on **6 cells for moca, 4 for
OpenCode, 5 for Pi and 2 for Claude** — and three of those four agents ran **the same binaries both
times**. moca's six flips cancel out (18/23 → 18/23: gained `dna-insert`,
`large-scale-text-editing`, `overfull-hbox`; lost `dna-assembly`, `gcode-to-text`,
`sanitize-git-repo`), which is the point: a 1–3 cell gap between the zen three is smaller than the
run-to-run swing of a single agent on a fixed pin.

Claude is the only gap that survives it — 2 cells up on moca in this run, 5 up on run 2's 23-cell
slice — at **25× the cost per solve** ($0.6635 against $0.0296) and 1.5× the wall clock. That is the
honest shape of the field: Claude buys a couple of grindy cells with money, and the three zen agents
are one instrument, not three ranks.

Cost of the whole round: $14.84 for 92 trials, of which the three zen agents are $1.57.

### What moca actually loses, over every sample

| cell | moca's samples | pass rate | verdict |
|---|---|---|---|
| `configure-git-webserver` | screen, run 1, run 2, 3× cell run | **0/6** | **structural — the only stable defect** |
| `large-scale-text-editing` | screen, run 1, run 2, 3× cell run | 1/6 | near-structural (`wq` vs `:wq`) |
| `overfull-hbox` | screen, run 1, run 2, 3× cell run | 3/7 | coin flip — the 3× run passed 3/3 |
| `sanitize-git-repo` | screen, run 1, run 2, 3× cell run | 3/6 | coin flip |
| `dna-assembly` | screen, run 1, run 2, 3× cell run | 2/6 | coin flip **for all four agents** |
| `dna-insert` | screen, run 1, run 2 | 1/3 | coin flip |
| `filter-js-from-html` | every run of the bench | never passed | task-side, byte-exact test |

Two of this section's earlier readings are **withdrawn**:

- **`dna-assembly` is not a moca capability gap.** moca passed it in run 2 while Pi failed it; over
  the samples OpenCode is 0/2, Pi 1/2, Claude 1/2, moca 2/6. It is a hard cell for everybody.
- **`overfull-hbox` is not a constraint-compliance defect.** It passes 3/3 in a cell run and 3/7
  overall — the screening and run-1 failures were variance, and so was the "literal-constraint
  defect class" built on it and `large-scale`.

### What is left, measured — and the cell that was not moca's fault

**`configure-git-webserver` (0/6) is a task-side defect, not a moca defect.** The investigation
went into the transcripts and the task's own verifier, and moca's behaviour is the *correct* one:

- `tests/verify.sh` installs `expect`, clones `git@localhost:/git/server`, pushes, then curls
  `http://localhost:8080/hello.html` and greps its own output for `TEST PASSED`. Only the last
  step is asserted (`test_outputs.py` checks `"TEST PASSED" in result.stdout`); the clone and the
  push are never asserted, and `expect` timeouts are silently ignored.
- So the cell passes if **`hello.html` is sitting in `/var/www/html` for any reason** — including
  the agent's own end-to-end test.
- **Claude Code's run-2 pass had no `sshd` installed at all** (only `openssh-client`), so its clone
  could not have worked: it passed because its test artifact was still in the docroot.
- **Pi's run-2 pass is genuine** — it created `git` with password `password` via `chpasswd`,
  matching the reference solution.
- **moca** built the bare repo, a `post-receive` hook, nginx on 8080 and sshd, ran the full
  pipeline end to end (403 before the push, 200 after), then **restored a pristine repository and
  docroot** — and the verifier curled the cell it had just cleaned away: `HTTP 404`.
- The task text says "I'll setup login with the server to work, you don't have to worry about
  that", while the verifier requires exactly a `git` account with the undisclosed password
  `password`. The requirement is unguessable, and the fallback check rewards leaving litter.

**Verdict: the cell measures tidiness, not capability.** It joins `filter-js-from-html` on the
task-side list, and moca is not credited with a defect for failing it — nor is Claude credited with
a pass for gaming it. Every other cell in moca's loss column is a coin flip.

**`large-scale-text-editing` (1/6) is the only candidate left — and it is real, but narrow.**
Its verifier is honest: it walks every line of `/app/apply_macros.vim` against the allowed
command list, runs it headless, generates `expected.csv` *after* the run (so the agent cannot
copy the answer) and compares SHA-256. The instruction enumerates the allowed commands, and the
exit line must be `:wq` or `:x`.

moca's five failing scripts all end with a bare `wq`; the one that passed ends with `:wq`. Claude
Code's passes end in `:x`, OpenCode's in `:wq`. In a `vim -S` script `wq` and `:wq` are the same
Ex command, so this is not a Vim skill gap — it is **literal compliance with an enumerated
syntax list**, and the verifier rejects the form the spec did not list. That is a legitimate (if
pedantic) instruction-following test, not a task-side defect, and it is the only reproducible
moca behaviour the 24-task set has left: **1/6, one missing colon.**

**Partial credit says the gap is composition, not capability.** Run 2 scored moca at 82.6 %
binary but **95.0 % by test** (76 of 80 tests passed) — the same cells, one assertion short each.
Claude Code is 97.6 %, OpenCode 93.9 %, Pi 92.7 %: a 4.9-point spread on credit against 16.6 on
binary. That is the strongest evidence yet that moca's remaining losses are mostly "stopped one
test early" rather than "cannot do the task".

**The audit found no moca defect either** — of the 8 unsolvable cells, none was ever a moca
loss in a round; of the 3 host-limited ones, none was run here at all. **Net: the 24-task set currently contains no reproducible moca defect.** moca's 37/48 sits 2–3
cells behind Pi (40/48) and OpenCode (39/48) and 7 behind Claude Code (44/48), with overlapping
confidence intervals at 48 trials, and at least one of Claude's cells is a gamed pass. The ranking
reproduced in direction, not in precision — and pointing a release at it needs a sharper
instrument, not a code change.

## Task audit — 89 cells, 2026-10-26/27 (zero tokens)

Before planning anything at scale, the cells themselves were audited: Harbor's `oracle` runs each
reference solution (must pass), `nop` does nothing (must fail). 89 cells, 15 jobs, no model tokens.

| verdict | cells |
|---|---|
| healthy (oracle P, nop F) | **78** |
| task-side defect | **8** |
| host-limited (this machine) | **3** |
| vacuous / both-broken / no verdict | 0 |

**Eight cells cannot be solved as shipped** — none of them is a moca finding, and each was
re-verified at two attempts before being called a defect: `build-cython-ext` (verifier clones
pyknotid from GitHub and asserts the upstream suite — oracle 0/3, while all four agents passed the
same cell 8/8 a day earlier), `build-pmars` (pins `dpkg-dev=1.22.21`, no longer in the repos),
`make-doom-for-mips` (calls `clang`, absent), `mcmc-sampling-stan` / `rstan-to-pystan` (R package
never installed), `protein-assembly` and `tune-mjcf` (no output produced), `train-fasttext`
(asserts `accuracy > 0.62`; the reference measures **0.619725** — passes or fails on training
noise).

**Three cells are unmeasurable on this host, not broken:** this machine is a QEMU guest with a
generic vCPU and no `/dev/kvm`, so `mteb-leaderboard` dies with `Illegal instruction` and both
`qemu-*` cells need hardware virtualization. Its twin `mteb-retrieve` is healthy here, so the
failure is per-image.

Consequences, stated plainly: the ceiling of a "full 89" run **on this machine** is 86 cells, and
8 of them say nothing about the agent that fails them — the honest comparison set is **78**. And
because `build-cython-ext` rotted from "all agents pass" to "oracle fails" **inside one day**,
the audit is now a gate to re-run before every round, not a one-off. Full evidence:
`docs/task-defects.md`.

## Codemode comparison — 2026-12-17, v0.9.2: `codemode` off vs on (27 cells, k = 3, pre-registered)

The first round on the v0.8.x–v0.9.x line, and the first to measure moca's experimental
`codemode` surface on Terminal-Bench. Pre-registered in
[`prereg-2026-12-17-codemode-comparison.md`](prereg-2026-12-17-codemode-comparison.md); full tables,
four SVG charts and the per-cell notes in
[`bench-2026-12-17-codemode-comparison.md`](bench-2026-12-17-codemode-comparison.md). Same task set
(`docs/tb2-comparison-27.txt`, 27 cells × 3 attempts), same model
(`opencode-go/deepseek-v4.1-flash`), same Harbor 0.25.0.

| arm | job (all 2026-12-17) | solved trials | score (95 % task-bootstrap CI) | median agent time | tokens / solved | $ / solved |
|---|---|---|---|---|---|---|
| v0.9.2, codemode off | `cab-subset-moca-off-20261217-015401-210288` (81) | 61/75 | 81.3 % (66.7–93.3) | 1.7 min | 374 k | $0.0145 |
| v0.9.2, codemode on | `cab-subset-moca-on-20261217-050228-535386` (81) | 64/75 | 85.3 % (70.7–96.0) | 1.8 min | 424 k | $0.0155 |
| v0.9.2, `qwen4:35b-a3b` (off) | `cab-subset-moca-ollama-20261217-012606-136960` (81) | 39/75 | 52.0 % (36.0–68.0) | 15.0 min | 510 k | — |

**Codemode is not a measurable win or loss at this power.** moca-on − moca-off = **+4.0 pts**
(task-bootstrap 95 % CI −1.3…+9.4; 2 cells flip to "on", 0 to "off"; exact McNemar p = 0.50) — the
pre-registered rule needs CI ≠ 0 and p < 0.10 at 5+ majority flips. The flips: `large-scale-text-editing`
and `pytorch-model-cli` go 1/3 → 2/3 to on, `dna-assembly` goes 1/3 → 0/3 to off; a 1/3 ↔ 2/3 move
is one attempt. Speed: on ÷ off 1.08× (CI 0.95–1.31). Tokens: 1.19× on (CI 0.95–1.42 — under the registered 20 % bar and
the CI covers 1); output tokens alone 1.13× (CI 1.04–1.28 — excludes 1, under
the bar; moca's own campaign measured 1.25× for small tasks). The pre-registered guess that the saving
would concentrate in `large-scale-text-editing`-style cells did not hold per trial: 1.39 M vs 1.26 M
tokens on that cell (1.10×); its per-solved drop (1.26 M → 0.69 M) is 2/3 vs 1/3 solved.

**Codemode mechanism, audited not assumed** (`scripts/codemode_check.py`, all 243 sessions):
moca-on — 81/81 system prompts carry the codemode description, 81/81 trials made ≥1 `codemode` call
(1 159 calls, plus 7 `web`); moca-off and moca-ollama — 81/81 tool-list prompt, 0 codemode calls; all
sessions `mocaVersion v0.9.2`. The v0.9.2 codemode surface is `codemode` + a direct `web` tool.

**The local-model arm is the round's only correctness difference.** `qwen4:35b-a3b` behind the same
harness: 52.0 %, 26.7–33.3 pts behind every moca/deepseek arm (McNemar p = 0.039 against off, 0.004
against on); 5.35× slower median agent time (CI 3.62–8.01); 39 of 75 scored attempts ended at the
task's agent timeout (counted as failures — the verifier still runs); 0/3 on `circuit-fibsqrt`,
`custom-memory-heap-crash`, `mailman` and `password-recovery`, all 3/3 for the deepseek arms. Zero
dollars, and the price is the wall clock and the score.

**Notes.** Exceptions: moca-off 2 × `AgentTimeoutError`, moca-on 3 ×, ollama 39 × `AgentTimeoutError`
+ 1 × exit-code. No arm had a no-verdict trial (all exceptions still received a verifier verdict).
The round ran beside the four-arm comparison (Pi 1.10.0 78.7 %, OpenCode 2.5.1 84.0 % on the same 25
cells, no pair separable from moca) — see the agents report. Spend: harness-reported $1.0173 (off) +
$1.0812 (on) whole-job; the ollama arm is free (LAN server).

## Summary — where the current pin stands, against every earlier release

**The pin is v0.9.2 and its measured round is the 27-cell codemode comparison of 2026-12-17 above**
(81.3 % with codemode off, 85.3 % with it on, 25 scoreable cells at k = 3; level with Pi 1.10.0 and
OpenCode 2.5.1 on the same model). The opening of this Summary is the v0.7.12 measurement, the last
release-explicit round before the v0.8.x–v0.9.x line; the 12-task numbers below are still v0.7.10's.
v0.7.12 (2026-10-30) raises the per-turn output ceiling on the retry after a truncated turn — `min(model limit, context.reserveTokens) ×
2^attempt`, capped at the model's own limit — and allows three rescues per run, reset by any tool call.
Measured at k=10 on the cell that motivated it, against both earlier releases on the same cell:

| release | `regex-chess`, k=10 | runs ended by a truncation | median trial | cost/10 trials |
|---|---|---|---|---|
| v0.7.10 | 2/10 | 8/10 | 5 m | $0.3544 |
| v0.7.11 | 2/10 | 8/10 (9 trials truncated, one rescued) | 7 m | $0.3382 |
| **v0.7.12** | **10/10** (p = 0.0007) | **0/10** (p = 0.0007) | **32 m** | $1.0703 |

The mechanism is now measured end to end: truncation still occurs (6/10 trials), it just never ends a run —
eleven rescues, zero bound hits, one trial truncating six times across a single run and still solving. The
price is named in the same breath: **32 minutes and $0.107 per attempt against 5 minutes and $0.035**, the
same model finally allowed to finish, one trial running so long it hit the task's 3600 s agent cap after the
work was done. Nothing else has been re-measured on this pin — the 23-cell four-agent sweep below is
v0.7.11's (18/23) and the 12-task numbers are v0.7.10's (11/12), both unchanged by a release whose only
behaviour change is the truncated-turn path.

**Accuracy.** **11/12** on the 12-task subset, the best any release has scored there: one cell
above the previous top (v0.6.1 and v0.6.4, 10/12) and three above the last measured round
(v0.7.4, 8/12). The only loss is `filter-js-from-html`, which no agent and no model has ever
passed, so on the eleven passable cells moca is **11/11**. That is a *ceiling*, not a win: on the
24-task set the same build is 18/24 and 19/24, behind every competitor — see below.

The number is real, and it is **not attributable**. Three knobs moved together: release
(v0.7.4 → v0.7.10, six releases), model (`glm-5.3-flash` → `deepseek-v4.1-flash`) and step
budget (100 → 250). The one-variable legs were run and then **retracted**: at one attempt each
they move ±2–3 cells on twelve, so no per-knob split survives. What stands is the endpoint
(8/12 → 11/12, the 11/12 measured twice), the model's economics, and the budget's tail cost —
details in the attribution section, which states what a real split would cost.

**The 12-task subset is spent as an instrument; the 24-task set is the live one.** Two identical
runs put moca at 18 and 19 of 24 — last in both, 2–3 cells behind Pi and OpenCode and 7 behind
Claude Code, still 22× cheaper per solved task. The cell-level picture is much narrower than the
score suggests: the one cell moca has never passed (`configure-git-webserver`, 0/6) turned out to
be a **task-side defect** — its verifier accepts a leftover `hello.html`, and moca failed it for
cleaning up after a successful end-to-end test. The only candidate left is
`large-scale-text-editing` (1/6). Four separate cell-level claims in this
report's history turned out to be noise or a verifier artefact (the budget's regressions, the
literal-constraint class, `dna-assembly` as a capability gap, `configure-git-webserver` as a
defect) — every one was caught before a fix was written, which is the standard this report now
holds itself to. **No moca code change is currently justified by the 24-task data.** The two changes since came from the 21-cell screen, not from this set: v0.7.11's truncation retry moved neither cell at k=10, and v0.7.12's raised ceiling turned `regex-chess` from 2/10 into 10/10.

### What the 21-cell screen adds (2026-10-27 — a screen, not a release round)

A two-agent screen of the 21 audited-healthy cells no agent had ever run
(`cab-subset-20261027-105352-727505`, moca v0.7.10 vs OpenCode v2.1.4, same model, 42 trials) put
moca at **17/21** against OpenCode's 19/21 — and produced the first **actionable moca finding in
several rounds**:

**moca can spend its whole output budget on thinking and end the run without an answer.** On
`regex-chess` (0/4 tests) and `adaptive-rejection-sampler` (0/9) the session shows three assistant
turns of **39 905 / 61 124 / 61 291 characters of thinking with zero text**, moca's own nudge twice
(`Your last reply was empty. Continue the task where you left off…`), then `moca: response
truncated (token limit reached)` → exit 1 (`exitRuntime`; exit 3 is the step-budget code), **43 292 output tokens spent, no file written**. Both
moca losses in this screen are this one mode on this one model. OpenCode, same model on the same
cell, reached **8/9 tests** before its own timeout — so it is a harness-level difference, not model
incapacity, and the cell was never really attempted.

Action for the next release, in order: (1) a bounded output/thinking budget in `config.jsonc`, so a
runaway reasoning turn cannot consume a run; (2) after two empty replies, a constrained "answer now
with a tool call" turn instead of ending the session. The verifier scored both cells 0.0, which is
the correct bench number — the diagnosis is what changes the fix, not the score.

Action taken (shipped in **v0.7.11**, moca PR #73): the diagnosis above named a bounded output budget
as the first lever, and that knob already exists (`min(model.maxOutputTokens, context.reserveTokens)`,
plus per-model overrides) — what was missing was the agent's *reaction*. A turn that stops at `length`
with no tool call now gets its own nudge that forbids deliberating, is retried once at a lowered effort,
and ends the run with the cause named if it happens twice. The per-turn budget is left to the config.

### Truncation: two arms, same stimulus — 2026-10-28 (`…-103325-2855858` v0.7.11, `…-114403-2964679` v0.7.10)

The two cells the screen lost, 3 attempts each, one variable: the release. Same model, same 250-step
budget, same `--mode yolo`, same concurrency, run back to back.

**v0.7.11** — 6 trials, 1 h 02 m, $0.3492, **2/6 solved** (`bench_report.py summary`: $0.1746 per solve,
median trial 916 s):

| cell | attempt | reward | tool calls | truncations | bound hit | output tok | cost | end |
|---|---|---|---|---|---|---|---|---|
| `regex-chess` | `Z7vPsBd` | **1.0** | 69 | 1 | — | 66 539 | $0.0795 | solved |
| `regex-chess` | `xb9NPk8` | **1.0** | 72 | 1 | — | 96 609 | $0.1016 | solved |
| `regex-chess` | `R3MtvTk` | 0.0 | 2 | 2 | **yes** | 32 845 | $0.0206 | `response truncated`, exit 1 |
| `adaptive-rejection-sampler` | `2voauCp` | 0.0 | 68 | 1 | — | 58 807 | $0.0536 | verifier 0 |
| `adaptive-rejection-sampler` | `oT4DnA9` | 0.0 | 27 | 1 | — | 61 231 | $0.0474 | verifier 0 |
| `adaptive-rejection-sampler` | `okYuy5P` | 0.0 | 40 | 1 | — | 47 467 | $0.0465 | 900 s timeout |

**v0.7.10 (control)** — 6 trials, 17 m 52 s, $0.1336, **0/6 solved**, all six `NonZeroAgentExitCodeError`
(`response truncated`, exit 1):

| cell | attempt | reward | tool calls | output tok | cost | end |
|---|---|---|---|---|---|---|
| `regex-chess` | `Tc4aVyd` | 0.0 | 4 | 38 090 | $0.0243 | `response truncated` |
| `regex-chess` | `poQ3tTW` | 0.0 | 2 | 32 848 | $0.0206 | `response truncated` |
| `regex-chess` | `z3csPrN` | 0.0 | 6 | 43 223 | $0.0282 | `response truncated` |
| `adaptive-rejection-sampler` | `2kFcipv` | 0.0 | 3 | 32 984 | $0.0205 | `response truncated` |
| `adaptive-rejection-sampler` | `rb4ANQU` | 0.0 | 4 | 33 033 | $0.0200 | `response truncated` |
| `adaptive-rejection-sampler` | `xVXyHyw` | 0.0 | 4 | 33 044 | $0.0200 | `response truncated` |

| measure | v0.7.10 | v0.7.11 | test |
|---|---|---|---|
| trials that hit at least one truncation | 6/6 | 6/6 | **the stimulus is identical** (Fisher p = 1.00) |
| runs *ended* by a truncation | **6/6** | **1/6** | Fisher p = **0.015** |
| `regex-chess` solves (k=3) | 0/3 | 2/3 | Fisher p = 0.40 — **retracted below**: k=10 gives 2/10 vs 2/10, p = 1.00 |
| `adaptive-rejection-sampler` solves | 0/3 | 0/3 | — |
| median tool calls per trial | 4 | 54 | |
| cost for the six trials | $0.1336 | $0.3492 | the survivor does more work |

What the design buys: **the model truncates exactly as often on both releases (6/6), so the input to the
agent is the same and only its reaction differs.** At v0.7.10 a truncated turn ends the run every time,
2–6 tool calls in; at v0.7.11 it ends the run once in six and the other five continue into 27–72 tool
calls. The mechanism claim — *a truncation is no longer fatal* — is what the release was for, and it is
significant at p = 0.015. The cost of a fatal truncation also fell: the one v0.7.11 trial that hit the
bound spent 2 tool calls and $0.0206, the same as a v0.7.10 death, so the bound is not a new way to burn a
budget.

The reward claim did not survive more attempts. **k=10 on each arm, later the same day**
(`…-135325-3120017` v0.7.11, `…-145731-3210350` v0.7.10): **2/10 against 2/10**, Fisher p = 1.00, eight
exit-1 trials in each arm. Pooled over every attempt on this cell (4/13 against 2/13) the difference is
p = 0.64. The k=3 "one cell moved" reading in the first draft of this section was **noise** — three
attempts per arm cannot resolve a cell whose own run-to-run swing is that wide, which is the same lesson
the 24-task sweeps teach below.

What the k=10 arms do show is *why* the rescue stops short, and it is a better finding than the score. In
the v0.7.11 arm the two truncations arrive **back to back**, 0–4 tool calls apart, and the turn that
truncates is not always deliberation: `write /app/gen_re.py [+404]` (a 404-line file in one turn) and
`python3 -c "import chess,inspect; print(inspect.getsource(…))"` (a whole module dumped to stdout) both
appear at a truncation point. The screen's diagnosis — runaway *thinking* — was half the story; the other
half is runaway *output*, and a lowered effort does nothing for a 400-line write. The bound then ends the
run, because one rescue per run is not enough for a task that legitimately produces several large turns.

That finding went upstream as **v0.7.12** (adeotek/moca#78, released 2026-10-30): the rescue now *raises*
the per-turn ceiling instead of only lowering the effort (`min(model limit, context.reserveTokens) ×
2^attempt`, capped at the model's own limit — 16 384 by default, while `deepseek-v4.1-flash` can emit
384 000), and allows **three rescues per run, reset by any tool call**.

### Third arm — v0.7.12, the ceiling was the constraint (2026-10-30, `cab-subset-20261030-122349-959024`)

Pre-registered before the run in [`prereg-2026-10-30-truncation.md`](prereg-2026-10-30-truncation.md):
survival primary, reward secondary and explicitly undecidable at n=10. Ten attempts, one variable (the
release), $1.0703, 3 h 01 m wall:

| attempt | reward | tool calls | truncations | rescues | bound hit | output tok | cost | duration | end |
|---|---|---|---|---|---|---|---|---|---|
| `uPafmYk` | **1.0** | 50 | — | — | — | 40 562 | $0.0615 | 23 m | solved |
| `FaDEGWn` | **1.0** | 38 | 1 | 1 | — | 75 337 | $0.0655 | 19 m 46 s | solved after a rescue |
| `GgScW3P` | **1.0** | 48 | 1 | 1 | — | 87 157 | $0.0776 | 24 m 34 s | solved after a rescue |
| `puutjZF` | **1.0** | 87 | — | — | — | 112 478 | $0.1014 | 23 m 55 s | solved |
| `YGAcjz8` | **1.0** | 84 | 1 | 1 | — | 105 821 | $0.1025 | 53 m 31 s | solved after a rescue |
| `KJcitHN` | **1.0** | 68 | 1 | 1 | — | 111 513 | $0.1061 | 37 m 33 s | solved after a rescue |
| `H7wqYoo` | **1.0** | 65 | — | — | — | 76 942 | $0.1063 | 31 m 37 s | solved |
| `CD9tpdh` | **1.0** | 87 | 1 | 1 | — | 111 416 | $0.1162 | 32 m 37 s | solved after a rescue |
| `QUFcM23` | **1.0** | 74 | — | — | — | 147 688 | $0.1226 | 36 m 13 s | solved |
| `ta2AG6d` | **1.0** | 73 | 6 | 6 | — | 259 771 | $0.2106 | 65 m 01 s | solved; agent phase hit the 3600 s cap after the work was done |

| measure | v0.7.10 | v0.7.11 | v0.7.12 |
|---|---|---|---|
| `regex-chess` solves, k=10 | 2/10 | 2/10 | **10/10** (Fisher p = **0.0007** vs either arm) |
| trials hitting ≥1 truncation | 8/10 | 9/10 | 6/10 — **the stimulus still occurs** |
| rescues taken | — (none exist) | 9, of which 8 ended the run | 11, **none fatal** |
| runs *ended* by a truncation | 8/10 | 8/10 | **0/10** (p = **0.0007**) |
| output tokens per trial | 32 847–76 477 | 32 850–54 249 | 40 562–259 771 |
| cost for ten trials | $0.3544 | $0.3382 | $1.0703 |
| median trial duration | 5 m | 7 m | **32 m** |

**The mechanism is now measured end to end.** Truncation still happens — six of ten trials hit at least
one — and not one of them ends the run: eleven rescues, zero bound hits. The clearest evidence that the count must reset on progress is
`ta2AG6d`: it truncated six times and still solved, and its log shows `retry 1 of 3 at 32768 output tokens`
**four separate times** — each one after real work had reset the counter — then two escalations to 65 536.
Under v0.7.11's single-rescue rule that run would have died at the first pair.

**What the solve actually costs, stated plainly.** The ten trials took 3 h 01 m of wall
time and $1.07 against 38 m and $0.35 for the dead v0.7.10 arm: the same model now spends 20–65 minutes and up to 260 k
output tokens per attempt instead of dying in five. This is not a free win — it is the difference between
an agent that is cut off mid-thought and one that is allowed to finish, and the new binding constraint is
the task's own 3600 s agent timeout (`ta2AG6d` hit it after completing the work; the verifier still scored
1.0, which is why exceptions and failures are counted separately here).

`adaptive-rejection-sampler` is not part of this arm. It is 0/3 on both earlier releases with 27–68 tool
calls of real work before failing, and OpenCode never passed it either (8/9 tests before its own timeout),
so it stays a both-fail cell on this model — a different problem from this one.

The screen also settles the instrument question: **17 of those 21 cells are saturated** (both agents
pass), so re-scoring them cannot move a ranking. Only 2 discriminate, against the 8 the core-set
plan required — see `docs/tb2-core-set.md`.

### 2026-10-31 — what the pin looks like after the pre-registered run

moca v0.7.12 is **not measurably better or worse than OpenCode v2.1.4 and Pi 1.4.0** on the cells this bench
can rank: 61 % [39–80] against 61 % [39–80] and 50 % [29–71], pre-registered decision rule, k = 3 per cell.
The two verifier-broken cells it never used to pass are now 6/6 under repaired verifiers, and the five
authored cells saturate for all three agents (87–100 %). The next measurement that could move this number is
attempts, not tasks: separating 70 % from 30 % needs ~17 attempts per arm.

## Update procedure

After every run, in the same commit:

```bash
python3 scripts/bench_report.py runs                     # find the new job
python3 scripts/bench_report.py summary <job>            # per-agent cost/token/speed
python3 scripts/bench_report.py matrix <old-job> <new-job>   # re-derive the matrix
```

Add the row to **Run history**, add the column to **Per-task matrix**, write the per-cell
diagnosis under **What moved**, append any cell run to **Cell diagnostics**, then refresh
**Summary** — including the pin-vs-measured note at the top. Never delete an earlier row: this
file is the run history.
