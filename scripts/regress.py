#!/usr/bin/env python3
"""Regression gate for a moca release: core-v2 + authored-v1 jobs vs the baseline.

A release is two slots (D12): a `cab-core-*` slot — one job, or a `+`-pooled set
whose union of tasks is the core-v2 list (e.g. base + Stage-2 confirmation) —
and one `cab-authored-*` job (authored-v1, local-only). Both must be finished
moca jobs from the same repo commit, version, model, effort and web policy,
compared with `docs/moca-baseline.json` (schema 2, seeded at k >= 6 per core
cell; docs/prereg-core-v2.md).

Two-stage thresholds (docs/prereg-core-v2.md, fixed there):

  Stage 1 (core candidate at k = 3, ~$0.45):
    anchor / authored cells — FAIL on rate < 2/3 where the baseline is >= 80 %,
                              or a >= 2-attempt drop (expected = floor(k * base rate));
                              WARN on a one-attempt slip.
    signal cells            — >= 2-attempt drop at k < 6 emits CONFIRM_NEEDED
                              (exit 3) instead of FAIL and prints the exact +7
                              Stage-2 command.
  Stage 2 (signal cell pooled to k >= 6, e.g. base k=3 + confirmation k=7 = 10):
    FAIL only if one-sided Fisher exact vs the baseline cell has p < 0.05 AND
    the rate dropped >= 25 pts, or 0/10 (or worse) where the baseline is >= 50 %;
    otherwise the confirmed drop is a WARN, never a FAIL.

Always: new exception class > 10 % of scored trials → FAIL; timeout rate
> baseline + 10 pts → FAIL; score drop CI upper ≤ 0 with McNemar p < 0.10 →
FAIL (per instrument and overall); tokens/solved > 1.25× baseline confirmed by a
paired per-task median token-ratio bootstrap CI lower > 1.10× → FAIL (otherwise
WARN); p90 agent time > 1.5× baseline → FAIL; any contaminated candidate trial
→ FAIL. Fresh input tokens/solved and estimated $/solved are reported and WARN
above 1.25×. Refusals (exit 2): usage errors, missing job/baseline, baseline
schema != 2, mismatch on model/effort/web_policy, task-list sha/tasks mismatch,
jobs from different commits, or a baseline seed with any core cell < 6 attempts.

Exit codes: 1 FAIL · 3 CONFIRM_NEEDED (no FAIL) · 0 PASS/WARN · 2 refusal.

Usage
-----
  scripts/regress.py <core-job[+core-job…]> <authored-job>
      [--baseline docs/moca-baseline.json] [--core-list docs/tb2-core-v2.txt]
      [--update-baseline] [--json] [--jobs-dir results/jobs]

`--update-baseline` writes the schema-2 baseline from the given jobs (explicit
only; requires finished jobs, a k >= 6 core, recorded effort/web_policy, and a
core list whose role annotations match the job's tasks).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import random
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
CORE_LIST = REPO / "docs" / "tb2-core-v2.txt"

SCHEMA = 2
INSTRUMENT = "core-v2"
BASELINE_MIN_K = 6          # core cells in an accepted baseline need >= 6 scored attempts
STAGE2_ATTEMPTS = 7         # k = 3 base + 7 = 10 pooled confirmation attempts
SIGNAL_STAGE2_K = 6         # pooled attempts at which the Fisher test applies
SIGNAL_FISHER_ALPHA = 0.05
SIGNAL_MIN_RATE_DROP = 0.25
CAND_ZERO_K = 10            # 0/10 (or worse) where the baseline is >= 50 % fails outright
CAND_ZERO_BASE_RATE = 0.50
ANCHOR_RATE_FLOOR = 2.0 / 3.0
ANCHOR_BASE_RATE = 0.80
ROLES = ("anchor", "signal")
TOKEN_FAIL_RATIO = 1.25
PAIRED_TOKEN_CONFIRM = 1.10
FRESH_WARN_RATIO = 1.25
COST_WARN_RATIO = 1.25
TIMEOUT_SPIKE = 0.10
BOOT_SEED = ca.SEED


def fail(message: str) -> NoReturn:
    print(f"regress: {message}", file=sys.stderr)
    raise SystemExit(2)


def sha256_json(obj: object) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --- roles -------------------------------------------------------------------

def read_roles(path: Path) -> dict[str, str]:
    """task -> anchor|signal from a frozen core list (`<name> <role>` lines)."""
    if not path.is_file():
        fail(f"missing core list {path}")
    roles: dict[str, str] = {}
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split()
        name = parts[0]
        role = parts[1] if len(parts) > 1 else "signal"
        if role not in ROLES:
            fail(f"{path}:{lineno}: role {role!r} for {name} is not one of {ROLES}")
        roles[name] = role
    if not roles:
        fail(f"{path} lists no tasks")
    return roles


# --- jobs & pools ------------------------------------------------------------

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


def dataset_tasks(job: dict) -> list[str]:
    datasets = (job["config"].get("datasets") or [{}])
    tasks = datasets[0].get("task_names") if datasets else None
    if tasks:
        return list(tasks)
    return []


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
    config: dict = {}
    if (job_dir / "config.json").is_file():
        try:
            config = json.loads((job_dir / "config.json").read_text())
        except (OSError, json.JSONDecodeError):
            config = {}
    manifest: dict = {}
    if (job_dir / "manifest.json").is_file():
        try:
            manifest = json.loads((job_dir / "manifest.json").read_text())
        except (OSError, json.JSONDecodeError):
            manifest = {}
    rows = br.trial_rows(job_dir)
    for row in rows:
        row["_job"] = name
    return {
        "name": name,
        "role": role,
        "dir": job_dir,
        "config": config,
        "manifest": manifest,
        "rows": rows,
        "finished": job_finished(job_dir),
    }


def read_pool(raw: str, jobs_dir: Path, expect: str) -> list[dict]:
    """`job1+job2` (a pool) or one job name; every member must have the expected role."""
    names = [n.strip() for n in raw.split("+") if n.strip()]
    if not names:
        fail(f"empty {expect} job slot")
    if len(set(names)) != len(names):
        fail(f"duplicate job in the {expect} pool: {raw}")
    jobs = [read_job(n, jobs_dir) for n in names]
    for job in jobs:
        if job["role"] != expect:
            fail(f"job {job['name']} is a {job['role']} job, expected a {expect} job")
    return jobs


def pool_tasks(jobs: list[dict], slot: str) -> set[str]:
    tasks: set[str] = set()
    for job in jobs:
        job_tasks = dataset_tasks(job)
        if not job_tasks:
            fail(f"job {job['name']} records no dataset task_names in config.json — cannot check the {slot} list")
        tasks |= set(job_tasks)
    if not tasks:
        fail(f"{slot} pool has no tasks")
    return tasks


def launch_meta(job: dict, model: str | None) -> dict:
    """The experiment identity a baseline is comparable on: model, effort, web policy."""
    knobs = job["manifest"].get("knobs") or {}
    agents = job["config"].get("agents") or []
    first = agents[0] if agents and isinstance(agents[0], dict) else {}
    kwargs = first.get("kwargs") or {}
    effort = kwargs.get("effort") or knobs.get("ZEN_EFFORT")
    web_policy = knobs.get("WEB_POLICY")
    if not web_policy:
        web_policy = "disabled" if any(
            isinstance(a, dict) and (a.get("kwargs") or {}).get("disable_web_search") for a in agents
        ) else "default"
    return {"model": model, "effort": effort, "web_policy": web_policy}


# --- cells & statistics ------------------------------------------------------

def scored_rows(cells: dict[str, dict]) -> list[dict]:
    return [r for c in cells.values() if c["scoreable"] for r in c["rows"]]


def cell_median_tokens(cell: dict) -> float | None:
    toks = sorted(
        (r.get("input_tokens") or 0) + (r.get("output_tokens") or 0)
        for r in cell["rows"]
        if (r.get("input_tokens") or 0) + (r.get("output_tokens") or 0) > 0
    )
    return ca.median(toks) if toks else None


def timeout_rate(rows: list[dict]) -> float | None:
    if not rows:
        return None
    return sum(1 for r in rows if "Timeout" in (r.get("exception") or "")) / len(rows)


def est_cost_sum(rows: list[dict]) -> float | None:
    total = 0.0
    for r in rows:
        cost = r.get("est_cost_usd")
        if cost is None:
            cost = br.estimate_cost_usd(
                r.get("model"),
                r.get("input_tokens") or 0,
                r.get("cache_tokens") or 0,
                r.get("output_tokens") or 0,
            )
        if cost is None:
            return None
        total += cost
    return total if rows else None


def baseline_cells(cells: dict[str, dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for task, cell in sorted(cells.items()):
        if not cell["scoreable"] or cell["rate"] is None:
            continue
        rows = cell["rows"]
        exc = Counter(r.get("exception") for r in rows if r.get("exception"))
        out[task] = {
            "solved": int(round(sum(cell["rates"]))),
            "attempts": len(cell["rates"]),
            "rate": cell["rate"],
            "median_tokens_per_trial": cell_median_tokens(cell),
            "fresh_tokens": sum(
                max((r.get("input_tokens") or 0) - (r.get("cache_tokens") or 0), 0) for r in rows
            ),
            "est_cost_usd": est_cost_sum(rows),
            "exceptions": dict(sorted(exc.items())),
            "contaminated": sum(1 for r in rows if r.get("contaminated")),
        }
    return out


def instrument_block(jobs: list[dict], tasks: set[str], roles: dict[str, str] | None, list_sha: str,
                     stats: dict, cells: dict[str, dict]) -> dict:
    rows = scored_rows(cells)
    solved = stats["solved"]
    attempts = [len(c["rates"]) for c in cells.values() if c["scoreable"] and c["rate"] is not None]
    block: dict = {
        "jobs": [j["name"] for j in jobs],
        "list_sha": list_sha,
        "tasks": sorted(tasks),
        "n_tasks": len(tasks),
        "k_min": min(attempts) if attempts else 0,
        "k_max": max(attempts) if attempts else 0,
        "score": stats["score"],
        "ci": list(stats["ci"]),
        "tokens_per_solved": stats["tokens_per_solved"],
        "fresh_tokens_per_solved": (stats["fresh_input_tokens"] / solved) if solved else None,
        "est_cost_per_solved": stats["est_cost_per_solved"],
        "median_tokens_per_trial": stats["median_tokens_per_trial"],
        "median_agent_seconds": stats["median_agent_seconds"],
        "p90_agent_seconds": stats["p90_agent_seconds"],
        "timeout_rate": timeout_rate(rows),
        "contaminated_trials": stats["contaminated_trials"],
        "cells": baseline_cells(cells),
    }
    if roles is not None:
        block["roles"] = dict(sorted(roles.items()))
    return block


def fisher_exact_one_sided(base_solved: int, base_attempts: int,
                           cand_solved: int, cand_attempts: int) -> float:
    """One-sided Fisher exact p for "the candidate rate is lower": P(X <= cand_solved),
    X ~ Hypergeometric(N = base_n + cand_n, K = base_s + cand_s, n = cand_n)."""
    from math import comb

    total = base_attempts + cand_attempts
    successes = base_solved + cand_solved
    if total <= 0 or cand_attempts < 0 or cand_attempts > total:
        return 1.0
    lo = max(0, cand_attempts - (total - successes))
    hi = min(cand_solved, successes, cand_attempts)
    if hi < lo:
        return 0.0
    denom = comb(total, cand_attempts)
    if denom == 0:
        return 1.0
    p = sum(comb(successes, x) * comb(total - successes, cand_attempts - x)
            for x in range(lo, hi + 1)) / denom
    return min(1.0, p)


def boot_median_ci(values: list[float], iters: int | None = None, seed: int | None = None) -> tuple[float, float]:
    """Deterministic task-bootstrap 95 % CI of the median (resamples the tasks)."""
    if not values:
        return (0.0, 0.0)
    rng = random.Random(BOOT_SEED if seed is None else seed)
    n = len(values)
    meds = sorted(
        ca.median([values[rng.randrange(n)] for _ in range(n)])
        for _ in range(ca.ITERS if iters is None else iters)
    )
    return (ca.percentile(meds, 0.025), ca.percentile(meds, 0.975))


def paired_token_ratio(bcells: dict[str, dict], cells: dict[str, dict]) -> dict | None:
    """Per-task median-tokens-per-trial ratios (candidate / baseline) over shared cells."""
    ratios: list[float] = []
    for task, b in sorted(bcells.items()):
        b_med = b.get("median_tokens_per_trial")
        c = cells.get(task)
        if not b_med or c is None or not c["scoreable"] or c["rate"] is None:
            continue
        c_med = cell_median_tokens(c)
        if c_med:
            ratios.append(c_med / b_med)
    if not ratios:
        return None
    lo, hi = boot_median_ci(ratios)
    return {"ratio": ca.median(ratios), "ci": (lo, hi), "n": len(ratios)}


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


# --- formatting --------------------------------------------------------------

def fmt_pct(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.1f} %"


def fmt_ratio(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}×"


def fmt_money(x: float | None) -> str:
    return "—" if x is None else f"${x:.4f}"


def fmt_tok(x: float | None) -> str:
    if x is None:
        return "—"
    if abs(x) >= 1e6:
        return f"{x / 1e6:.2f} M"
    if abs(x) >= 1e3:
        return f"{x / 1e3:.1f} k"
    return f"{x:.0f}"


def rate_cells(cells: dict[str, dict]) -> dict[str, float]:
    return {t: c["rate"] for t, c in cells.items() if c["scoreable"] and c["rate"] is not None}


def arm_from_rows(rows: list[dict], instrument: str, job_name: str, version: str | None,
                  model: str | None, task_side: dict[str, str]) -> tuple[dict, dict[str, dict], dict]:
    tagged = [{**r, "_instrument": instrument} for r in rows]
    arm = {
        "label": instrument,
        "job": job_name,
        "agent": "moca",
        "version": version,
        "model": model,
        "rows": tagged,
    }
    cells = ca.cells_of(arm, task_side)
    stats = ca.arm_stats(arm, cells, task_side)
    return arm, cells, stats


# --- gate checks -------------------------------------------------------------

def gate_checks(base: dict, roles: dict[str, str],
                core_cells: dict[str, dict], core_stats: dict,
                auth_cells: dict[str, dict], auth_stats: dict,
                overall_stats: dict,
                core_rows: list[dict], auth_rows: list[dict]) -> tuple[list[dict], dict, list[str]]:
    checks: list[dict] = []
    confirm_cells: list[str] = []
    metrics: dict[str, dict] = {}

    def add(level: str, scope: str, message: str) -> None:
        checks.append({"level": level, "scope": scope, "message": message})

    for scope, block, cells, stats, rows in (
        ("tb2", base["tb2"], core_cells, core_stats, core_rows),
        ("authored", base["authored"], auth_cells, auth_stats, auth_rows),
    ):
        bcells = block.get("cells") or {}
        srows = scored_rows(cells)

        for t in sorted(bcells):
            b = bcells[t]
            c = cells.get(t)
            if c is None or not c["scoreable"] or c["rate"] is None:
                continue
            b_rate = b.get("rate")
            if b_rate is None:
                continue
            c_solved = int(round(sum(c["rates"])))
            c_attempts = len(c["rates"])
            c_rate = c["rate"]
            expected = math.floor(c_attempts * b_rate + 1e-9)
            drop = expected - c_solved
            rate_drop = b_rate - c_rate
            role = "authored" if scope == "authored" else roles.get(t, "signal")
            if role in ("anchor", "authored"):
                if b_rate >= ANCHOR_BASE_RATE - 1e-9 and c_rate < ANCHOR_RATE_FLOOR - 1e-9:
                    add("FAIL", scope,
                        f"{role} {t}: rate {fmt_pct(c_rate)} < 2/3 "
                        f"(baseline {fmt_pct(b_rate)}, {b['solved']}/{b['attempts']})")
                elif drop >= 2:
                    add("FAIL", scope,
                        f"{role} {t}: dropped {drop} attempt(s) vs baseline "
                        f"({b['solved']}/{b['attempts']} → {c_solved}/{c_attempts})")
                elif drop == 1:
                    add("WARN", scope,
                        f"{role} {t}: one-attempt slip vs baseline "
                        f"({b['solved']}/{b['attempts']} → {c_solved}/{c_attempts})")
            else:  # signal
                if drop >= 2:
                    if c_attempts < SIGNAL_STAGE2_K:
                        add("CONFIRM_NEEDED", scope,
                            f"signal {t}: dropped {drop} attempt(s) at k={c_attempts} "
                            f"({b['solved']}/{b['attempts']} → {c_solved}/{c_attempts}) — "
                            f"Stage-2 confirmation needed")
                        confirm_cells.append(t)
                    else:
                        p = fisher_exact_one_sided(b["solved"], b["attempts"], c_solved, c_attempts)
                        zero_sweep = (c_solved == 0 and c_attempts >= CAND_ZERO_K
                                      and b_rate >= CAND_ZERO_BASE_RATE - 1e-9)
                        if (p < SIGNAL_FISHER_ALPHA and rate_drop >= SIGNAL_MIN_RATE_DROP - 1e-9) or zero_sweep:
                            add("FAIL", scope,
                                f"signal {t}: confirmed drop ({b['solved']}/{b['attempts']} → "
                                f"{c_solved}/{c_attempts}, Δ {rate_drop * 100:+.1f} pts, Fisher p={p:.4f})")
                        else:
                            add("WARN", scope,
                                f"signal {t}: drop ({b['solved']}/{b['attempts']} → "
                                f"{c_solved}/{c_attempts}) not confirmed "
                                f"(Δ {rate_drop * 100:+.1f} pts, Fisher p={p:.3f})")

        # new exception classes (> 10 % of the instrument's scored trials)
        base_exc: set[str] = set()
        for b in bcells.values():
            base_exc |= set((b.get("exceptions") or {}).keys())
        cand_exc = Counter(r.get("exception") for r in srows if r.get("exception"))
        n_trials = len(srows)
        for cls, cnt in sorted(cand_exc.items()):
            if cls not in base_exc and n_trials and cnt / n_trials > 0.10:
                add("FAIL", scope, f"new exception class {cls} on {cnt}/{n_trials} trials (> 10 %)")

        b_timeout = block.get("timeout_rate")
        c_timeout = timeout_rate(srows)
        if b_timeout is not None and c_timeout is not None and c_timeout - b_timeout > TIMEOUT_SPIKE + 1e-9:
            add("FAIL", scope,
                f"timeout rate {fmt_pct(c_timeout)} vs baseline {fmt_pct(b_timeout)} (> +10 pts)")

        contaminated = [r for r in rows if r.get("contaminated")]
        if contaminated:
            trials = sorted({f"{r.get('_job') or '?'}/{r.get('trial') or '?'}" for r in contaminated})
            shown = ", ".join(trials[:4]) + (" …" if len(trials) > 4 else "")
            add("FAIL", scope,
                f"{len(contaminated)} contaminated trial(s) fetched remote benchmark solution/test "
                f"URLs ({shown})")

        cmp = compare_cells(
            {t: b["rate"] for t, b in bcells.items() if b.get("rate") is not None},
            rate_cells(cells),
        )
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

        # tokens: FAIL needs tokens/solved > 1.25x AND the paired per-task median
        # token ratio CI lower > 1.10x (1-2 tail turns must not fail a release)
        b_tps, c_tps = block.get("tokens_per_solved"), stats["tokens_per_solved"]
        paired = paired_token_ratio(bcells, cells)
        tps_ratio = (c_tps / b_tps) if b_tps and c_tps is not None else None
        if tps_ratio is not None:
            if tps_ratio > TOKEN_FAIL_RATIO and paired and paired["ci"][0] > PAIRED_TOKEN_CONFIRM:
                add("FAIL", scope,
                    f"tokens/solved {tps_ratio:.2f}× baseline with paired per-task median "
                    f"{paired['ratio']:.2f}× (95 % CI lower {paired['ci'][0]:.2f}× > 1.10×)")
            elif tps_ratio > TOKEN_FAIL_RATIO:
                detail = ("baseline has no per-task token medians" if not paired else
                          f"paired per-task median {paired['ratio']:.2f}× "
                          f"(CI {paired['ci'][0]:.2f}–{paired['ci'][1]:.2f}×, lower ≤ 1.10×)")
                add("WARN", scope,
                    f"tokens/solved {tps_ratio:.2f}× baseline (> 1.25×; {detail} — not confirmed)")
            elif tps_ratio >= 1.10:
                add("WARN", scope, f"tokens/solved {tps_ratio:.2f}× baseline (1.10–1.25×)")
        if paired and paired["ratio"] >= 1.10 and paired["ci"][0] > 1.0 and not (
            tps_ratio is not None and tps_ratio > TOKEN_FAIL_RATIO
        ):
            add("WARN", scope,
                f"paired per-task median tokens {paired['ratio']:.2f}× baseline "
                f"(95 % CI {paired['ci'][0]:.2f}–{paired['ci'][1]:.2f}×)")

        b_fresh = block.get("fresh_tokens_per_solved")
        c_fresh = (stats["fresh_input_tokens"] / stats["solved"]) if stats["solved"] else None
        fresh_ratio = (c_fresh / b_fresh) if b_fresh and c_fresh is not None else None
        if fresh_ratio is not None and fresh_ratio > FRESH_WARN_RATIO:
            add("WARN", scope,
                f"fresh input tokens/solved {fresh_ratio:.2f}× baseline (> 1.25×, cache-busting)")

        b_cost = block.get("est_cost_per_solved")
        c_cost = stats.get("est_cost_per_solved")
        cost_ratio = (c_cost / b_cost) if b_cost and c_cost is not None else None
        if cost_ratio is not None and cost_ratio > COST_WARN_RATIO:
            add("WARN", scope, f"estimated $/solved {cost_ratio:.2f}× baseline (> 1.25×)")

        b_p90, c_p90 = block.get("p90_agent_seconds"), stats["p90_agent_seconds"]
        if b_p90 and c_p90 is not None and c_p90 / b_p90 > 1.5:
            add("FAIL", scope, f"p90 agent time {c_p90 / b_p90:.2f}× baseline (> 1.5×)")

        b_med, c_med = block.get("median_agent_seconds"), stats["median_agent_seconds"]
        if b_med and c_med is not None and 1.10 <= c_med / b_med <= 1.25:
            add("WARN", scope, f"median agent time {c_med / b_med:.2f}× baseline (1.10–1.25×)")

        metrics[scope].update({
            "tokens_per_solved": {"baseline": b_tps, "candidate": c_tps, "ratio": tps_ratio},
            "paired_token_ratio": paired,
            "fresh_tokens_per_solved": {"baseline": b_fresh, "candidate": c_fresh, "ratio": fresh_ratio},
            "est_cost_per_solved": {"baseline": b_cost, "candidate": c_cost, "ratio": cost_ratio},
            "timeout_rate": {"baseline": b_timeout, "candidate": c_timeout},
            "contaminated": {
                "baseline": block.get("contaminated_trials") or 0,
                "candidate": len(contaminated),
            },
            "clean_score": stats.get("clean_score"),
        })

    base_contam = sum((base[scope].get("contaminated_trials") or 0) for scope in ("tb2", "authored"))
    if base_contam:
        add("WARN", "baseline",
            f"baseline contains {base_contam} contaminated trial(s) — its rates may include fetched solutions")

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
        add("WARN", "overall", f"overall Δ {cmp_o['delta'] * 100:+.1f} pts "
                               f"(McNemar p={cmp_o['p']:.3f}, not significant)")
    return checks, metrics, confirm_cells


# --- output ------------------------------------------------------------------

def print_report(baseline_path: Path, base: dict, meta: dict, version: str,
                 core_arm_name: str, auth_name: str, metrics: dict, checks: list[dict],
                 confirm: dict | None, status: str, message: str) -> None:
    print(f"moca {INSTRUMENT} regression gate — candidate moca {version}")
    print(f"baseline: {baseline_path} (moca {base.get('version')}, set {base.get('set_at')})")
    print(f"policy:   model={meta['model']} · effort={meta['effort']} · web_policy={meta['web_policy']}")
    print(f"core:     {core_arm_name}")
    print(f"authored: {auth_name}")
    if metrics:
        print(f"\n{'scope':<10} {'baseline':>10} {'candidate':>10} {'Δ pts':>8}  "
              f"{'95 % CI (Δ, pts)':<20} {'McNemar p':>10}")
        for scope in ("tb2", "authored", "overall"):
            m = metrics[scope]
            lo, hi = m["ci"]
            print(f"{scope:<10} {fmt_pct(m['baseline_score']):>10} {fmt_pct(m['candidate_score']):>10} "
                  f"{m['delta'] * 100:>+8.1f}  [{lo * 100:>+6.1f}, {hi * 100:>+6.1f}]    {m['p']:>10.3f}")
        print("\nefficiency & integrity (candidate vs baseline):")
        print(f"  {'scope':<10} {'metric':<28} {'baseline':>12} {'candidate':>12} {'ratio':>10}")
        for scope in ("tb2", "authored"):
            m = metrics[scope]
            tps = m["tokens_per_solved"]
            print(f"  {scope:<10} {'tokens/solved':<28} {fmt_tok(tps['baseline']):>12} "
                  f"{fmt_tok(tps['candidate']):>12} {fmt_ratio(tps['ratio']):>10}")
            paired = m["paired_token_ratio"]
            if paired:
                lo, hi = paired["ci"]
                print(f"  {'':<10} {'paired per-task median tok':<28} {'—':>12} {'—':>12} "
                      f"{paired['ratio']:>9.2f}× [{lo:.2f}, {hi:.2f}]")
            fresh = m["fresh_tokens_per_solved"]
            print(f"  {'':<10} {'fresh input tokens/solved':<28} {fmt_tok(fresh['baseline']):>12} "
                  f"{fmt_tok(fresh['candidate']):>12} {fmt_ratio(fresh['ratio']):>10}")
            cost = m["est_cost_per_solved"]
            print(f"  {'':<10} {'estimated $/solved':<28} {fmt_money(cost['baseline']):>12} "
                  f"{fmt_money(cost['candidate']):>12} {fmt_ratio(cost['ratio']):>10}")
            timeout = m["timeout_rate"]
            print(f"  {'':<10} {'timeout rate':<28} {fmt_pct(timeout['baseline']):>12} "
                  f"{fmt_pct(timeout['candidate']):>12} {'':>10}")
            contam = m["contaminated"]
            print(f"  {'':<10} {'contaminated trials':<28} {contam['baseline']:>12} "
                  f"{contam['candidate']:>12} {'':>10}")
    if checks:
        print("\nfindings:")
        for c in checks:
            print(f"  [{c['level']}] {c['scope']}: {c['message']}")
    else:
        print("\nfindings: none")
    if confirm:
        print("\nStage-2 confirmation (CONFIRM_NEEDED): re-run the flagged signal cells with +7 attempts:")
        print(f"  {confirm['command']}")
        print("then re-gate with the pooled candidate:")
        print(f"  {confirm['regate']}")
    print(f"\nREGRESSION GATE: {status} — {message}")


# --- CLI ---------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="moca core-v2 + authored-v1 release regression gate (two-stage).")
    ap.add_argument("jobs", nargs="*",
                    help="<core-job[+core-job…]> <authored-job>")
    ap.add_argument("--baseline", default=str(BASELINE))
    ap.add_argument("--update-baseline", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--jobs-dir", default=str(DEFAULT_JOBS))
    ap.add_argument("--core-list", default="docs/tb2-core-v2.txt")
    args = ap.parse_args(argv)

    if len(args.jobs) != 2:
        fail("a release gate needs exactly two slots: <core-job[+core-job…]> <authored-job> (D12)")
    jobs_dir = Path(args.jobs_dir)
    core_pool = read_pool(args.jobs[0], jobs_dir, "core")
    auth_pool = read_pool(args.jobs[1], jobs_dir, "authored")
    if len(auth_pool) != 1:
        fail("the authored slot takes one cab-authored-* job (pooling is supported on the core slot only)")
    auth_job = auth_pool[0]
    all_jobs = [*core_pool, auth_job]

    for job in all_jobs:
        if not job["rows"]:
            fail(f"job {job['name']} has no trials")
        if {r["agent"] for r in job["rows"]} != {"moca"}:
            fail(f"job {job['name']} is not a moca job")

    all_rows = [r for job in all_jobs for r in job["rows"]]
    versions = {r.get("version") for r in all_rows}
    models = {r.get("model") for r in all_rows}
    if len(versions) != 1:
        fail(f"jobs disagree on the moca version: {sorted(versions)}")
    if len(models) != 1:
        fail(f"jobs disagree on the model: {sorted(models)}")
    version = next(iter(versions))
    model = next(iter(models))

    present = [((job["manifest"].get("repo") or {}).get("commit")) for job in all_jobs]
    present = [c for c in present if c]
    if len(set(present)) != 1 and present:
        fail(f"jobs came from different repo commits "
             f"({', '.join(c[:7] for c in sorted(set(present)))})")
    repo_commit = present[0] if present else None

    metas = [launch_meta(job, model) for job in all_jobs]
    for field in ("effort", "web_policy"):
        values = {m[field] for m in metas}
        if len(values) != 1:
            fail(f"jobs disagree on {field}: {sorted(str(v) for v in values)}")
    meta = metas[0]

    core_tasks = pool_tasks(core_pool, "core")
    auth_tasks = pool_tasks(auth_pool, "authored")
    core_sha = sha256_json(sorted(core_tasks))
    auth_sha = sha256_json(sorted(auth_tasks))
    core_arm_name = "+".join(j["name"] for j in core_pool)
    task_side = br.task_side_tasks(REPO)
    core_arm, core_cells, core_stats = arm_from_rows(
        [r for j in core_pool for r in j["rows"]], "tb2", core_arm_name, version, model, task_side)
    auth_arm, auth_cells, auth_stats = arm_from_rows(
        auth_job["rows"], "authored", auth_job["name"], version, model, task_side)
    merged = ca.merge_arm_cells([core_arm, auth_arm], task_side)
    overall_stats = ca.arm_stats(merged, merged["cells"], task_side)

    baseline_path = Path(args.baseline)
    if not baseline_path.is_absolute():
        baseline_path = REPO / baseline_path

    if args.update_baseline:
        unfinished = [j["name"] for j in all_jobs if not j["finished"]]
        if unfinished:
            fail(f"cannot seed a baseline from unfinished job(s): {', '.join(unfinished)}")
        for field in ("effort", "web_policy"):
            if not meta.get(field):
                fail(f"cannot seed a baseline: the job(s) do not record {field} — launch through "
                     f"bench.sh so the manifest knobs are written")
        core_list_path = Path(args.core_list)
        if not core_list_path.is_absolute():
            core_list_path = REPO / core_list_path
        roles = read_roles(core_list_path)
        if set(roles) != core_tasks:
            missing_role = sorted(core_tasks - set(roles))
            extra_role = sorted(set(roles) - core_tasks)
            fail(f"core list {core_list_path} does not match the job's tasks "
                 f"(no role: {missing_role or '—'}; not in job: {extra_role or '—'})")
        seed_cells = baseline_cells(core_cells)
        short = sorted(t for t, c in seed_cells.items() if c["attempts"] < BASELINE_MIN_K)
        if short:
            detail = ", ".join(f"{t} {seed_cells[t]['attempts']}/{BASELINE_MIN_K}" for t in short[:6])
            fail(f"core baseline needs k >= {BASELINE_MIN_K} per cell (run N_ATTEMPTS={BASELINE_MIN_K} "
                 f"or pool two k=3 jobs core1+core2); short: {detail}")
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": SCHEMA,
            "instrument": INSTRUMENT,
            "core_list": str(args.core_list),
            "version": version,
            "set_at": now(),
            "repo_commit": repo_commit,
            "model": meta["model"],
            "effort": meta["effort"],
            "web_policy": meta["web_policy"],
            "core_jobs": [j["name"] for j in core_pool],
            "authored_job": auth_job["name"],
            "tb2": instrument_block(core_pool, core_tasks, roles, core_sha, core_stats, core_cells),
            "authored": instrument_block(auth_pool, auth_tasks, None, auth_sha, auth_stats, auth_cells),
            "overall": {"score": overall_stats["score"], "ci": list(overall_stats["ci"])},
        }
        baseline_path.write_text(json.dumps(payload, indent=2) + "\n")
        print(f"regress: baseline written → {baseline_path} (moca {version}; "
              f"tb2 {fmt_pct(core_stats['score'])}, authored {fmt_pct(auth_stats['score'])}, "
              f"overall {fmt_pct(overall_stats['score'])}, "
              f"k_min {min((c['attempts'] for c in seed_cells.values()), default=0)})")
        return 0

    if not baseline_path.is_file():
        fail(f"no baseline at {baseline_path} — seed it with --update-baseline on an accepted release")
    try:
        base = json.loads(baseline_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read baseline {baseline_path}: {exc}")
    if base.get("schema") != SCHEMA:
        fail(f"baseline schema {base.get('schema')!r} is not {SCHEMA} — the core-v1 baseline "
             f"(schema 1, k=3) cannot gate {INSTRUMENT}; seed a k >= {BASELINE_MIN_K} schema-2 "
             f"baseline with --update-baseline")
    if (base.get("instrument") or INSTRUMENT) != INSTRUMENT:
        fail(f"baseline instrument {base.get('instrument')!r} is not {INSTRUMENT!r} — refusing")
    for key in ("tb2", "authored", "overall"):
        if key not in base:
            fail(f"baseline {baseline_path} lacks a {key!r} block — regenerate it with --update-baseline")
    for field in ("model", "effort", "web_policy"):
        b_val = base.get(field)
        c_val = meta.get(field)
        if b_val is None:
            fail(f"baseline lacks {field!r} — re-seed a schema-2 baseline")
        if b_val != c_val:
            fail(f"{field} differs from baseline (baseline {b_val!r} vs candidate {c_val!r}) — refusing")
    base_tasks = set((base.get("tb2") or {}).get("tasks") or [])
    if core_sha != (base.get("tb2") or {}).get("list_sha") or core_tasks != base_tasks:
        fail(f"TB2 task list differs from baseline "
             f"(baseline {base.get('tb2', {}).get('list_sha')} vs candidate {core_sha}) — refusing")
    base_auth_tasks = set((base.get("authored") or {}).get("tasks") or [])
    if auth_sha != (base.get("authored") or {}).get("list_sha") or auth_tasks != base_auth_tasks:
        fail(f"authored task list differs from baseline "
             f"(baseline {base.get('authored', {}).get('list_sha')} vs candidate {auth_sha}) — refusing")
    roles = (base.get("tb2") or {}).get("roles")
    if not isinstance(roles, dict) or set(roles) != core_tasks:
        fail(f"baseline lacks role annotations for the {len(core_tasks)} TB2 cells — re-seed with --update-baseline")
    bad_roles = {t: r for t, r in roles.items() if r not in ROLES}
    if bad_roles:
        fail(f"baseline has invalid role(s): {bad_roles}")

    progress: list[dict] = []
    for job in all_jobs:
        if not job["finished"]:
            scope = "tb2" if job["role"] == "core" else "authored"
            progress.append({"level": "FAIL", "scope": scope,
                             "message": f"{job['name']} is not finished (no finished_at)"})
    if progress:
        checks, metrics, confirm_cells = progress, {}, []
        status, exit_code = "FAIL", 1
    else:
        checks, metrics, confirm_cells = gate_checks(
            base, roles, core_cells, core_stats, auth_cells, auth_stats, overall_stats,
            [r for j in core_pool for r in j["rows"]], auth_job["rows"])
        levels = {c["level"] for c in checks}
        if "FAIL" in levels:
            status, exit_code = "FAIL", 1
        elif "CONFIRM_NEEDED" in levels:
            status, exit_code = "CONFIRM_NEEDED", 3
        elif "WARN" in levels:
            status, exit_code = "WARN", 0
        else:
            status, exit_code = "PASS", 0

    confirm = None
    if confirm_cells:
        flagged = ",".join(confirm_cells)
        confirm = {
            "cells": confirm_cells,
            "command": (f"TASK_NAMES={flagged} N_ATTEMPTS={STAGE2_ATTEMPTS} AGENTS=moca "
                        f"JOB_LABEL={version}-core2-confirm ./scripts/bench.sh run core"),
            "regate": (f'python3 scripts/regress.py "{core_arm_name}+<confirm-job>" '
                       f"{auth_job['name']} --baseline {args.baseline}"),
        }

    if status == "PASS":
        message = "no regression detected at core-v2 resolution (~20 pts)"
    elif status == "CONFIRM_NEEDED":
        message = (f"{len(confirm_cells)} signal cell(s) need Stage-2 confirmation: "
                   f"{', '.join(confirm_cells)}")
    else:
        n_fail = sum(1 for c in checks if c["level"] == "FAIL")
        n_warn = sum(1 for c in checks if c["level"] == "WARN")
        n_confirm = sum(1 for c in checks if c["level"] == "CONFIRM_NEEDED")
        message = f"{n_fail} FAIL / {n_warn} WARN" + (f" / {n_confirm} CONFIRM_NEEDED" if n_confirm else "")

    if args.json:
        print(json.dumps({
            "status": status,
            "exit": exit_code,
            "instrument": INSTRUMENT,
            "version": version,
            "baseline": str(baseline_path),
            "baseline_version": base.get("version"),
            "core_job": core_arm_name,
            "core_jobs": [j["name"] for j in core_pool],
            "authored_job": auth_job["name"],
            "policy": meta,
            "metrics": metrics,
            "checks": checks,
            "confirm": confirm,
            "message": message,
        }, indent=2))
        return exit_code

    print_report(baseline_path, base, meta, version, core_arm_name, auth_job["name"],
                 metrics, checks, confirm, status, message)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
