# Decision — drop the authored arm (D13, 2026-12-26)

**Status:** accepted 2026-12-26. Supersedes D11 and D12 (composite overall score, authored
release-gate slot) and the authored-v2 proposal. Frozen instruments that predate this decision
(`docs/tb2-core-v1.txt`, `docs/tb2-core-v2.txt`, `docs/tb2-full-v1.txt`, `docs/tb2-full-v2.txt`,
`docs/authored-v1.txt`) and the historical results stay untouched.

## What changed

The authored Go/.NET arm is removed from the benchmark instrument:

- **Scores are TB2-only.** An arm's score is the mean of its scoreable Terminal-Bench 2.0 cell
  rates (equal weight per cell). There is no overall union, no components column, no
  `authored run missing` state, and no authored section on the site.
- **The release gate is one core slot** (`scripts/regress.py`, schema 3): one `cab-core-*` job or a
  `+`-pooled set. `cab-authored-*` jobs are refused. `docs/moca-baseline.json` is schema 3,
  seeded at k ≥ 6 per core cell; the schema-3 baseline was migrated from the existing schema-2
  seed's k=6 core job (`cab-core-v0.9.5-core2-baseline-20261225-231936-3100343`, moca v0.9.5) with
  zero new trials — TB2 72.6 %, 3 contaminated moca trials recorded as WARN.
- **No authored profile, no authored job kind, no authored Makefile target.** `make release` runs
  the core-v2 job only; `make authored` is gone; `make local-audit` keeps covering `tasks/`.
- **Local-dataset jobs are never benchmark arms.** `build_site.py` skips every job whose dataset
  is a local `path`; `compare_arms.py` refuses one; `topup_cells.py` accepts `full` jobs only.
- **What stays:** the local cells under `tasks/authored/` (five generic tasks, the frozen
  six-cell authored-v1 list, the seven shelved authored-v2 cells) remain oracle-green / nop-red
  audit and regression material, reachable through `LOCAL_TASKS` and `scripts/audit-local.sh`.
  Historical authored jobs stay in `results/archive/` as provenance.
- **Frozen records stay as history, never hand-edited:** `docs/authored-v1.txt`,
  `docs/prereg-authored-v1.md`, `docs/authored-v2.txt` (SHELVED), `docs/prereg-authored-v2.md`
  (SHELVED), `docs/authored-tasks.json`.

## Why

1. **Zero discrimination.** Authored-v1 was 72/72 across all four arms on the 2026-12-24 all-arm
   round; the hardened authored-v2 cells were 3/3 per arm after the screen-#2 verifier fixes
   (screen #1: 156/156; screen #2: 145/156, all 11 failures traced to two verifier defects).
   The authored component was a constant 100 % for every arm.
2. **It distorted the headline.** The D11 union lifted the core-v2 baseline from 72.6 % (TB2) to
   80.8 % overall and compressed every TB2 delta by N/(N+6) (×0.70 on core-v2, ×0.87 on full-v2) —
   an uplift on top of numbers that are explicitly not Terminal-Bench numbers.
3. **It doubled the gate contract for nothing.** D12 required a `cab-authored-*` slot beside
   every core gate (extra trials, a second list sha, authored refusals, site states, schema
   surface, ~120 pinned test assertions). In every release gate so far the authored slot was
   100 % and changed no verdict; the core anchors carry the same regression duty.
4. **TB2-only is the honest, comparable number.** The score now reads directly against published
   Terminal-Bench results, with no hybrid arithmetic between a registry instrument and local cells.

## Scope note

The authored arm is dropped from the scored instrument; the local cells are **not** deleted —
they remain a cheap deterministic regression/difficulty suite for future use (`make local-audit`,
`LOCAL_TASKS`). A future authored instrument, if ever attempted, starts from a new decision and a
new pre-registration; `docs/authored-v2.txt` is shelved and never frozen.
