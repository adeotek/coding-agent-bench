#!/usr/bin/env python3
"""Screen job analysis: which cells outside the 27-cell set can rank agents?

Reads one or more single-agent jobs (pooled per arm with `+` like compare_arms)
and emits a markdown table: task, category (docs/tb2-meta.json), per-arm rates,
spread, in-27 flag (docs/tb2-comparison-27.txt) and a candidate flag.

A cell is a candidate when it is not on the watch list (docs/tb2-watch.txt) and
not a task-side cell (docs/task-side.json), and either some arm's pass rate is
inside `--band` (default 0.2 0.8) or the spread between arms is >= 1/3.

Usage
-----
  scripts/screen_cells.py --label=<arm>=<job> [--label=…] [--band 0.2 0.8]
      [--out docs/screen-<date>.md] [--jobs-dir results/jobs]

Without --out the markdown is printed. Deterministic: same store, same output.
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader, f"cannot load {path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


br = _load("bench_report", REPO / "scripts" / "bench_report.py")
DEFAULT_JOBS = REPO / "results" / "jobs"
META_PATH = REPO / "docs" / "tb2-meta.json"
WATCH_PATH = REPO / "docs" / "tb2-watch.txt"
TASK_SIDE_PATH = REPO / "docs" / "task-side.json"
IN27_PATH = REPO / "docs" / "tb2-comparison-27.txt"


def names_from(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    return {
        line.split()[0]
        for line in path.read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def load_task_side(path: Path = TASK_SIDE_PATH) -> set[str]:
    if not path.is_file():
        return set()
    import json

    data = json.loads(path.read_text())
    tasks = data.get("tasks", data) if isinstance(data, dict) else data
    if isinstance(tasks, dict):
        return set(tasks)
    return {str(t) for t in tasks}


def load_meta(path: Path = META_PATH) -> dict[str, dict]:
    if not path.is_file():
        return {}
    import json

    data = json.loads(path.read_text())
    tasks = data.get("tasks", data) if isinstance(data, dict) else {}
    return tasks if isinstance(tasks, dict) else {}


def parse_label(raw: str) -> tuple[str, list[str]]:
    if "=" not in raw:
        sys.exit(f"screen_cells: --label must look like <arm>=<job>: {raw!r}")
    arm, spec = raw.split("=", 1)
    arm = arm.strip()
    jobs = [j for j in spec.split("+") if j.strip()]
    if not arm or not jobs:
        sys.exit(f"screen_cells: --label must look like <arm>=<job>: {raw!r}")
    return arm, jobs


def load_arm(jobs_dir: Path, jobs: list[str]) -> list[dict]:
    rows = []
    for name in jobs:
        job_dir = Path(name) if Path(name).is_dir() else jobs_dir / name
        if not job_dir.is_dir():
            sys.exit(f"screen_cells: no such job: {job_dir}")
        got = br.trial_rows(job_dir)
        if not got:
            sys.exit(f"screen_cells: job {job_dir} has no trials")
        rows.extend(got)
    return rows


def arm_rates(rows: list[dict]) -> dict[str, dict[str, object]]:
    cells: dict[str, dict[str, int]] = defaultdict(lambda: {"solved": 0, "attempts": 0, "no_verdict": 0})
    for row in rows:
        task = row.get("task")
        if not task:
            continue
        cell = cells[task]
        v = br.verdict(row)
        if v == "?":
            cell["no_verdict"] += 1
        else:
            cell["attempts"] += 1
            cell["solved"] += 1 if v == "P" else 0
    return {
        task: {
            "rate": (c["solved"] / c["attempts"]) if c["attempts"] else None,
            "solved": c["solved"],
            "attempts": c["attempts"],
            "no_verdict": c["no_verdict"],
        }
        for task, c in cells.items()
    }


def build_table(
    arms: list[tuple[str, dict[str, dict[str, object]]]],
    *,
    meta: dict[str, dict],
    watch: set[str],
    task_side: set[str],
    in27: set[str],
    band: tuple[float, float],
    spread_min: float = 1 / 3,
) -> list[dict]:
    labels = [arm for arm, _ in arms]
    tasks = sorted({t for _, cells in arms for t in cells})
    rows = []
    for task in tasks:
        rates: dict[str, float | None] = {}
        detail: dict[str, str] = {}
        for label, cells in arms:
            cell = cells.get(task)
            if not cell or cell["rate"] is None:
                rates[label] = None
                detail[label] = "—"
            else:
                rates[label] = float(cell["rate"])
                detail[label] = f'{pct(cell["rate"])} ({cell["solved"]}/{cell["attempts"]})'
        vals = [r for r in rates.values() if r is not None]
        spread = (max(vals) - min(vals)) if len(vals) >= 2 else 0.0
        lo, hi = band
        in_band = any(lo <= r <= hi for r in vals)
        excluded = task in watch or task in task_side
        candidate = (not excluded) and (in_band or spread >= spread_min)
        rows.append(
            {
                "task": task,
                "category": (meta.get(task) or {}).get("category") or "uncategorized",
                "rates": rates,
                "detail": detail,
                "spread": spread,
                "in_band": in_band,
                "in27": task in in27,
                "watch": task in watch,
                "task_side": task in task_side,
                "candidate": candidate,
            }
        )
    return rows


def pct(x: float) -> str:
    return f"{x * 100:.0f} %"


def render_markdown(rows: list[dict], labels: list[str], band: tuple[float, float]) -> str:
    lines = [
        "# Screen — cells outside the 27-cell comparison set",
        "",
        f"Band {band[0]:g}–{band[1]:g} · spread ≥ 1/3 · watch-list and task-side cells are never candidates.",
        "",
        "| task | category | " + " | ".join(labels) + " | spread | in-27 | candidate |",
        "|---|---|" + "|".join(["---"] * len(labels)) + "|---|---|---|",
    ]
    for r in rows:
        cells = " | ".join(r["detail"][lab] for lab in labels)
        flag = "no (watch)" if r["watch"] else ("no (task-side)" if r["task_side"] else "")
        cand = "yes" if r["candidate"] else (flag or "no")
        lines.append(
            f'| {r["task"]} | {r["category"]} | {cells} | {r["spread"] * 100:.0f} pts | '
            f'{"yes" if r["in27"] else "no"} | {cand} |'
        )
    candidates = [r["task"] for r in rows if r["candidate"]]
    lines += ["", f"Candidates ({len(candidates)}): " + (", ".join(f"`{t}`" for t in candidates) if candidates else "none")]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Mark candidate cells from one or more screen jobs.")
    ap.add_argument("--label", action="append", required=True, metavar="ARM=JOB",
                    help="arm=job spec (repeatable; a job may pool with +)")
    ap.add_argument("--band", nargs=2, type=float, default=[0.2, 0.8], metavar=("LO", "HI"))
    ap.add_argument("--out", help="write the markdown here (default: print it)")
    ap.add_argument("--jobs-dir", default=str(DEFAULT_JOBS))
    args = ap.parse_args(argv)

    lo, hi = args.band
    if not (0.0 <= lo <= hi <= 1.0):
        sys.exit("screen_cells: --band must satisfy 0 <= LO <= HI <= 1")
    jobs_dir = Path(args.jobs_dir)
    parsed = [parse_label(raw) for raw in args.label]
    labels = [arm for arm, _ in parsed]
    if len(set(labels)) != len(labels):
        sys.exit("screen_cells: duplicate arm labels")
    arms = [(arm, arm_rates(load_arm(jobs_dir, jobs))) for arm, jobs in parsed]
    rows = build_table(
        arms,
        meta=load_meta(),
        watch=names_from(WATCH_PATH),
        task_side=load_task_side(),
        in27=names_from(IN27_PATH),
        band=(lo, hi),
    )
    markdown = render_markdown(rows, labels, (lo, hi))
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(markdown)
        n = sum(1 for r in rows if r["candidate"])
        print(f"screen_cells: {n} candidate(s) of {len(rows)} cell(s) → {out}")
    else:
        print(markdown, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
