# archive

Superseded material, kept for provenance. Nothing here is active tooling, a
current result, or a source for the published site — treat it as history.
Archived during the cleanup that added the Hermes arm and the GitHub Pages
site (`site/`); the current layout is described in the top-level `README.md`
and `AGENTS.md`.

## What is here, and why

**`docs/`** — the Claude Code era and the earlier measurement rounds:

| file(s) | why archived |
|---|---|
| `moca-bench-report.md`, `agents-bench-report.md` | the two tracking reports from before the site; covered moca vs Claude Code / OpenCode / Pi on the 12-task subset. Claude Code is no longer an arm and the old rounds are pre-2026-12-17 |
| `bench-2026-10-11-*`, `bench-2026-10-16-*` | one-off write-ups from the first four-agent sweeps |
| `bench-latest.md` | generated snapshot of the 2026-10-25 / 10-26 subset jobs |
| `prereg-2026-10-30-truncation.md`, `prereg-2026-10-31-ranking.md`, `prereg-2026-11-21-v0.8.3-release-check.md` | pre-registrations of rounds that are history (the v0.8.3 round was never completed) |
| `tb2-subset-12.txt` | the saturated 12-task set, superseded by `tb2-subset-24.txt` / `tb2-comparison-27.txt` |
| `tb2-screen.txt`, `tb2-screen-batch-1.txt`, `tb2-screen2.txt`, `tb2-core-set.md` | the screening corpus and its reasoning; `make screen` is gone |
| `tb2-cell-retest-truncation.txt`, `tb2-noisebar.txt`, `ranking-cells.txt` | per-round task lists of finished studies |
| `determinism.md` | findings of the endpoint noise probe |
| `task-defects.md`, `host-limits.json` | the 2026-10 audit write-up and the host-limits registry. The classification still resolves host-limited cells through `host-limits.json` (`bench_report.py` defaults to this path) |
| `charts/` | the four SVGs of the 2026-12-17 codemode round (its tables live in `docs/bench-2026-12-17-codemode-comparison.md`; the live numbers are on the site) |

**`scripts/`** — one-off probes, archived with the docs they produced:

- `determinism_probe.py` — asked the zen endpoint whether sampling noise is removable (`determinism.md`)
- `codemode_check.py` — one-off mechanism audit of the 2026-12-17 moca sessions

**`results/`** (gitignored, host-only) — everything moved out of `results/jobs`
to keep only the current round there:

- `results/archive/jobs/` — every job before the 2026-12-17 round, the moca
  Ollama arm of that round (`cab-subset-moca-ollama-*`, `cab-smoke-smoke-ollama-*`),
  every audit / repair / local-audit job
- `results/archive/audit/` — the audit job store and logs (the `.job` markers
  `make runlist` reads; `bench_report.py load_job` falls back to
  `results/archive/jobs` so the archived jobs still resolve)
- `results/archive/manifests/`, `results/archive/effective/`, `results/archive/logs/`,
  `results/archive/arms/` — their manifests, rendered configs, run logs and the
  hand-driven arm scripts/logs of the 2026-12-17 round

## Policy

- A cell's or an arm's result in `docs/task-side.json` or here is **not** a
  current number: never quote an archived run as the bench's latest result.
- The Ollama moca runs are excluded from the comparison by policy; the site
  builder also refuses any job whose model is `ollama/*` or whose dataset is a
  local path, so re-adding one to `results/jobs` cannot leak onto a page.
- If a genuinely needed piece of tooling ended up here, move it back rather
  than referencing `archive/` from active scripts.
