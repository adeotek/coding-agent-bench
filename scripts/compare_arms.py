#!/usr/bin/env python3
"""Compare single-agent benchmark arms from results/jobs — tables and SVG charts.

An arm is one Harbor job that ran one agent (the bench's five-arm comparison
rounds launch one job per arm so each arm has its own manifest). Pairing is
by task: every arm ran the same cells, so a per-cell rate difference cancels
task difficulty, and the 95 % CI comes from a task-cluster bootstrap with a
fixed seed. Cells listed in docs/task-side.json are excluded from every score
(they have a demonstrated verifier defect); cells the watch list dropped never
ran at all.

Usage
-----
  scripts/compare_arms.py moca-off=<job> moca-on=<job> \
      pi=<job> opencode=<job> hermes=<job> [--out=<file.md>] [--charts=<dir>] [--iters=N] [--seed=N]
      [--delta-equiv=0.05]

`--out` writes the generated markdown section (tables + chart links) to a file;
without it the section is printed. `--charts` writes the SVG files there
(default docs/charts). Scores are TB2-only — every benchmark arm is Terminal-Bench
2.0 cells; the authored arm was dropped 2026-12-26. Everything is stdlib
and deterministic: same store, same output.
"""
from __future__ import annotations

import importlib.util
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
JOBS = REPO / "results" / "jobs"
SEED = 20261217
ITERS = 2000
PERM_ITERS = 20000  # paired sign-flip permutation draws (primary correctness test)

_spec = importlib.util.spec_from_file_location("bench_report", REPO / "scripts" / "bench_report.py")
assert _spec and _spec.loader
br = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(br)


# --- statistics (stdlib, deterministic) --------------------------------------

def percentile(sorted_xs: list[float], q: float) -> float:
    if not sorted_xs:
        return 0.0
    pos = q * (len(sorted_xs) - 1)
    lo, hi = int(pos), min(int(pos) + 1, len(sorted_xs) - 1)
    return sorted_xs[lo] + (sorted_xs[hi] - sorted_xs[lo]) * (pos - lo)


def median(xs: list[float]) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def boot_ci(values: list[float], iters: int | None = None, seed: int | None = None) -> tuple[float, float]:
    """Percentile CI of the mean, resampling the list's elements (cells/tasks)."""
    if not values:
        return (0.0, 0.0)
    rng = random.Random(SEED if seed is None else seed)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(ITERS if iters is None else iters))
    return (percentile(means, 0.025), percentile(means, 0.975))


def boot_ratio_ci(pairs: list[tuple[float, float]], iters: int | None = None, seed: int | None = None) -> tuple[float, float]:
    """CI of sum(num)/sum(den) over cells, resampling cells with replacement."""
    usable = [(a, b) for a, b in pairs if b > 0]
    if not usable:
        return (0.0, 0.0)
    rng = random.Random(SEED if seed is None else seed)
    n = len(usable)
    out = []
    for _ in range(ITERS if iters is None else iters):
        num = den = 0.0
        for _ in range(n):
            a, b = usable[rng.randrange(n)]
            num += a
            den += b
        out.append(num / den if den else 0.0)
    out.sort()
    return (percentile(out, 0.025), percentile(out, 0.975))


def mcnemar_exact(a_only: int, b_only: int) -> float:
    from math import comb

    n = a_only + b_only
    if n == 0:
        return 1.0
    tail = sum(comb(n, i) for i in range(min(a_only, b_only) + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def permutation_p(diffs: list[float], iters: int | None = None, seed: int | None = None) -> float:
    """Two-sided paired sign-flip permutation p on per-cell rate differences.

    Statistic |mean(diffs)|; each draw flips each cell difference's sign independently
    (the null: the two arms are exchangeable on every cell). Monte-Carlo with a fixed seed
    (the +1 correction keeps p > 0). Primary correctness test since full-v3 (prereg-full-v3).
    """
    if not diffs:
        return 1.0
    n = len(diffs)
    obs = abs(sum(diffs)) / n
    if obs == 0.0:
        return 1.0
    rng = random.Random(SEED if seed is None else seed)
    m = PERM_ITERS if iters is None else iters
    extreme = 0
    for _ in range(m):
        s = 0.0
        for d in diffs:
            s += d if rng.random() < 0.5 else -d
        if abs(s) / n >= obs - 1e-12:
            extreme += 1
    return (extreme + 1) / (m + 1)


def hierarchical_ci(task_attempts: list[tuple[list[float], list[float]]], iters: int | None = None,
                    seed: int | None = None) -> tuple[float, float]:
    """Two-level bootstrap of the paired mean cell-rate delta: resample tasks, then the
    scored attempts inside each sampled task (sensitivity check; not a verdict input)."""
    usable = [(a, b) for a, b in task_attempts if a and b]
    if not usable:
        return (0.0, 0.0)
    rng = random.Random(SEED if seed is None else seed)
    n = len(usable)
    out = []
    for _ in range(ITERS if iters is None else iters):
        total = 0.0
        for _ in range(n):
            a, b = usable[rng.randrange(n)]
            ra = sum(a[rng.randrange(len(a))] for _ in range(len(a))) / len(a)
            rb = sum(b[rng.randrange(len(b))] for _ in range(len(b))) / len(b)
            total += ra - rb
        out.append(total / n)
    out.sort()
    return (percentile(out, 0.025), percentile(out, 0.975))


# --- verdicts (one definition for compare_arms and the site) -----------------

DELTA_EQUIVALENCE = 0.05  # pre-registered: correctness |Δ| ≤ 5 pts counts as on par


def verdict(delta: float, lo: float, hi: float, p: float, delta_equiv: float = DELTA_EQUIVALENCE) -> str:
    """better/worse = significant difference on the house bar; on par = CI inside ±δ; else undetermined.

    The house bar (v2, full-v3): a difference needs the 95 % CI clear of zero AND the paired
    sign-flip permutation p on per-cell rate differences < 0.10. Exact McNemar on majority
    flips is a secondary diagnostic only (passed here before v2; kept for history).
    """
    if (lo > 0 or hi < 0) and p < 0.10:
        return "better" if delta > 0 else "worse"
    if lo >= -delta_equiv and hi <= delta_equiv:
        return "on par"
    return "undetermined"


def verdict_label(call: str, delta_equiv: float = DELTA_EQUIVALENCE) -> str:
    if call == "on par":
        return f"on par (±{delta_equiv * 100:g} pts)"
    if call == "undetermined":
        return "undetermined (underpowered)"
    return call


def ratio_verdict(ratio: float, lo: float, hi: float, margin: float = 0.20) -> str:
    """Ratio call: CI clear of 1 and ≥ margin separation → better (ratio < 1) or worse (ratio > 1);
    otherwise undetermined. Used for the speed and token axes (no equivalence band on ratios)."""
    if (lo > 1.0 or hi < 1.0) and round(abs(ratio - 1.0), 9) >= margin:
        return "better" if ratio < 1.0 else "worse"
    return "undetermined"


# --- loading -----------------------------------------------------------------

def load_arms(pairs: list[tuple[str, str]]) -> tuple[list[dict], dict[str, str]]:
    """`label=job` or `label=job1+job2` (a pool: e.g. an arm's main job plus its
    supplementary top-up job for under-measured cells)."""
    task_side = br.task_side_tasks(REPO)
    arms = []
    for label, job_spec in pairs:
        job_names = [j for j in job_spec.split("+") if j]
        rows: list[dict] = []
        for job_name in job_names:
            job = br.load_job(JOBS, job_name)
            if not job["rows"]:
                sys.exit(f"compare_arms: job {job_name} has no trials")
            agents = {r["agent"] for r in job["rows"]}
            if len(agents) != 1:
                sys.exit(f"compare_arms: job {job_name} ran {sorted(agents)} — expected a single-agent job")
            datasets = (job.get("config") or {}).get("datasets") or [{}]
            if any("path" in (d or {}) for d in datasets):
                sys.exit(f"compare_arms: job {job_name} is a LOCAL dataset job — local cells are not "
                         "benchmark arms (the authored arm was dropped 2026-12-26)")
            for row in job["rows"]:
                row["_job"] = job_name
                rows.append(row)
        first = rows[0]
        if len({r["agent"] for r in rows}) != 1 or len({r.get("version") for r in rows}) != 1 \
                or len({r.get("model") for r in rows}) != 1:
            sys.exit(f"compare_arms: pooled jobs for {label} disagree on agent/version/model")
        arms.append(
            {
                "label": label,
                "job": "+".join(job_names),
                "agent": first["agent"],
                "version": first.get("version"),
                "model": first.get("model"),
                "rows": rows,
                "job_dir": JOBS / job_names[0],
            }
        )
    return arms, task_side


def cells_of(arm: dict, task_side: dict[str, str]) -> dict[str, dict]:
    """task -> {rows, scoreable, rates(list of 1/0 for scored attempts), no_verdict, ...}"""
    out: dict[str, dict] = {}
    for row in arm["rows"]:
        task = row["task"]
        cell = out.setdefault(task, {"rows": [], "scoreable": task not in task_side, "rates": [], "no_verdict": 0})
        cell["rows"].append(row)
        v = br.verdict(row)
        if v == "?":
            cell["no_verdict"] += 1
        else:
            cell["rates"].append(1.0 if v == "P" else 0.0)
    for cell in out.values():
        cell["rate"] = (sum(cell["rates"]) / len(cell["rates"])) if cell["rates"] else None
        cell["attempts"] = len(cell["rows"])
    return out


def credit_totals(arm: dict) -> tuple[int, int]:
    passed = total = 0
    for row in arm["rows"]:
        c = br.credit_of(JOBS, row.get("_job") or arm["job"], row["trial"])
        if c and c["total"]:
            passed += c["passed"]
            total += c["total"]
    return passed, total


def arm_stats(arm: dict, cells: dict[str, dict], task_side: dict[str, str]) -> dict:
    scored_cells = [t for t, c in cells.items() if c["scoreable"]]
    rates = [cells[t]["rate"] for t in scored_cells if cells[t]["rate"] is not None]
    attempts = sum(len(cells[t]["rates"]) for t in scored_cells)
    solved = sum(sum(cells[t]["rates"]) for t in scored_cells)
    lo, hi = boot_ci(rates)
    wlo, whi = br.wilson(int(solved), attempts) if attempts else (0.0, 0.0)
    # Pre-registered score: the mean of the per-cell pass rates (cells with no
    # verdict at all are dropped from their own cell's denominator, never scored
    # as failures). With equal attempts per cell it equals solved/attempts.
    score = (sum(rates) / len(rates)) if rates else 0.0

    rows = [r for c in cells.values() if c["scoreable"] for r in c["rows"]]
    secs = [r["agent_seconds"] for r in rows if r.get("agent_seconds") is not None]
    secs_sorted = sorted(secs)
    exc = Counter(r.get("exception") for r in rows if r.get("exception"))

    in_tok = sum(r.get("input_tokens") or 0 for r in rows)
    cache_tok = sum(r.get("cache_tokens") or 0 for r in rows)
    out_tok = sum(r.get("output_tokens") or 0 for r in rows)
    costs = [r.get("cost_usd") or 0.0 for r in rows]
    tok_rows = [r for r in rows if (r.get("input_tokens") or 0) + (r.get("output_tokens") or 0) > 0]
    cost_reported_complete = bool(tok_rows) and all((r.get("cost_usd") or 0.0) > 0 for r in tok_rows)
    est_costs = [
        r["est_cost_usd"]
        if r.get("est_cost_usd") is not None
        else br.estimate_cost_usd(
            r.get("model"),
            r.get("input_tokens") or 0,
            r.get("cache_tokens") or 0,
            r.get("output_tokens") or 0,
        )
        for r in rows
    ]
    est_cost_total = sum(est_costs) if (rows and all(c is not None for c in est_costs)) else None
    toks_per_trial = sorted(((r.get("input_tokens") or 0) + (r.get("output_tokens") or 0)) for r in rows)

    passed, tests = credit_totals(arm)
    solved_int = int(round(solved))
    failed_rows = [r for c in cells.values() if c["scoreable"] for r in c["rows"] if br.verdict(r) == "F"]
    tokens_on_failed = sum((r.get("input_tokens") or 0) + (r.get("output_tokens") or 0) for r in failed_rows)
    mixed_cells = sum(1 for t in scored_cells if cells[t]["rate"] is not None and 0 < cells[t]["rate"] < 1)
    consistent_cells = sum(1 for t in scored_cells if cells[t]["rate"] == 1)
    maybe_cells = sum(1 for t in scored_cells if cells[t]["rate"] is not None and cells[t]["rate"] > 0)
    contaminated_trials = sum(1 for r in rows if r.get("contaminated"))
    # telemetry integrity: scored trials that recorded no tokens at all (a
    # timeout killed before the session was captured, or an install crash) and
    # legacy rows whose completion total excludes the reasoning they billed.
    zero_token_scored = [
        r for r in rows
        if (r.get("input_tokens") or 0) == 0 and (r.get("output_tokens") or 0) == 0
        and br.verdict(r) != "?"
    ]
    zero_token_timeouts = [
        r for r in zero_token_scored if r.get("exception") == "AgentTimeoutError"
    ]
    reasoning_underreported = [
        r for r in rows
        if r.get("reasoning_tokens") is not None
        and (r.get("output_tokens") or 0) < (r.get("reasoning_tokens") or 0)
    ]
    clean_rates: list[float] = []
    clean_solved = 0
    clean_attempts = 0
    for t in scored_cells:
        c_rows = [r for r in cells[t]["rows"] if not r.get("contaminated") and r.get("reward") is not None]
        if not c_rows:
            continue
        k_clean = sum(1 for r in c_rows if br.verdict(r) == "P")
        clean_solved += k_clean
        clean_attempts += len(c_rows)
        clean_rates.append(k_clean / len(c_rows))
    clean_score = (sum(clean_rates) / len(clean_rates)) if clean_rates else None
    return {
        "label": arm["label"],
        "job": arm["job"],
        "agent": arm["agent"],
        "version": arm["version"],
        "model": arm["model"],
        "cells": len(scored_cells),
        "all_cells": len(cells),
        "attempts": attempts,
        "solved": solved_int,
        "score": score,
        "ci": (lo, hi),
        "wilson": (wlo, whi),
        "no_verdict": sum(c["no_verdict"] for c in cells.values() if c["scoreable"]),
        "exceptions": exc,
        "credit_passed": passed,
        "credit_total": tests,
        "credit": (passed / tests) if tests else None,
        "median_agent_seconds": median(secs),
        "mean_agent_seconds": (sum(secs) / len(secs)) if secs else 0.0,
        "p90_agent_seconds": percentile(secs_sorted, 0.9),
        "minutes_per_solved": (sum(secs) / 60.0 / solved_int) if solved_int else None,
        "input_tokens": in_tok,
        "cache_tokens": cache_tok,
        "cache_hit_rate": (cache_tok / in_tok) if in_tok > 0 else None,
        "output_tokens": out_tok,
        "tokens_per_solved": ((in_tok + out_tok) / solved_int) if solved_int else None,
        "output_per_solved": (out_tok / solved_int) if solved_int else None,
        "median_tokens_per_trial": median(toks_per_trial),
        "cost_usd": sum(costs),
        "cost_per_solved": (sum(costs) / solved_int) if solved_int and sum(costs) > 0 else None,
        "cost_reported_complete": cost_reported_complete,
        "est_cost_usd": est_cost_total,
        "est_cost_per_solved": (est_cost_total / solved_int) if (solved_int and est_cost_total is not None) else None,
        "trial_count": len(rows),
        # reliability + failure-burn view (arm_stats contract, D11/prereg-core-v1)
        "fresh_input_tokens": max(in_tok - cache_tok, 0),
        "tokens_on_failed_trials": tokens_on_failed,
        "mixed_cells": mixed_cells,
        "consistent_cells": consistent_cells,
        "maybe_cells": maybe_cells,
        "flake_ratio": (mixed_cells / len(scored_cells)) if scored_cells else 0.0,
        # integrity audit (Phase 0)
        "contaminated_trials": contaminated_trials,
        "clean_solved": clean_solved,
        "clean_attempts": clean_attempts,
        "clean_score": clean_score,
        # telemetry audit: zero-token scored trials (timeouts are the common cause)
        "zero_token_scored_trials": len(zero_token_scored),
        "zero_token_timeouts": len(zero_token_timeouts),
        "reasoning_underreported_trials": len(reasoning_underreported),
    }


def pair_outcomes(arms: list[dict], cells_by_arm: dict[str, dict[str, dict]], task_side: dict[str, str]):
    """Pairwise correctness + token + speed comparisons over shared scoreable cells."""
    labels = [a["label"] for a in arms]
    shared = None
    for label in labels:
        tasks = {t for t, c in cells_by_arm[label].items() if c["scoreable"] and c["rate"] is not None}
        shared = tasks if shared is None else (shared & tasks)
    shared = sorted(shared or [])

    correctness = []
    for i, la in enumerate(labels):
        for lb in labels[i + 1 :]:
            deltas, task_attempts, a_only, b_only = [], [], 0, 0
            for t in shared:
                ca, cb = cells_by_arm[la][t], cells_by_arm[lb][t]
                ra, rb = ca["rate"], cb["rate"]
                deltas.append(ra - rb)
                task_attempts.append((ca["rates"], cb["rates"]))
                if ra >= 0.5 and rb < 0.5:
                    a_only += 1
                elif rb >= 0.5 and ra < 0.5:
                    b_only += 1
            lo, hi = boot_ci(deltas)
            h_lo, h_hi = hierarchical_ci(task_attempts)
            correctness.append(
                {
                    "a": la,
                    "b": lb,
                    "n": len(deltas),
                    "delta": sum(deltas) / len(deltas) if deltas else 0.0,
                    "lo": lo,
                    "hi": hi,
                    "hier_lo": h_lo,
                    "hier_hi": h_hi,
                    "a_only": a_only,
                    "b_only": b_only,
                    "p": permutation_p(deltas),
                    "mcnemar_p": mcnemar_exact(a_only, b_only),
                }
            )

    token_ratios, speed_ratios = [], []
    for i, la in enumerate(labels):
        for lb in labels[i + 1 :]:
            tok_pairs, out_pairs, sec_pairs = [], [], []
            for t in shared:
                ca, cb = cells_by_arm[la][t], cells_by_arm[lb][t]
                ta = sum((r.get("input_tokens") or 0) + (r.get("output_tokens") or 0) for r in ca["rows"])
                tb = sum((r.get("input_tokens") or 0) + (r.get("output_tokens") or 0) for r in cb["rows"])
                oa = sum((r.get("output_tokens") or 0) for r in ca["rows"])
                ob = sum((r.get("output_tokens") or 0) for r in cb["rows"])
                sa = [r["agent_seconds"] for r in ca["rows"] if r.get("agent_seconds") is not None]
                sb = [r["agent_seconds"] for r in cb["rows"] if r.get("agent_seconds") is not None]
                tok_pairs.append((tb, ta))
                out_pairs.append((ob, oa))
                sec_pairs.append((median(sb), median(sa)))
            if tok_pairs:
                lo, hi = boot_ratio_ci(tok_pairs)
                total_b = sum(x for x, _ in tok_pairs)
                total_a = sum(y for _, y in tok_pairs)
                token_ratios.append(
                    {
                        "a": la,
                        "b": lb,
                        "ratio": total_b / total_a if total_a else 0.0,
                        "lo": lo,
                        "hi": hi,
                    }
                )
                lo, hi = boot_ratio_ci(out_pairs)
                total_b = sum(x for x, _ in out_pairs)
                total_a = sum(y for _, y in out_pairs)
                token_ratios.append(
                    {
                        "a": la,
                        "b": lb,
                        "ratio": total_b / total_a if total_a else 0.0,
                        "lo": lo,
                        "hi": hi,
                        "metric": "output",
                    }
                )
                lo, hi = boot_ratio_ci(sec_pairs)
                total_b = sum(x for x, _ in sec_pairs)
                total_a = sum(y for _, y in sec_pairs)
                speed_ratios.append(
                    {
                        "a": la,
                        "b": lb,
                        "ratio": total_b / total_a if total_a else 0.0,
                        "lo": lo,
                        "hi": hi,
                    }
                )
    return shared, correctness, token_ratios, speed_ratios


# --- SVG charts --------------------------------------------------------------

PALETTE = ["#2563eb", "#16a34a", "#dc2626", "#9333ea", "#ea580c", "#0891b2", "#4b5563"]


def _esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def _nice_max(v: float) -> float:
    if v <= 0:
        return 1.0
    exp = math.floor(math.log10(v))
    base = 10 ** exp
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if v <= m * base:
            return m * base
    return 10 * base


def svg_bar_chart(
    path: Path,
    title: str,
    subtitle: str,
    labels: list[str],
    series: list[dict],
    unit: str,
    y_max: float | None = None,
    stacked: bool = False,
) -> None:
    """Bar chart. `series` = [{"name", "values", "errors":[(lo,hi)]|None, "color"}].

    With stacked=True the series stack vertically (first at the bottom); errors
    belong to the first series' total (or are omitted).
    """
    W, H = 860, 420
    left, right, top, bottom = 64, 24, 64, 64
    plot_w, plot_h = W - left - right, H - top - bottom
    n = len(labels)
    slot = plot_w / max(n, 1)
    bar_w = min(72, slot * 0.62)
    totals = [sum(s["values"][i] for s in series) for i in range(n)] if stacked else [
        max(s["values"][i] for s in series) for i in range(n)
    ]
    raw_max = y_max if y_max is not None else _nice_max(max(totals + [0.0001]))
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="system-ui, sans-serif">',
        f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
        f'<text x="{left}" y="26" font-size="17" font-weight="600" fill="#111827">{_esc(title)}</text>',
        f'<text x="{left}" y="46" font-size="12" fill="#6b7280">{_esc(subtitle)}</text>',
    ]
    # y grid + ticks
    ticks = 5
    for i in range(ticks + 1):
        val = raw_max * i / ticks
        y = top + plot_h - plot_h * i / ticks
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{W - right}" y2="{y:.1f}" stroke="#e5e7eb" stroke-width="1"/>')
        label = f"{val:.2f}" if raw_max <= 3 else (f"{val:.1f}" if raw_max <= 30 else f"{val:,.0f}")
        out.append(f'<text x="{left - 8}" y="{y + 4:.1f}" font-size="11" fill="#6b7280" text-anchor="end">{label}</text>')
    out.append(f'<text x="14" y="{top + plot_h / 2:.0f}" font-size="11" fill="#6b7280" transform="rotate(-90 14 {top + plot_h / 2:.0f})" text-anchor="middle">{_esc(unit)}</text>')
    # bars
    for i, lab in enumerate(labels):
        cx = left + slot * i + slot / 2
        colour = series[0].get("color") if len(series) == 1 else None
        if stacked:
            base = top + plot_h
            for s in series:
                v = s["values"][i]
                h = plot_h * v / raw_max
                base -= h
                out.append(
                    f'<rect x="{cx - bar_w / 2:.1f}" y="{base:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="{s["color"]}" rx="2"/>'
                )
            top_val = totals[i]
            out.append(f'<text x="{cx:.1f}" y="{base - 6:.1f}" font-size="11" fill="#111827" text-anchor="middle">{top_val:,.2f} M</text>'
                       if unit.startswith("M") else
                       f'<text x="{cx:.1f}" y="{base - 6:.1f}" font-size="11" fill="#111827" text-anchor="middle">{top_val:,.2f}</text>')
            err = series[0].get("errors")
            if err:
                lo, hi = err[i]
                y_hi = top + plot_h - plot_h * hi / raw_max
                y_lo = top + plot_h - plot_h * lo / raw_max
                out.append(f'<line x1="{cx:.1f}" y1="{y_hi:.1f}" x2="{cx:.1f}" y2="{y_lo:.1f}" stroke="#111827" stroke-width="2"/>')
                out.append(f'<line x1="{cx - 7:.1f}" y1="{y_hi:.1f}" x2="{cx + 7:.1f}" y2="{y_hi:.1f}" stroke="#111827" stroke-width="2"/>')
                out.append(f'<line x1="{cx - 7:.1f}" y1="{y_lo:.1f}" x2="{cx + 7:.1f}" y2="{y_lo:.1f}" stroke="#111827" stroke-width="2"/>')
        else:
            for k, s in enumerate(series):
                v = s["values"][i]
                h = plot_h * v / raw_max
                y = top + plot_h - h
                colour = s.get("color") or PALETTE[i % len(PALETTE)]
                x = cx - bar_w / 2 if len(series) == 1 else cx - bar_w / 2 + k * (bar_w / len(series))
                w = bar_w if len(series) == 1 else bar_w / len(series)
                out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w - 1, 2):.1f}" height="{h:.1f}" fill="{colour}" rx="2"/>')
                err = s.get("errors")
                if err and err[i]:
                    lo, hi = err[i]
                    y_hi = top + plot_h - plot_h * hi / raw_max
                    y_lo = top + plot_h - plot_h * lo / raw_max
                    out.append(f'<line x1="{x + w / 2:.1f}" y1="{y_hi:.1f}" x2="{x + w / 2:.1f}" y2="{y_lo:.1f}" stroke="#111827" stroke-width="2"/>')
                    out.append(f'<line x1="{x + w / 2 - 6:.1f}" y1="{y_hi:.1f}" x2="{x + w / 2 + 6:.1f}" y2="{y_hi:.1f}" stroke="#111827" stroke-width="2"/>')
                    out.append(f'<line x1="{x + w / 2 - 6:.1f}" y1="{y_lo:.1f}" x2="{x + w / 2 + 6:.1f}" y2="{y_lo:.1f}" stroke="#111827" stroke-width="2"/>')
                if len(series) == 1:
                    suffix = unit if unit == "%" else f" {unit}"
                    out.append(f'<text x="{cx:.1f}" y="{y - 7:.1f}" font-size="11" fill="#111827" text-anchor="middle">{v:.1f}{_esc(suffix)}</text>')
        out.append(f'<text x="{cx:.1f}" y="{top + plot_h + 20}" font-size="12" fill="#111827" text-anchor="middle">{_esc(lab)}</text>')
    # legend for series (when >1)
    if len(series) > 1:
        lx = left
        for s in series:
            out.append(f'<rect x="{lx}" y="{H - 26}" width="12" height="12" fill="{s["color"]}" rx="2"/>')
            out.append(f'<text x="{lx + 17}" y="{H - 16}" font-size="11" fill="#374151">{_esc(s["name"])}</text>')
            lx += 24 + 7 * len(s["name"])
    out.append("</svg>")
    path.write_text("\n".join(out) + "\n")


def svg_heatmap(path: Path, title: str, subtitle: str, tasks: list[str], labels: list[str],
                rates: dict[tuple[str, str], float | None],
                texts: dict[tuple[str, str], str] | None = None) -> None:
    row_h, gap = 22, 2
    left, top, right = 240, 66, 24
    col_w = 74
    W = left + col_w * len(labels) + right
    H = top + row_h * len(tasks) + 46
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="system-ui, sans-serif">',
        f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
        f'<text x="16" y="26" font-size="17" font-weight="600" fill="#111827">{_esc(title)}</text>',
        f'<text x="16" y="46" font-size="12" fill="#6b7280">{_esc(subtitle)}</text>',
    ]
    for j, lab in enumerate(labels):
        out.append(f'<text x="{left + col_w * j + col_w / 2:.0f}" y="{top - 10}" font-size="11" font-weight="600" fill="#111827" text-anchor="middle">{_esc(lab)}</text>')
    for i, task in enumerate(tasks):
        y = top + row_h * i
        out.append(f'<text x="{left - 8}" y="{y + row_h - 7}" font-size="11" fill="#374151" text-anchor="end">{_esc(task)}</text>')
        for j, lab in enumerate(labels):
            r = rates.get((task, lab))
            if r is None:
                fill, txt = "#f3f4f6", "–"
            elif r >= 0.999:
                fill, txt = "#86efac", "3/3"
            elif r >= 0.66:
                fill, txt = "#bbf7d0", "2/3"
            elif r >= 0.33:
                fill, txt = "#fef08a", "1/3"
            else:
                fill, txt = "#fecaca", "0/3"
            if texts is not None:
                txt = texts.get((task, lab), txt)
            out.append(f'<rect x="{left + col_w * j + gap / 2:.0f}" y="{y + gap / 2:.0f}" width="{col_w - gap}" height="{row_h - gap}" fill="{fill}" rx="2"/>')
            out.append(f'<text x="{left + col_w * j + col_w / 2:.0f}" y="{y + row_h - 7}" font-size="10" fill="#374151" text-anchor="middle">{txt}</text>')
    out.append("</svg>")
    path.write_text("\n".join(out) + "\n")


# --- rendering ---------------------------------------------------------------

def fmt_money(x: float | None) -> str:
    return "—" if x is None else f"${x:.4f}"


def fmt_tok(x: float | None) -> str:
    if x is None:
        return "—"
    if x >= 1_000_000:
        return f"{x / 1_000_000:.2f} M"
    return f"{x / 1_000:.0f} k"


def telemetry_audit(stats_row: dict) -> str:
    """One-cell telemetry audit label for the tokens table."""
    bits = []
    timeouts = stats_row.get("zero_token_timeouts") or 0
    zero_scored = stats_row.get("zero_token_scored_trials") or 0
    legacy = stats_row.get("reasoning_underreported_trials") or 0
    if timeouts:
        bits.append(f"{timeouts} timeout 0-tok")
    other_zero = max(zero_scored - timeouts, 0)
    if other_zero:
        bits.append(f"{other_zero} scored 0-tok")
    if legacy:
        bits.append(f"{legacy} legacy out<reasoning")
    return "; ".join(bits) or "—"


def telemetry_warnings(stats: list[dict]) -> list[str]:
    """One warning sentence per arm with incomplete token telemetry."""
    warnings = []
    for s in stats:
        timeouts = s.get("zero_token_timeouts") or 0
        zero_scored = s.get("zero_token_scored_trials") or 0
        legacy = s.get("reasoning_underreported_trials") or 0
        if timeouts:
            warnings.append(
                f"**{s['label']}**: {timeouts} timeout trial(s) missing token telemetry "
                "(0 tokens recorded) — its token totals are a lower bound."
            )
        elif zero_scored:
            warnings.append(
                f"**{s['label']}**: {zero_scored} scored trial(s) recorded 0 tokens — "
                "its token totals are a lower bound."
            )
        if legacy:
            warnings.append(
                f"**{s['label']}**: {legacy} legacy trial(s) report `n_output_tokens < reasoning_tokens` "
                "(output excludes reasoning, adapter defect) — its output ratios are not apples-to-apples."
            )
    return warnings


def render_markdown(arms: list[dict], stats: list[dict], shared: list[str], correctness: list[dict],
                    token_ratios: list[dict], speed_ratios: list[dict], cells_by_arm: dict[str, dict],
                    charts: dict[str, Path], delta_equiv: float = DELTA_EQUIVALENCE) -> str:
    order = [s["label"] for s in stats]
    by_label = {s["label"]: s for s in stats}
    L: list[str] = []

    L.append("## Correctness\n")
    L.append("![Solve rate by arm](charts/comparison-correctness.svg)\n")
    L.append("| arm | agent | version | model | solved trials | trial rate (95 % Wilson) | score = mean of cell rates (task bootstrap 95 % CI) | no verdict | exceptions |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for s in stats:
        exc = ", ".join(f"{k} ×{v}" for k, v in sorted(s["exceptions"].items())) or "—"
        trial_rate = 100.0 * s["solved"] / s["attempts"] if s["attempts"] else 0.0
        L.append(
            f"| **{s['label']}** | {s['agent']} | {s['version']} | `{s['model']}` | {s['solved']}/{s['attempts']} "
            f"| {trial_rate:.1f} % ({s['wilson'][0] * 100:.0f}–{s['wilson'][1] * 100:.0f} %) "
            f"| {s['score'] * 100:.1f} % ({s['ci'][0] * 100:.1f}–{s['ci'][1] * 100:.1f} %) | {s['no_verdict']} | {exc} |"
        )
    L.append("")
    L.append(f"Scoreable cells: {len(shared)} (task-side cells excluded). Partial credit (tests passed / run): " +
             ", ".join(f"**{s['label']}** {100 * s['credit']:.1f} %" if s["credit"] is not None else f"**{s['label']}** —" for s in stats) + ".")
    if any(s.get("contaminated_trials") for s in stats):
        notes = []
        for s in stats:
            c_n = s.get("contaminated_trials") or 0
            if c_n:
                cs = f"{s['clean_score'] * 100:.1f} %" if s.get("clean_score") is not None else "—"
                notes.append(f"**{s['label']}** {c_n} flagged (clean score {cs})")
        L.append(f"\n> **Integrity audit (remote benchmark-solution fetches):** {'; '.join(notes)}.")
    L.append("")
    L.append("![Per-cell matrix](charts/comparison-matrix.svg)\n")
    L.append("| cell | " + " | ".join(order) + " |")
    L.append("|---|" + "---|" * len(order))
    for t in sorted(shared):
        row = []
        for lab in order:
            cell = cells_by_arm[lab].get(t)
            if cell is None:
                row.append("–")
            else:
                row.append(f"{int(round(sum(cell['rates'])))}/{cell['attempts']}")
        L.append(f"| `{t}` | " + " | ".join(row) + " |")
    L.append("")
    L.append("| pair | Δ (pts) | 95 % CI (task bootstrap) | hierarchical CI | permutation p | McNemar p (2°) | discordant (> / <) | reading |")
    L.append("|---|---|---|---|---|---|---|---|")
    for p in correctness:
        call = verdict_label(verdict(p["delta"], p["lo"], p["hi"], p["p"], delta_equiv), delta_equiv)
        L.append(
            f"| {p['a']} − {p['b']} | {p['delta'] * 100:+.1f} | {p['lo'] * 100:+.1f} … {p['hi'] * 100:+.1f} "
            f"| {p['hier_lo'] * 100:+.1f} … {p['hier_hi'] * 100:+.1f} "
            f"| {p['p']:.3f} | {p['mcnemar_p']:.3f} | {p['a_only']} / {p['b_only']} | {call} |"
        )
    L.append("")

    L.append("## Speed (agent phase)\n")
    L.append("![Speed by arm](charts/comparison-speed.svg)\n")
    L.append("| arm | median agent time | mean | p90 | agent-minutes per solved task |")
    L.append("|---|---|---|---|---|")
    for s in stats:
        mps = "—" if s["minutes_per_solved"] is None else f"{s['minutes_per_solved']:.1f} min"
        L.append(
            f"| **{s['label']}** | {s['median_agent_seconds'] / 60:.1f} min | {s['mean_agent_seconds'] / 60:.1f} min "
            f"| {s['p90_agent_seconds'] / 60:.1f} min | {mps} |"
        )
    L.append("")
    L.append("| pair | median-time ratio | 95 % CI (task bootstrap) | reading |")
    L.append("|---|---|---|---|")
    for r in speed_ratios:
        call = verdict_label(ratio_verdict(r["ratio"], r["lo"], r["hi"]))
        L.append(f"| {r['b']} ÷ {r['a']} | {r['ratio']:.2f}× | {r['lo']:.2f}–{r['hi']:.2f} | {call} |")
    L.append("")

    L.append("## Tokens and cost\n")
    L.append("![Tokens per solved task](charts/comparison-tokens.svg)\n")
    L.append("| arm | input tokens (incl. cache) | fresh in (cache %) | output tokens | tokens per solved task | output per solved | cost | $ / solved | telemetry audit |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for s in stats:
        cache_pct = f"{s['cache_hit_rate'] * 100:.1f} %" if s.get("cache_hit_rate") is not None else "—"
        complete_cost = s.get("cost_reported_complete", True)
        cost_txt = (
            fmt_money(s["cost_usd"])
            if complete_cost and (s.get("cost_usd") or 0) > 0
            else (f"~{fmt_money(s['est_cost_usd'])} est." if s.get("est_cost_usd") is not None else fmt_money(s["cost_usd"]))
        )
        cps_txt = (
            fmt_money(s["cost_per_solved"])
            if complete_cost and s.get("cost_per_solved") is not None
            else (f"~{fmt_money(s['est_cost_per_solved'])} est." if s.get("est_cost_per_solved") is not None else "—")
        )
        audit_txt = telemetry_audit(s)
        L.append(
            f"| **{s['label']}** | {fmt_tok(s['input_tokens'])} | {fmt_tok(s['fresh_input_tokens'])} ({cache_pct}) | {fmt_tok(s['output_tokens'])} "
            f"| {fmt_tok(s['tokens_per_solved'])} | {fmt_tok(s['output_per_solved'])} | {cost_txt} | {cps_txt} | {audit_txt} |"
        )
    L.append("")
    L.append(
        "> Costs marked `~… est.` are computed on the standardized `docs/model-pricing.json` rate card "
        "(fresh input · cache read · output incl. reasoning) so every arm is priced on one card even when a "
        "harness reports no cost (`~` cost / $ per solved columns)."
    )
    warnings = telemetry_warnings(stats)
    if warnings:
        L.append(">")
        L.append("> **Telemetry warning:** " + " ".join(warnings))
    L.append("")
    L.append("| pair | tokens ratio (all tokens) | 95 % CI | output ratio | reading |")
    L.append("|---|---|---|---|---|")
    by_pair: dict[tuple[str, str], dict] = {}
    for r in token_ratios:
        by_pair.setdefault((r["a"], r["b"]), {})
        by_pair[(r["a"], r["b"])]["output" if r.get("metric") == "output" else "all"] = r
    for key, d in by_pair.items():
        a, b = key
        allr = d.get("all")
        outr = d.get("output")
        if not allr:
            continue
        sep = max(abs(allr["ratio"] - 1), abs(outr["ratio"] - 1) if outr else 0)
        cross = (allr["lo"] > 1 or allr["hi"] < 1) or (outr and (outr["lo"] > 1 or outr["hi"] < 1))
        if outr and sep >= 0.20 and cross:
            pick = allr if abs(allr["ratio"] - 1) >= 0.20 and (allr["lo"] > 1 or allr["hi"] < 1) else outr
            call = verdict_label(ratio_verdict(pick["ratio"], pick["lo"], pick["hi"]))
        else:
            call = verdict_label("undetermined")
        out_txt = f"{outr['ratio']:.2f}× [{outr['lo']:.2f}, {outr['hi']:.2f}]" if outr else "—"
        L.append(f"| {b} ÷ {a} | {allr['ratio']:.2f}× | {allr['lo']:.2f}–{allr['hi']:.2f} | {out_txt} | {call} |")
    L.append("")
    return "\n".join(L) + "\n"


def main() -> int:
    global ITERS, SEED
    pairs: list[tuple[str, str]] = []
    out_path: str | None = None
    charts_dir = REPO / "docs" / "charts"
    iters, seed = ITERS, SEED
    delta_equiv = DELTA_EQUIVALENCE
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        a = args[i]
        if a.startswith("--out="):
            out_path = a.split("=", 1)[1]
        elif a.startswith("--charts="):
            charts_dir = Path(a.split("=", 1)[1])
        elif a.startswith("--iters="):
            iters = int(a.split("=", 1)[1])
        elif a.startswith("--seed="):
            seed = int(a.split("=", 1)[1])
        elif a.startswith("--delta-equiv="):
            delta_equiv = float(a.split("=", 1)[1])
        elif "=" in a:
            label, job = a.split("=", 1)
            pairs.append((label, job))
        else:
            sys.exit(f"compare_arms: unexpected argument {a!r} (want label=job)")
        i += 1
    if not pairs:
        sys.exit(__doc__)

    arms, task_side = load_arms(pairs)
    ITERS, SEED = iters, seed
    charts_dir.mkdir(parents=True, exist_ok=True)

    cells_by_arm = {a["label"]: cells_of(a, task_side) for a in arms}
    stats = [arm_stats(a, cells_by_arm[a["label"]], task_side) for a in arms]
    for warning in telemetry_warnings(stats):
        print(f"WARN: {warning}", file=sys.stderr)
    shared, correctness, token_ratios, speed_ratios = pair_outcomes(arms, cells_by_arm, task_side)

    labels = [a["label"] for a in arms]
    correct_chart = charts_dir / "comparison-correctness.svg"
    svg_bar_chart(
        correct_chart,
        "Task solve rate by arm",
        f"mean of per-cell pass rates over {len(shared)} scoreable cells · error bars: 95 % task-bootstrap CI",
        labels,
        [{"name": "solve rate", "values": [s["score"] * 100 for s in stats],
          "errors": [(s["ci"][0] * 100, s["ci"][1] * 100) for s in stats]}],
        "%",
        y_max=100.0,
    )
    speed_chart = charts_dir / "comparison-speed.svg"
    svg_bar_chart(
        speed_chart,
        "Median agent-phase time per trial",
        "agent_execution.started_at → finished_at, minutes; all scoreable trials of each arm",
        labels,
        [{"name": "median agent time", "values": [s["median_agent_seconds"] / 60 for s in stats]}],
        "min",
    )
    token_chart = charts_dir / "comparison-tokens.svg"
    svg_bar_chart(
        token_chart,
        "Tokens per solved task",
        "input tokens (incl. cache) and output tokens, millions, divided by solved trials",
        labels,
        [
            {"name": "input tokens", "color": "#2563eb",
             "values": [(s["input_tokens"] / s["solved"] / 1e6) if s["solved"] else 0.0 for s in stats]},
            {"name": "output tokens", "color": "#f59e0b",
             "values": [(s["output_tokens"] / s["solved"] / 1e6) if s["solved"] else 0.0 for s in stats]},
        ],
        "M",
        stacked=True,
    )
    matrix_chart = charts_dir / "comparison-matrix.svg"
    svg_heatmap(
        matrix_chart,
        "Per-cell pass matrix",
        "task-side cells excluded · green pass · red fail · label = solved / attempts",
        sorted(shared),
        labels,
        {(t, lab): cells_by_arm[lab][t]["rate"] for t in shared for lab in labels},
        {(t, lab): f"{int(round(sum(cells_by_arm[lab][t]['rates'])))}/{cells_by_arm[lab][t]['attempts']}"
         for t in shared for lab in labels},
    )

    md = render_markdown(
        arms, stats, shared, correctness, token_ratios, speed_ratios, cells_by_arm,
        {"correctness": correct_chart, "speed": speed_chart, "tokens": token_chart, "matrix": matrix_chart},
        delta_equiv=delta_equiv,
    )
    if out_path:
        Path(out_path).write_text(md)
        print(f"wrote {out_path}")
    else:
        print(md)
    for name, path in (("correctness", correct_chart), ("speed", speed_chart), ("tokens", token_chart), ("matrix", matrix_chart)):
        print(f"chart: {path.relative_to(REPO) if path.is_absolute() and REPO in path.parents else path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
