#!/usr/bin/env python3
"""Adaptive top-up for full rounds: the second leg of a base k=3 comparison job.

A base `full` job decides most cells already; only the cells
where some arm is mixed, where two arms sit on opposite sides of the 0.5 line,
or where a trial produced no verdict get more attempts. This script selects
those cells from the job store and prints the commands for each arm.

Usage
-----
  scripts/topup_cells.py <full-job> [<full-job> ...] [--target-k 10] [--out results/topup-<job>.txt]
      [--jobs-dir results/jobs] [--shards N] [--max-cells N]

`--max-cells N` is the priority-ranked budget mode (pre-registered for full-v3,
docs/prereg-full-v3.md): when more than N cells are eligible, cells with a no-verdict
trial are always kept and the rest are ranked by priority = cross-arm spread +
Σ p(1−p) (cross-arm spread first, variance second), top N taken. Without it every
eligible cell is topped up (the full-v1/full-v2 rule).

Pass one finished base job (a single multi-arm round or one full shard), or several
finished base jobs pooled across arm shards — the rule reads every arm's rate from
the combined rows, as `compare_arms.py` pools them. Writes the selected task names
(one per line, no comments) to --out so the top-up can be run with the same profile:
  TASK_FILE=<out> AGENTS=<arm> N_ATTEMPTS=<target_k - base_k> JOB_LABEL=<arm>-topup \
      ./scripts/bench.sh run <profile> -y --max-retries 1
(`--shards N` prints `./scripts/sharded_run.sh <profile> N` instead, for a top-up
list too large for one job's images). Prints the pooled compare token
`<arm>=<base job(s)>+<topup job(s)>` per arm.

Every job must be finished (a `finished_at` in its manifest.json or top-level
result.json) and share one profile; a running job exits 2 — topping up a moving target
would read half the cells. Task-side cells (`docs/task-side.json`) are never selected.
Deterministic: same jobs, same list, same commands.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import NoReturn

REPO = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader, f"cannot load {path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


br = _load("bench_report", REPO / "scripts" / "bench_report.py")
DEFAULT_JOBS = REPO / "results" / "jobs"


def fail(message: str) -> NoReturn:
    print(f"topup_cells: {message}", file=sys.stderr)
    raise SystemExit(2)


def finished(job_dir: Path) -> bool:
    """A job is finished when its manifest or Harbor's result records finished_at."""
    for name in ("manifest.json", "result.json"):
        path = job_dir / name
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and data.get("finished_at"):
            return True
    return False


def profile_of(name: str) -> str:
    """The bench profile encoded in a Harbor job name (`cab-<profile>[-…]-<stamp>-<pid>`)."""
    parts = name.split("-")
    profile = parts[1] if len(parts) > 1 and parts[0] == "cab" else ""
    if profile == "full":
        return profile
    fail(f"{name!r} is not a full job (profile {profile!r})")


def base_k_of(job_dir: Path) -> int:
    """Attempts per cell of the base job: config.n_attempts, else the modal count in the store."""
    config_path = job_dir / "config.json"
    if config_path.is_file():
        try:
            config = json.loads(config_path.read_text())
            k = int(config.get("n_attempts") or 0)
            if k > 0:
                return k
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            pass
    counts = defaultdict(int)
    for row in br.trial_rows(job_dir):
        counts[row["task"]] += 1
    return max(counts.values()) if counts else 0


def select_from_rows(rows: list[dict], excluded: set[str] | frozenset[str] = frozenset(),
                     max_cells: int | None = None) -> tuple[list[str], list[str]]:
    """Return (selected cells, agents observed), deterministic order.

    `excluded` holds task-side cells: they stay in the store but never enter a
    top-up list (their verifier is broken, so extra attempts buy nothing).
    `max_cells` (full-v3 priority budget): when more cells are eligible than the
    cap, no-verdict cells are always kept and the rest are ranked by
    priority = cross-arm spread + Σ p(1−p) (spread first, variance second).
    """
    stats: dict[tuple[str, str], dict[str, int]] = defaultdict(
        lambda: {"attempts": 0, "solved": 0, "no_verdict": 0}
    )
    agents: set[str] = set()
    tasks: set[str] = set()
    for row in rows:
        task = row.get("task")
        if not task or task in excluded:
            continue
        agent = row.get("agent") or "?"
        tasks.add(task)
        agents.add(agent)
        cell = stats[(task, agent)]
        v = br.verdict(row)
        if v == "?":
            cell["no_verdict"] += 1
        else:
            cell["attempts"] += 1
            cell["solved"] += 1 if v == "P" else 0
    eligible: list[tuple[str, float, bool]] = []
    for task in sorted(tasks):
        arms = [stats[(task, a)] for a in sorted(agents) if (task, a) in stats]
        rates = [a["solved"] / a["attempts"] for a in arms if a["attempts"]]
        mixed = any(0 < r < 1 for r in rates)
        disagree = any((ra >= 0.5) != (rb >= 0.5) for i, ra in enumerate(rates) for rb in rates[i + 1:])
        had_no_verdict = any(a["no_verdict"] > 0 for a in arms)
        if mixed or disagree or had_no_verdict:
            spread = (max(rates) - min(rates)) if rates else 0.0
            var = sum(r * (1 - r) for r in rates)
            eligible.append((task, spread + var, had_no_verdict))
    if max_cells is not None and len(eligible) > max_cells:
        forced = [t for t, _, nv in eligible if nv]
        rest = sorted((e for e in eligible if not e[2]), key=lambda e: (-e[1], e[0]))
        selected = sorted((forced + [t for t, _, _ in rest])[:max_cells])
    else:
        selected = sorted(t for t, _, _ in eligible)
    return selected, sorted(agents)


def load_rows(job_arg: str, jobs_dir: Path) -> tuple[Path, str, list[dict]]:
    path = Path(job_arg)
    if path.is_dir():
        job_dir, name = path, path.name
    else:
        job_dir, name = jobs_dir / job_arg, job_arg
    if not job_dir.is_dir():
        fail(f"no such job: {job_dir}")
    rows = br.trial_rows(job_dir)
    if not rows:
        fail(f"job {name} has no trials")
    return job_dir, name, rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Adaptive top-up selection for a full base job or pooled shards.")
    ap.add_argument("jobs", nargs="+", help="base job name(s) in --jobs-dir (or job directory path(s)); pass all pooled shards/arms")
    ap.add_argument("--target-k", type=int, default=10, help="total attempts per selected cell (default 10)")
    ap.add_argument("--out", help="task-list output path (default results/topup-<job>.txt)")
    ap.add_argument("--jobs-dir", default=str(DEFAULT_JOBS))
    ap.add_argument("--shards", type=int, default=0, help="print sharded_run.sh with N shards instead of a single job")
    ap.add_argument("--max-cells", type=int, default=0,
                    help="priority-ranked budget: cap the top-up list at N cells (no-verdict cells always kept; 0 = no cap)")
    args = ap.parse_args(argv)

    if args.target_k < 1:
        fail("--target-k must be at least 1")
    if args.shards < 0:
        fail("--shards must be at least 0")
    if args.max_cells < 0:
        fail("--max-cells must be at least 0")

    jobs_dir = Path(args.jobs_dir)
    profile = ""
    base_k = 0
    all_rows: list[dict] = []
    job_names: list[str] = []
    agent_jobs: dict[str, list[str]] = defaultdict(list)
    for spec in args.jobs:
        job_dir, name, rows = load_rows(spec, jobs_dir)
        if not finished(job_dir):
            fail(f"job {name} is not finished (no finished_at) — wait for it to end")
        prof = profile_of(name)
        if not profile:
            profile = prof
        elif prof != profile:
            fail(f"jobs mix profiles: {profile} and {prof} ({name})")
        k = base_k_of(job_dir)
        if base_k == 0:
            base_k = k
        elif k and k != base_k:
            fail(f"base k differs across jobs: {base_k} vs {k} ({name})")
        job_names.append(name)
        seen_agents: set[str] = set()
        for row in rows:
            all_rows.append(row)
            seen_agents.add(row.get("agent") or "?")
        for agent in sorted(seen_agents):
            if name not in agent_jobs[agent]:
                agent_jobs[agent].append(name)

    desc = job_names[0] if len(job_names) == 1 else f"{len(job_names)} pooled jobs ({job_names[0]} …)"
    extra = args.target_k - base_k
    if extra < 1:
        print(f"topup_cells: no top-up needed for {desc} (base k={base_k} >= target k={args.target_k})")
        return 0

    excluded = set(br.task_side_tasks(REPO))
    selected, agents = select_from_rows(all_rows, excluded, args.max_cells or None)
    if not selected:
        print(f"topup_cells: no cell selected from {desc} — the base round decided every cell")
        return 0

    if args.out:
        out = Path(args.out)
    elif len(job_names) == 1:
        out = REPO / "results" / f"topup-{job_names[0]}.txt"
    else:
        out = REPO / "results" / f"topup-{job_names[0]}-pooled{len(job_names)}.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(selected) + "\n")

    tasks = {r["task"] for r in all_rows if r.get("task") and r["task"] not in excluded}
    capped = f" (priority-ranked, cap {args.max_cells})" if args.max_cells else ""
    print(f"topup_cells: {len(selected)}/{len(tasks)} cell(s) selected from {desc} → {out}{capped}")
    print(f"# base k={base_k}, top-up to k={args.target_k} → N_ATTEMPTS={extra}")
    run_cmd = (
        f"./scripts/sharded_run.sh {profile} {args.shards}"
        if args.shards
        else f"./scripts/bench.sh run {profile}"
    )
    for agent in agents:
        print(f"TASK_FILE={out} AGENTS={agent} N_ATTEMPTS={extra} JOB_LABEL={agent}-topup "
              f"{run_cmd} -y --max-retries 1")
    print("# pooled compare: pool each arm's base job(s) with its top-up job(s)")
    for agent in agents:
        bases = agent_jobs.get(agent) or job_names
        topup = f"<{agent}-topup-job>" if len(job_names) == 1 and len(bases) == 1 else f"<{agent}-topup-job(s)>"
        print(f"{agent}={'+'.join(bases)}+{topup}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
