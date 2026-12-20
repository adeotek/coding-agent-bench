#!/usr/bin/env python3
"""Regression gate for a moca release: core-v1 + authored-v1 jobs vs the baseline.

A release is two jobs (D12): `cab-core-…` (Terminal-Bench 2.0 core-v1, 12 cells)
and `cab-authored-…` (authored-v1 Go/.NET cells). Both must be finished and
built from the same repo commit. The candidate is compared with
`docs/moca-baseline.json` per instrument (TB2 core, authored) and on the
overall score (D11: TB2 ∪ authored cells, equal weight per cell).

Thresholds (docs/prereg-core-v1.md §3.2):
  FAIL (exit 1)  anchor cell < 2/3 where baseline ≥ 2/3; any cell drops ≥ 2 of
                 3 attempts; authored cell fails where baseline passed 3/3;
                 new exception class > 10 % of trials; score drop CI upper ≤ 0
                 with McNemar p < 0.10 (per instrument and overall);
                 tokens/solved > 1.25× baseline; p90 agent time > 1.5× baseline;
                 missing/unfinished job.
  WARN (exit 0)  one-attempt slip on an anchor or an authored cell; score Δ in
                 (−4, 0) pts with CI not excluding 0; tokens/solved or median
                 time ratio 1.10–1.25×; overall drop with p ≥ 0.10.
  PASS (exit 0)  none of the above — "no regression detected at core-v1
                 resolution (~20 pts)".
  exit 2         usage errors (not two jobs), missing job, wrong agents/version,
                 jobs from different repo commits, baseline missing, or the
                 candidate task list differs from the baseline's (refusal).

Usage
-----
  scripts/regress.py <core-job> <authored-job> [--baseline docs/moca-baseline.json]
      [--update-baseline] [--json] [--jobs-dir results/jobs]

`--update-baseline` writes the baseline from the two given jobs (explicit only).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from collections import Counter
from datetime import datetime, timezone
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
ca = _load("compare_arms", REPO / "scripts" / "compare_arms.py")
DEFAULT_JOBS = REPO / "results" / "jobs"
BASELINE = REPO / "docs" / "moca-baseline.json"
CORE_LIST = REPO / "docs" / "tb2-core-v1.txt"


def fail(message: str) -> NoReturn:
    print(f"regress: {message}", file=sys.stderr)
    raise SystemExit(2)


def sha256_json(obj: object) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def anchors() -> set[str]:
    if not CORE_LIST.is_file():
        return set()
    out = set()
    for line in CORE_LIST.read_text().splitlines():
        parts = line.split()
        if len(parts) >= 2 and not line.lstrip().startswith("#") and parts[1] == "anchor":
            out.add(parts[0])
    return out


def job_finished(job_dir: Path) -> bool:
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


def read_job(job_arg: str, jobs_dir: Path) -> dict:
    path = Path(job_arg)
    job_dir = path if path.is_dir() else jobs_dir / job_arg
    if not job_dir.is_dir():
        fail(f"no such job: {job_dir}")
    name = job_dir.name
    if name.startswith("cab-core-"):
        role = "core"
    elif name.startswith("cab-authored-"):
        role = "authored"
    else:
        fail(f"job {name!r} is not a cab-core-* or cab-authored-* job")
    config = {}
    if (job_dir / "config.json").is_file():
        try:
            config = json.loads((job_dir / "config.json").read_text())
        except (OSError, json.JSONDecodeError):
            config = {}
    manifest = {}
    if (job_dir / "manifest.json").is_file():
        try:
            manifest = json.loads((job_dir / "manifest.json").read_text())
        except (OSError, json.JSONDecodeError):
            manifest = {}
    rows = br.trial_rows(job_dir)
    return {
        "name": name,
        "role": role,
        "dir": job_dir,
        "config": config,
        "manifest": manifest,
        "rows": rows,
        "finished": job_finished(job_dir),
    }


def dataset_tasks(job: dict) -> list[str]:
    datasets = (job["config"].get("datasets") or [{}])
    tasks = datasets[0].get("task_names") if datasets else None
    if tasks:
        return list(tasks)
    return []


def list_identity(job: dict) -> tuple[str | None, int]:
    tasks = dataset_tasks(job)
    if tasks:
        return sha256_json(sorted(tasks)), len(tasks)
    ds = (job["manifest"].get("dataset") or {})
    return ds.get("task_list_sha256"), int(ds.get("n_tasks") or 0)


def moca_codemode(config: dict) -> str:
    for agent in config.get("agents") or []:
        if "moca" in (str(agent.get("import_path") or "") + str(agent.get("name") or "")).lower():
            return str((agent.get("kwargs") or {}).get("codemode", "off"))
    return "off"


def exc_counts(rows: list[dict]) -> Counter:
    return Counter(r.get("exception") for r in rows if r.get("exception"))


def arm_from_rows(rows: list[dict], instrument: str, job_name: str, version: str | None,
                  model: str | None, task_side: dict[str, str]) -> tuple[dict, dict[str, dict], dict]:
    tagged = [{**r, "_instrument": instrument, "_job": job_name} for r in rows]
    arm = {
        "label": instrument,
        "job": job_name,
        "agent": "moca",
        "version": version,
        "model": model,
        "codemode": "off",
        "rows": tagged,
    }
    cells = ca.cells_of(arm, task_side)
    stats = ca.arm_stats(arm, cells, task_side)
    return arm, cells, stats


def baseline_cells(cells: dict[str, dict]) -> dict[str, dict]:
    out = {}
    for task, cell in sorted(cells.items()):
        if not cell["scoreable"] or cell["rate"] is None:
            continue
        exc = Counter(r.get("exception") for r in cell["rows"] if r.get("exception"))
        out[task] = {
            "solved": int(round(sum(cell["rates"]))),
            "attempts": len(cell["rates"]),
            "rate": cell["rate"],
            "exceptions": dict(sorted(exc.items())),
        }
    return out


def instrument_block(job_name: str, sha: str | None, n_tasks: int, stats: dict,
                     cells: dict[str, dict]) -> dict:
    return {
        "job": job_name,
        "list_sha": sha,
        "n_tasks": n_tasks,
        "score": stats["score"],
        "ci": list(stats["ci"]),
        "tokens_per_solved": stats["tokens_per_solved"],
        "median_agent_seconds": stats["median_agent_seconds"],
        "p90_agent_seconds": stats["p90_agent_seconds"],
        "cells": baseline_cells(cells),
    }


def compare_cells(base: dict[str, float], cand: dict[str, float]) -> dict:
    keys = sorted(set(base) & set(cand))
    deltas: list[float] = []
    base_only = cand_only = 0
    for k in keys:
        ra, rb = base[k], cand[k]
        deltas.append(rb - ra)
        if ra >= 0.5 > rb:
            base_only += 1
        elif rb >= 0.5 > ra:
            cand_only += 1
    if not deltas:
        return {"n": 0, "delta": 0.0, "ci": (0.0, 0.0), "p": 1.0,
                "base_only": 0, "cand_only": 0, "drop_significant": False}
    lo, hi = ca.boot_ci(deltas)
    delta = sum(deltas) / len(deltas)
    p = ca.mcnemar_exact(base_only, cand_only)
    return {
        "n": len(deltas),
        "delta": delta,
        "ci": (lo, hi),
        "p": p,
        "base_only": base_only,
        "cand_only": cand_only,
        "drop_significant": delta < 0 and hi <= 0 and p < 0.10,
    }


def fmt_pct(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.1f} %"


def fmt_delta(x: float) -> str:
    return f"{x * 100:+.1f}"


def rate_cells(cells: dict[str, dict]) -> dict[str, float]:
    return {t: c["rate"] for t, c in cells.items() if c["scoreable"] and c["rate"] is not None}


def gate_checks(base: dict, core_job: dict, auth_job: dict,
                core_cells: dict[str, dict], core_stats: dict,
                auth_cells: dict[str, dict], auth_stats: dict,
                overall_stats: dict) -> tuple[list[dict], dict]:
    checks: list[dict] = []

    def add(level: str, scope: str, message: str) -> None:
        checks.append({"level": level, "scope": scope, "message": message})

    anchor_set = anchors()
    task_side = br.task_side_tasks(REPO)
    metrics: dict[str, dict] = {}

    for scope, block, cells, stats, rows in (
        ("tb2", base["tb2"], core_cells, core_stats, core_job["rows"]),
        ("authored", base["authored"], auth_cells, auth_stats, auth_job["rows"]),
    ):
        bcells = block.get("cells") or {}

        if scope == "tb2":
            for t in sorted(anchor_set):
                b = bcells.get(t)
                c = cells.get(t)
                if not b or not c:
                    continue
                if b["rate"] >= 2 / 3 - 1e-9 and (c["rate"] is None or c["rate"] < 2 / 3 - 1e-9):
                    add("FAIL", scope, f"anchor {t}: rate {fmt_pct(c['rate'])} < 2/3 "
                                      f"(baseline {fmt_pct(b['rate'])})")

        for t in sorted(set(bcells) | {k for k, c in cells.items() if c["scoreable"]}):
            b = bcells.get(t)
            c = cells.get(t)
            if b is None:
                continue
            if c is None or not c["scoreable"]:
                continue
            c_solved = int(round(sum(c["rates"])))
            drop = b["solved"] - c_solved
            if drop >= 2:
                add("FAIL", scope, f"{t}: dropped {drop} attempt(s) vs baseline "
                                   f"({b['solved']}/{b['attempts']} → {c_solved}/{len(c['rates'])})")
            elif drop == 1 and (scope == "authored" or t in anchor_set):
                add("WARN", scope, f"{t}: one-attempt slip vs baseline "
                                   f"({b['solved']}/{b['attempts']} → {c_solved}/{len(c['rates'])})")
            if scope == "authored" and b["rate"] == 1.0 and c["rate"] == 0.0:
                add("FAIL", scope, f"{t}: fails where baseline passed 3/3")

        # new exception classes (> 10 % of the instrument's scoreable trials)
        base_exc = set()
        for b in bcells.values():
            base_exc |= set((b.get("exceptions") or {}).keys())
        scoreable_rows = [r for c in cells.values() if c["scoreable"] for r in c["rows"]]
        cand_exc = Counter(r.get("exception") for r in scoreable_rows if r.get("exception"))
        n_trials = len(scoreable_rows)
        for cls, cnt in sorted(cand_exc.items()):
            if cls not in base_exc and n_trials and cnt / n_trials > 0.10:
                add("FAIL", scope, f"new exception class {cls} on {cnt}/{n_trials} trials (> 10 %)")

        cmp = compare_cells({t: b["rate"] for t, b in bcells.items() if b.get("rate") is not None},
                            rate_cells(cells))
        metrics[scope] = {
            "baseline_score": block["score"],
            "candidate_score": stats["score"],
            "delta": cmp["delta"],
            "ci": list(cmp["ci"]),
            "p": cmp["p"],
            "n": cmp["n"],
        }
        if cmp["delta"] < 0 and cmp["ci"][1] <= 0 and cmp["p"] < 0.10:
            add("FAIL", scope, f"score drop {cmp['delta'] * 100:+.1f} pts "
                               f"(95 % CI [{cmp['ci'][0] * 100:+.1f}, {cmp['ci'][1] * 100:+.1f}], "
                               f"McNemar p={cmp['p']:.3f})")
        elif -0.04 < cmp["delta"] < 0 and cmp["ci"][0] <= 0 <= cmp["ci"][1]:
            add("WARN", scope, f"score Δ {cmp['delta'] * 100:+.1f} pts within noise "
                               f"(CI includes 0, McNemar p={cmp['p']:.3f})")

        b_tps, c_tps = block.get("tokens_per_solved"), stats["tokens_per_solved"]
        if b_tps and c_tps is not None:
            ratio = c_tps / b_tps
            if ratio > 1.25:
                add("FAIL", scope, f"tokens/solved {ratio:.2f}× baseline (> 1.25×)")
            elif ratio >= 1.10:
                add("WARN", scope, f"tokens/solved {ratio:.2f}× baseline (1.10–1.25×)")

        b_p90, c_p90 = block.get("p90_agent_seconds"), stats["p90_agent_seconds"]
        if b_p90 and c_p90 is not None:
            ratio = c_p90 / b_p90
            if ratio > 1.5:
                add("FAIL", scope, f"p90 agent time {ratio:.2f}× baseline (> 1.5×)")

        b_med, c_med = block.get("median_agent_seconds"), stats["median_agent_seconds"]
        if b_med and c_med is not None:
            ratio = c_med / b_med
            if 1.10 <= ratio <= 1.25:
                add("WARN", scope, f"median agent time {ratio:.2f}× baseline (1.10–1.25×)")

    # overall: TB2 ∪ authored cells, equal weight per cell (D11)
    base_overall = {f"tb2:{t}": b["rate"] for t, b in (base["tb2"].get("cells") or {}).items()
                    if b.get("rate") is not None}
    base_overall.update({f"authored:{t}": b["rate"] for t, b in (base["authored"].get("cells") or {}).items()
                         if b.get("rate") is not None})
    cand_overall = {f"tb2:{t}": r for t, r in rate_cells(core_cells).items()}
    cand_overall.update({f"authored:{t}": r for t, r in rate_cells(auth_cells).items()})
    cmp_o = compare_cells(base_overall, cand_overall)
    metrics["overall"] = {
        "baseline_score": base["overall"]["score"],
        "candidate_score": overall_stats["score"],
        "delta": cmp_o["delta"],
        "ci": list(cmp_o["ci"]),
        "p": cmp_o["p"],
        "n": cmp_o["n"],
    }
    if cmp_o["delta"] < 0 and cmp_o["ci"][1] <= 0 and cmp_o["p"] < 0.10:
        add("FAIL", "overall", f"overall drop {cmp_o['delta'] * 100:+.1f} pts "
                               f"(95 % CI [{cmp_o['ci'][0] * 100:+.1f}, {cmp_o['ci'][1] * 100:+.1f}], "
                               f"McNemar p={cmp_o['p']:.3f})")
    elif cmp_o["delta"] < 0 and cmp_o["p"] >= 0.10:
        add("WARN", "overall", f"overall Δ {cmp_o['delta'] * 100:+.1f} pts (McNemar p={cmp_o['p']:.3f}, "
                               f"not significant)")
    return checks, metrics


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="moca core-v1 + authored-v1 release regression gate.")
    ap.add_argument("jobs", nargs="*", help="<core-job> <authored-job>")
    ap.add_argument("--baseline", default=str(BASELINE))
    ap.add_argument("--update-baseline", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--jobs-dir", default=str(DEFAULT_JOBS))
    args = ap.parse_args(argv)

    if len(args.jobs) != 2:
        fail("a release gate needs exactly two jobs: <core-job> <authored-job> (D12)")
    jobs_dir = Path(args.jobs_dir)
    jobs = [read_job(arg, jobs_dir) for arg in args.jobs]
    roles = sorted(j["role"] for j in jobs)
    if roles != ["authored", "core"]:
        fail("need one cab-core-* job and one cab-authored-* job")
    core_job = next(j for j in jobs if j["role"] == "core")
    auth_job = next(j for j in jobs if j["role"] == "authored")

    if args.update_baseline:
        for job in (core_job, auth_job):
            if not job["finished"]:
                fail(f"job {job['name']} is not finished (no finished_at)")
    for job in (core_job, auth_job):
        if not job["rows"]:
            fail(f"job {job['name']} has no trials")
        if {r["agent"] for r in job["rows"]} != {"moca"}:
            fail(f"job {job['name']} is not a moca job")
        if moca_codemode(job["config"]) != "off":
            fail(f"job {job['name']} ran moca with codemode on — the release gate expects codemode off")

    all_rows = core_job["rows"] + auth_job["rows"]
    versions = {r.get("version") for r in all_rows}
    models = {r.get("model") for r in all_rows}
    if len(versions) != 1:
        fail(f"jobs disagree on the moca version: {sorted(versions)}")
    if len(models) != 1:
        fail(f"jobs disagree on the model: {sorted(models)}")
    version = next(iter(versions))
    model = next(iter(models))

    commits = [((job["manifest"].get("repo") or {}).get("commit")) for job in (core_job, auth_job)]
    if commits[0] and commits[1] and commits[0] != commits[1]:
        fail(f"jobs came from different repo commits ({commits[0][:7]} vs {commits[1][:7]})")
    repo_commit = commits[0] or commits[1]

    core_sha, core_n = list_identity(core_job)
    auth_sha, auth_n = list_identity(auth_job)
    task_side = br.task_side_tasks(REPO)
    core_arm, core_cells, core_stats = arm_from_rows(core_job["rows"], "tb2", core_job["name"], version, model, task_side)
    auth_arm, auth_cells, auth_stats = arm_from_rows(auth_job["rows"], "authored", auth_job["name"], version, model, task_side)
    merged = ca.merge_arm_cells([core_arm, auth_arm], task_side)
    overall_stats = ca.arm_stats(merged, merged["cells"], task_side)

    baseline_path = Path(args.baseline)
    if not baseline_path.is_absolute():
        baseline_path = REPO / baseline_path

    if args.update_baseline:
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": 1,
            "version": version,
            "set_at": now(),
            "repo_commit": repo_commit,
            "core_job": core_job["name"],
            "authored_job": auth_job["name"],
            "tb2": instrument_block(core_job["name"], core_sha, core_n, core_stats, core_cells),
            "authored": instrument_block(auth_job["name"], auth_sha, auth_n, auth_stats, auth_cells),
            "overall": {"score": overall_stats["score"], "ci": list(overall_stats["ci"])},
        }
        baseline_path.write_text(json.dumps(payload, indent=2) + "\n")
        print(f"regress: baseline written → {baseline_path} (moca {version}; tb2 {fmt_pct(core_stats['score'])}, "
              f"authored {fmt_pct(auth_stats['score'])}, overall {fmt_pct(overall_stats['score'])})")
        return 0

    if not baseline_path.is_file():
        fail(f"no baseline at {baseline_path} — seed it with --update-baseline on an accepted release")
    try:
        base = json.loads(baseline_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read baseline {baseline_path}: {exc}")
    for key in ("tb2", "authored", "overall"):
        if key not in base:
            fail(f"baseline {baseline_path} lacks a {key!r} block — regenerate it with --update-baseline")
    if (base.get("tb2") or {}).get("list_sha") != core_sha:
        fail(f"TB2 task list differs from baseline (baseline {base.get('tb2', {}).get('list_sha')} vs candidate {core_sha}) — refusing")
    if (base.get("authored") or {}).get("list_sha") != auth_sha:
        fail(f"authored task list differs from baseline (baseline {base.get('authored', {}).get('list_sha')} vs candidate {auth_sha}) — refusing")

    progress = []
    if not core_job["finished"]:
        progress.append({"level": "FAIL", "scope": "core", "message": f"{core_job['name']} is not finished (no finished_at)"})
    if not auth_job["finished"]:
        progress.append({"level": "FAIL", "scope": "authored", "message": f"{auth_job['name']} is not finished (no finished_at)"})
    if progress:
        checks = progress
        metrics = {}
        status = "FAIL"
    else:
        checks, metrics = gate_checks(base, core_job, auth_job, core_cells, core_stats,
                                      auth_cells, auth_stats, overall_stats)
        if any(c["level"] == "FAIL" for c in checks):
            status = "FAIL"
        elif checks:
            status = "WARN"
        else:
            status = "PASS"
    exit_code = 1 if status == "FAIL" else 0
    message = ("no regression detected at core-v1 resolution (~20 pts)" if status == "PASS" else
               f"{sum(1 for c in checks if c['level'] == 'FAIL')} FAIL / "
               f"{sum(1 for c in checks if c['level'] == 'WARN')} WARN")

    if args.json:
        print(json.dumps({
            "status": status,
            "exit": exit_code,
            "version": version,
            "baseline": str(baseline_path),
            "baseline_version": base.get("version"),
            "core_job": core_job["name"],
            "authored_job": auth_job["name"],
            "metrics": metrics,
            "checks": checks,
            "message": message,
        }, indent=2))
        return exit_code

    print(f"moca core-v1 regression gate — candidate moca {version}")
    print(f"baseline: {baseline_path} (moca {base.get('version')}, set {base.get('set_at')})")
    print(f"core:     {core_job['name']}")
    print(f"authored: {auth_job['name']}")
    if metrics:
        print(f"\n{'scope':<10} {'baseline':>10} {'candidate':>10} {'Δ pts':>8}  {'95 % CI (Δ, pts)':<20} {'McNemar p':>10}")
        for scope in ("tb2", "authored", "overall"):
            m = metrics[scope]
            lo, hi = m["ci"]
            print(f"{scope:<10} {fmt_pct(m['baseline_score']):>10} {fmt_pct(m['candidate_score']):>10} "
                  f"{m['delta'] * 100:>+8.1f}  [{lo * 100:>+6.1f}, {hi * 100:>+6.1f}]    {m['p']:>10.3f}")
    if checks:
        print("\nfindings:")
        for c in checks:
            print(f"  [{c['level']}] {c['scope']}: {c['message']}")
    else:
        print("\nfindings: none")
    print(f"\nREGRESSION GATE: {status} — {message}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
