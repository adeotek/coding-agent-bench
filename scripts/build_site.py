#!/usr/bin/env python3
"""Build the static comparison site in site/ from the Harbor job store.

The pages are the benchmark's report artifact: committed to the repo and
published via GitHub Pages (`.github/workflows/pages.yml`), regenerated after
every run (`scripts/bench.sh run` calls this, `make site` runs it by hand).

Pages
-----
  index.html        the summary — moca vs OpenCode, Pi and Hermes Agent on the
                    latest release of each agent, with a table, the 100-point
                    scoring split and charts
  overall.html      the overall comparison compiled from every comparison run in
                    results/jobs (all versions pooled per agent)
  history.html      moca's release timeline by core instrument (score, CI, tokens/time)
  runs.html         every run in the store (comparison, core, smoke)
  runs/<job>.html   one run: summary table, per-task table, two charts

Ground rules (the same ones the rest of the bench lives by):
  * numbers come from `result.json` via scripts/bench_report.py — never prose;
  * cells listed in docs/task-side.json are excluded from every score;
  * a trial with no verdict leaves its cell's denominator, never scores 0;
  * scores are TB2-only — the authored arm was dropped 2026-12-26; every arm is
    its Terminal-Bench 2.0 cells;
  * ollama-model jobs, local-dataset jobs (repairs, authored cells, screens) and
    the oracle/nop audit pair are not part of any comparison and are skipped;
  * the output is deterministic: same store, same bytes (no wall-clock stamp).

Usage
-----
  python3 scripts/build_site.py                 # results/jobs -> site/
  python3 scripts/build_site.py --jobs-dir=… --out-dir=…
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import importlib.util
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader, f"cannot load {path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


br = _load("bench_report", REPO / "scripts" / "bench_report.py")
ca = _load("compare_arms", REPO / "scripts" / "compare_arms.py")

# The agents this bench compares. Hermes has an arm in render_config.py; if no
# Hermes run is in the store yet, the pages say so instead of hiding the row.
EXPECTED_AGENTS = ("moca", "opencode", "pi", "hermes")
DISPLAY = {"moca": "moca", "opencode": "OpenCode", "pi": "Pi", "hermes": "Hermes"}
SHORT = {"moca": "moca", "opencode": "OpenCode", "pi": "Pi", "hermes": "Hermes"}
COLORS = {"moca": "#60a5fa", "opencode": "#4ade80", "pi": "#c084fc", "hermes": "#fb923c"}
GITHUB_URL = "https://github.com/adeotek/coding-agent-bench"
ACTIVE = ' class="active"'


# --- formatting ---------------------------------------------------------------

def esc(value) -> str:
    return html.escape(str(value), quote=True)


def pct(x: float | None, digits: int = 1) -> str:
    return "—" if x is None else f"{x * 100:.{digits}f} %"


def pct_ci(rng: tuple[float, float] | None, digits: int = 1) -> str:
    if not rng:
        return "—"
    lo, hi = rng
    return f"{lo * 100:.{digits}f}–{hi * 100:.{digits}f} %"


def fmt_tok(x: float | None) -> str:
    if x is None:
        return "—"
    if x >= 1_000_000:
        return f"{x / 1_000_000:.2f} M"
    return f"{x / 1_000:.0f} k"


def fmt_min(seconds: float | None) -> str:
    return "—" if seconds is None else f"{seconds / 60:.1f} min"


def fmt_money(x: float | None) -> str:
    return "—" if x is None else f"${x:.4f}"


def fmt_money_or_est(reported: float | None, estimated: float | None, *, complete: bool = True) -> str:
    if complete and reported is not None and reported > 0:
        return f"${reported:.4f}"
    if estimated is not None:
        return f'~${estimated:.4f} <span class="muted">est.</span>'
    return "—" if reported is None else f"${reported:.4f}"


def fmt_tok_detail(s: dict) -> str:
    base = fmt_tok(s.get("tokens_per_solved"))
    if s.get("input_tokens") and s.get("solved") and s.get("cache_hit_rate") is not None:
        fresh_ps = (s.get("fresh_input_tokens") or 0) / s["solved"]
        return f'{base}<br><span class="muted">{fmt_tok(fresh_ps)} fresh · {s["cache_hit_rate"] * 100:.0f}% cache</span>'
    return base


def contamination_notice(arms: list[dict]) -> str:
    flagged = [a for a in arms if (a["stats"].get("contaminated_trials") or 0) > 0]
    if not flagged:
        return ""
    parts = []
    for a in flagged:
        s = a["stats"]
        cs = pct(s.get("clean_score")) if s.get("clean_score") is not None else "—"
        parts.append(
            f'<strong>{esc(a["label"])}</strong>: {s["contaminated_trials"]} trial(s) fetched remote benchmark '
            f'solution/test URLs (clean-only score {cs})'
        )
    return (
        '<div class="note"><strong>Integrity audit (remote benchmark-solution lookups):</strong> '
        + "; ".join(parts)
        + ". Audited by <code>scripts/audit_contamination.py</code>; scores above remain raw for historical comparability.</div>"
    )


def delta_txt(delta: float) -> str:
    return f"{delta * 100:+.1f} pts"


def verdict_chip(call: str) -> str:
    """The shared verdict() call as a site chip (D6: better / worse / on par / undetermined)."""
    label = esc(ca.verdict_label(call))
    if call == "better":
        return f'<span class="chip good">{label}</span>'
    if call == "worse":
        return f'<span class="chip warn">{label}</span>'
    if call == "on par":
        return f'<span class="chip info">{label}</span>'
    return f'<span class="chip muted">{label}</span>'


# --- job store ----------------------------------------------------------------

def job_profile(name: str) -> str:
    parts = name.split("-")
    return parts[1] if len(parts) > 1 and parts[0] == "cab" else "unknown"


def is_local_job(config: dict) -> bool:
    datasets = config.get("datasets") or []
    return bool(datasets) and "path" in datasets[0]


def job_started(job_dir: Path, manifest: dict | None) -> str:
    if manifest and manifest.get("started_at"):
        return str(manifest["started_at"])
    # cab-<profile>-<label>-YYYYMMDD-HHMMSS-pid → 2026-12-17T00:00:00
    parts = job_dir.name.split("-")
    for i, part in enumerate(parts):
        if len(part) == 8 and part.isdigit() and i + 1 < len(parts):
            stamp = parts[i + 1]
            if len(stamp) == 6 and stamp.isdigit():
                return f"{part[:4]}-{part[4:6]}-{part[6:]}-{stamp[:2]}:{stamp[2:4]}:{stamp[4:]}"
    return ""


def load_jobs(jobs_dir: Path) -> list[dict]:
    """Every scorable job in the store, minus the ones that are not comparisons."""
    jobs: list[dict] = []
    if not jobs_dir.is_dir():
        return jobs
    for job_dir in sorted(p for p in jobs_dir.iterdir() if p.is_dir()):
        rows = br.trial_rows(job_dir)
        if not rows:
            continue
        config = {}
        if (job_dir / "config.json").is_file():
            try:
                config = json.loads((job_dir / "config.json").read_text())
            except json.JSONDecodeError:
                config = {}
        manifest = None
        if (job_dir / "manifest.json").is_file():
            try:
                manifest = json.loads((job_dir / "manifest.json").read_text())
            except json.JSONDecodeError:
                manifest = None
        profile = job_profile(job_dir.name)
        # Screen shards are analysis inputs for screen_cells.py, not comparison
        # arms: their 13-cell slices must never pool into Summary/Overall.
        if "-screen-" in job_dir.name:
            continue
        # Local-dataset jobs (repairs, authored cells, audits, screens) are never
        # benchmark arms: the authored arm was dropped 2026-12-26.
        if is_local_job(config):
            continue
        agents = {r["agent"] for r in rows}
        if agents <= {"oracle", "nop"}:
            continue
        if any((r.get("model") or "").startswith("ollama/") for r in rows):
            continue
        kind = (
            "comparison" if profile in ("subset", "full") else
            "core" if profile == "core" else
            "smoke" if profile == "smoke" else "other"
        )
        datasets = config.get("datasets") or [{}]
        task_names = list(datasets[0].get("task_names") or [])
        jobs.append(
            {
                "name": job_dir.name,
                "dir": job_dir,
                "rows": rows,
                "config": config,
                "manifest": manifest,
                "profile": profile,
                "kind": kind,
                "started_at": job_started(job_dir, manifest),
                "tasks": len(datasets[0].get("task_names") or []) or datasets[0].get("n_tasks"),
                "task_names": task_names,
                "agents": sorted(agents),
            }
        )
    jobs.sort(key=lambda j: (j["started_at"], j["name"]))
    return jobs


# --- arms ---------------------------------------------------------------------

def finish_arm(arm: dict, task_side: dict[str, str]) -> dict:
    arm["cells"] = ca.cells_of(arm, task_side)
    arm["stats"] = ca.arm_stats(arm, arm["cells"], task_side)
    return arm


def arms_from_jobs(jobs: list[dict], task_side: dict[str, str], *, tag_rows: bool = True) -> list[dict]:
    """Pool trials by arm signature: agent + version + model."""
    groups: dict = {}
    for job in jobs:
        for row in job["rows"]:
            agent = row["agent"]
            sig = (agent, row.get("version") or "?", row.get("model") or "?")
            g = groups.get(sig)
            if g is None:
                g = groups[sig] = {
                    "sig": sig,
                    "label": DISPLAY.get(agent, agent),
                    "short": SHORT.get(agent, agent),
                    "color": COLORS.get(agent, "#94a3b8"),
                    "agent": agent,
                    "version": row.get("version") or "?",
                    "model": row.get("model") or "?",
                    "jobs": [],
                    "rows": [],
                }
            if job["name"] not in g["jobs"]:
                g["jobs"].append(job["name"])
            r = dict(row)
            r["_job"] = job["name"]
            g["rows"].append(r)
    arms = []
    for g in groups.values():
        g["job"] = "+".join(sorted(g["jobs"]))
        arms.append(finish_arm(g, task_side))
    return sort_arms(arms)


def agent_order(agent: str) -> tuple[int, str]:
    return (EXPECTED_AGENTS.index(agent) if agent in EXPECTED_AGENTS else len(EXPECTED_AGENTS), agent)


def sort_arms(arms: list[dict]) -> list[dict]:
    def key(a: dict):
        return (agent_order(a["agent"]), a["version"], a["label"])

    return sorted(arms, key=key)


def expected_agents(missing_from: list[dict]) -> list[str]:
    have = {a["agent"] for a in missing_from}
    return [a for a in EXPECTED_AGENTS if a not in have]


def latest_version_arms(jobs: list[dict], task_side: dict[str, str]) -> list[dict]:
    """Each agent's newest release only — a rate mixing versions answers nothing."""
    newest: dict[str, tuple[str, str]] = {}
    for job in jobs:
        for row in job["rows"]:
            agent = row["agent"]
            version = row.get("version") or "?"
            if agent not in newest or job["started_at"] >= newest[agent][0]:
                newest[agent] = (job["started_at"], version)
    latest = {a: v for a, (_, v) in newest.items()}
    kept = [j for j in jobs if all((r.get("version") or "?") == latest.get(r["agent"]) for r in j["rows"])]
    return arms_from_jobs(kept, task_side)


def agent_pools(jobs: list[dict], task_side: dict[str, str]) -> list[dict]:
    """Every comparison trial pooled per agent (all versions) — the overall view."""
    groups: dict = {}
    for job in jobs:
        for row in job["rows"]:
            agent = row["agent"]
            g = groups.get(agent)
            if g is None:
                g = groups[agent] = {
                    "agent": agent,
                    "label": DISPLAY.get(agent, agent),
                    "short": SHORT.get(agent, agent),
                    "color": COLORS.get(agent, "#94a3b8"),
                    "version": "",
                    "model": "",
                    "versions": [],
                    "jobs": [],
                    "rows": [],
                    "job": "",
                }
            if job["name"] not in g["jobs"]:
                g["jobs"].append(job["name"])
            version = row.get("version") or "?"
            if version not in g["versions"]:
                g["versions"].append(version)
            model = row.get("model") or "?"
            if model not in g["model"]:
                g["model"] = f"{g['model']}, {model}".strip(", ")
            r = dict(row)
            r["_job"] = job["name"]
            g["rows"].append(r)
    pools = []
    for g in groups.values():
        g["version"] = ", ".join(sorted(g["versions"]))
        g["job"] = "+".join(sorted(g["jobs"]))
        pools.append(finish_arm(g, task_side))
    return sorted(pools, key=lambda a: agent_order(a["agent"]))


# --- pairwise vs moca ---------------------------------------------------------

def pair_against(baseline: dict, other: dict) -> dict:
    """Paired per-task comparison: score delta (task bootstrap CI), McNemar on
    the cells that crossed the majority line, token and time ratios."""
    bc, oc = baseline["cells"], other["cells"]
    shared = sorted(
        t for t in oc
        if t in bc and oc[t]["scoreable"] and bc[t]["scoreable"]
        and oc[t]["rate"] is not None and bc[t]["rate"] is not None
    )
    deltas = [oc[t]["rate"] - bc[t]["rate"] for t in shared]
    lo, hi = ca.boot_ci(deltas)
    o_only = sum(1 for t in shared if oc[t]["rate"] >= 0.5 and bc[t]["rate"] < 0.5)
    b_only = sum(1 for t in shared if bc[t]["rate"] >= 0.5 and oc[t]["rate"] < 0.5)
    # verdict v2: paired sign-flip permutation p on per-cell rate differences is the
    # primary test; exact McNemar (majority flips) stays as a secondary diagnostic.
    p = ca.permutation_p(deltas)
    mcnemar_p = ca.mcnemar_exact(o_only, b_only)
    hier_lo, hier_hi = ca.hierarchical_ci([(oc[t]["rates"], bc[t]["rates"]) for t in shared])

    tok_pairs, out_pairs, sec_pairs = [], [], []
    for t in shared:
        orows, brows = oc[t]["rows"], bc[t]["rows"]
        ot = sum((r.get("input_tokens") or 0) + (r.get("output_tokens") or 0) for r in orows)
        bt = sum((r.get("input_tokens") or 0) + (r.get("output_tokens") or 0) for r in brows)
        tok_pairs.append((ot, bt))
        out_pairs.append((sum(r.get("output_tokens") or 0 for r in orows),
                          sum(r.get("output_tokens") or 0 for r in brows)))
        osec = [r["agent_seconds"] for r in orows if r.get("agent_seconds") is not None]
        bsec = [r["agent_seconds"] for r in brows if r.get("agent_seconds") is not None]
        sec_pairs.append((ca.median(osec), ca.median(bsec)))

    def ratio(pairs: list[tuple[float, float]]) -> tuple[float, tuple[float, float]]:
        den = sum(b for _, b in pairs)
        r_lo, r_hi = ca.boot_ratio_ci(pairs)
        return (sum(a for a, _ in pairs) / den if den else 0.0), (r_lo, r_hi)

    tok_ratio, tok_ci = ratio(tok_pairs)
    out_ratio, out_ci = ratio(out_pairs)
    sec_ratio, sec_ci = ratio(sec_pairs)
    delta = (sum(deltas) / len(deltas)) if deltas else 0.0
    return {
        "other": other,
        "baseline": baseline,
        "n": len(shared),
        "delta": delta,
        "ci": (lo, hi),
        "other_only": o_only,
        "baseline_only": b_only,
        "p": p,
        "mcnemar_p": mcnemar_p,
        "hier_ci": (hier_lo, hier_hi),
        "reading": ca.verdict(delta, lo, hi, p),
        "tokens_ratio": tok_ratio,
        "tokens_ci": tok_ci,
        "output_ratio": out_ratio,
        "output_ci": out_ci,
        "speed_ratio": sec_ratio,
        "speed_ci": sec_ci,
        "speed_reading": ca.ratio_verdict(sec_ratio, sec_ci[0], sec_ci[1]),
        "tokens_reading": ca.ratio_verdict(tok_ratio, tok_ci[0], tok_ci[1]),
    }


def pair_for_display(baseline: dict, other: dict) -> dict:
    """The paired comparison on TB2 cells (scores are TB2-only since 2026-12-26)."""
    return pair_against(baseline, other)


def pick_baseline(arms: list[dict]) -> dict | None:
    moca = [a for a in arms if a["agent"] == "moca"]
    if moca:
        return moca[0]
    return arms[0] if arms else None


# --- SVG charts ---------------------------------------------------------------

def _nice_max(v: float) -> float:
    if v <= 0:
        return 1.0
    exp = math.floor(math.log10(v))
    base = 10 ** exp
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if v <= m * base:
            return m * base
    return 10 * base


def hbar_svg(
    title: str,
    subtitle: str,
    rows: list[dict],
    *,
    y_max: float | None = None,
    width: int = 880,
    row_h: int = 26,
    label_w: int = 200,
    unit: str = "%",
    ticks: int = 4,
) -> str:
    """Horizontal bar chart as an inline SVG string.

    `rows`: [{"label", "value", "lo"?, "hi"?, "text"?, "color"?, "muted"?}]
    — optional error whisker `lo..hi` in the same unit as `value`, `text` is
    the printed value label (defaults to one decimal + unit).
    """
    if not rows:
        return ""
    top, bottom, right = 54, 24, 96
    height = top + row_h * len(rows) + bottom
    plot_w = width - label_w - right
    vals = [max(r["value"], r.get("hi") or r["value"]) for r in rows] + [0.0001]
    vmax = float(y_max) if y_max is not None else _nice_max(max(vals))
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        'font-family="system-ui, -apple-system, Segoe UI, sans-serif" role="img">',
        f'<text x="8" y="22" font-size="15" font-weight="600" fill="#f1f5f9">{esc(title)}</text>',
        f'<text x="8" y="40" font-size="11.5" fill="#94a3b8">{esc(subtitle)}</text>',
    ]
    for i in range(ticks + 1):
        val = vmax * i / ticks
        x = label_w + plot_w * i / ticks
        out.append(f'<line x1="{x:.1f}" y1="{top - 6}" x2="{x:.1f}" y2="{height - bottom + 4}" stroke="#223047" stroke-width="1"/>')
        lbl = f"{val:.0f}{('%' if unit == '%' else '')}" if vmax >= 10 else f"{val:.1f}"
        out.append(f'<text x="{x:.1f}" y="{height - 8}" font-size="10.5" fill="#94a3b8" text-anchor="middle">{lbl}</text>')
    for idx, r in enumerate(rows):
        y = top + idx * row_h
        bar_h = max(row_h - 12, 8)
        color = "#2a3648" if r.get("muted") else (r.get("color") or "#3b82f6")
        text_fill = "#64748b" if r.get("muted") else "#cbd5e1"
        out.append(
            f'<text x="{label_w - 8}" y="{y + bar_h - 1}" font-size="11.5" fill="{text_fill}" text-anchor="end">'
            f'{esc(r["label"])}</text>'
        )
        w = plot_w * max(r["value"], 0) / vmax if vmax else 0
        if w > 0:
            out.append(
                f'<rect x="{label_w}" y="{y + 1}" width="{w:.1f}" height="{bar_h}" fill="{color}" rx="2"/>'
            )
        if r.get("lo") is not None and r.get("hi") is not None:
            x_lo = label_w + plot_w * r["lo"] / vmax
            x_hi = label_w + plot_w * r["hi"] / vmax
            x_mid = label_w + plot_w * r["value"] / vmax
            out.append(f'<line x1="{x_lo:.1f}" y1="{y + 1 + bar_h / 2:.1f}" x2="{x_hi:.1f}" y2="{y + 1 + bar_h / 2:.1f}" stroke="#e2e8f0" stroke-width="1.5"/>')
            for x_end in (x_lo, x_hi):
                out.append(f'<line x1="{x_end:.1f}" y1="{y + 1:.1f}" x2="{x_end:.1f}" y2="{y + 1 + bar_h:.1f}" stroke="#e2e8f0" stroke-width="1.5"/>')
        else:
            x_mid = label_w + w
        text = r.get("text")
        if text is None:
            text = f"{r['value']:.1f}{('%' if unit == '%' else ' ' + unit)}"
        tx = min(max(x_mid, label_w + w) + 6, width - 6)
        anchor = "end" if tx > width - 8 else "start"
        if anchor == "end":
            out.append(f'<text x="{width - 6}" y="{y + bar_h - 1}" font-size="11" fill="#94a3b8" text-anchor="end">{esc(text)}</text>')
        else:
            out.append(f'<text x="{tx:.1f}" y="{y + bar_h - 1}" font-size="11" fill="#94a3b8">{esc(text)}</text>')
    out.append("</svg>")
    return "\n".join(out)


# --- HTML shell ---------------------------------------------------------------

CSS = """
:root{color-scheme:dark;--bg:#0b1220;--card:#111a2c;--line:#243044;--fg:#e5e7eb;--muted:#94a3b8;--blue:#60a5fa;--teal:#2dd4bf;--red:#f87171;--green:#4ade80}
*{box-sizing:border-box}
html{color-scheme:dark}
body{margin:0;font:14px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--fg);background:var(--bg)}
header{background:var(--card);border-bottom:1px solid var(--line)}
.wrap{max-width:1120px;margin:0 auto;padding:0 18px}
nav{display:flex;align-items:center;gap:16px;height:46px;font-size:13.5px}
nav .brand{font-weight:650;letter-spacing:-.01em;margin-right:6px;color:#f1f5f9}
nav a{color:#94a3b8;text-decoration:none;padding:3px 8px;border-radius:6px}
nav a.active,nav a:hover{background:rgba(96,165,250,.14);color:#bfdbfe}
nav .gh{margin-left:auto;color:var(--muted)}
h1{font-size:21px;margin:22px 0 4px;letter-spacing:-.01em;color:#f1f5f9}
h2{font-size:15.5px;margin:26px 0 8px;color:#f1f5f9}
.sub{color:var(--muted);font-size:13px;margin-bottom:14px}
section{margin:16px 0 4px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;margin:14px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px}
.card .name{font-size:12px;font-weight:600;color:#cbd5e1;display:flex;align-items:center;gap:6px}
.card .dot{width:8px;height:8px;border-radius:50%;display:inline-block}
.card .big{font-size:24px;font-weight:650;letter-spacing:-.02em;margin:2px 0;color:#f1f5f9}
.card .small{font-size:11.5px;color:var(--muted)}
.card.missing{border-style:dashed;background:transparent}
.card.missing .big{font-size:15px;color:var(--muted);font-weight:600}
table{width:100%;border-collapse:collapse;font-size:12.5px;background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:hidden}
th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
tr:last-child td{border-bottom:none}
th{font-size:11px;text-transform:uppercase;letter-spacing:.03em;color:var(--muted);font-weight:600;background:#0e1626}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
td.mono,code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11.5px}
code{color:#cbd5e1;background:rgba(148,163,184,.10);padding:0 4px;border-radius:4px}
.chip{display:inline-block;padding:1px 7px;border-radius:999px;font-size:11px;background:#1e293b;color:#cbd5e1;white-space:nowrap}
.chip.pass{background:rgba(74,222,128,.14);color:#4ade80}
.chip.fail{background:rgba(248,113,113,.14);color:#f87171}
.chip.warn{background:rgba(250,204,21,.14);color:#facc15}
.chip.info{background:rgba(96,165,250,.14);color:#93c5fd}
.chip.good{background:rgba(74,222,128,.14);color:#4ade80}
.chip.muted{color:var(--muted)}
.muted{color:var(--muted)}
.tw{overflow-x:auto}
.chart{margin:10px 0;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px}
.chart svg{width:100%;height:auto;display:block}
.note{background:rgba(56,189,248,.08);border:1px solid rgba(56,189,248,.28);border-radius:8px;padding:9px 12px;font-size:12.5px;color:#bae6fd;margin:12px 0}
.foot{color:var(--muted);font-size:11.5px;border-top:1px solid var(--line);margin-top:28px;padding:14px 0 30px}
a{color:var(--blue)}
@media (max-width:640px){.wrap{padding:0 10px}nav{flex-wrap:wrap;height:auto;gap:4px 10px;padding:6px 0}nav .brand{width:100%;margin-right:0}table{font-size:11.5px}th,td{padding:5px 6px}}
"""


def page(title: str, active: str, root: str, body: str) -> str:
    links = [
        (f"{root}index.html", "summary", "Summary"),
        (f"{root}overall.html", "overall", "Overall"),
        (f"{root}history.html", "history", "History"),
        (f"{root}runs.html", "runs", "Runs"),
    ]
    nav = "".join(
        f'<a href="{href}"{ACTIVE if key == active else ""}>{label}</a>' for href, key, label in links
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>{esc(title)} · coding-agent-bench</title>
<link rel="stylesheet" href="{root}style.css">
</head>
<body>
<header><div class="wrap"><nav><span class="brand">coding-agent-bench</span>{nav}<a class="gh" href="{GITHUB_URL}">GitHub</a></nav></div></header>
<main class="wrap">
{body}
<div class="foot">Generated by <code>scripts/build_site.py</code> from <code>results/jobs/</code> — every number is re-derived from each trial's <code>result.json</code>; the prose is not a source. Terminal-Bench 2.0 tasks, one Docker sandbox, each task's own verifier. Cells in <code>docs/task-side.json</code> are excluded from every score; a trial with no verdict leaves its cell's denominator, it never scores 0.</div>
</main>
</body>
</html>
"""


NUM = ' class="num"'


def table(headers: list[str], rows: list[list[str]], *, num_cols: set[int] | None = None) -> str:
    num_cols = num_cols or set()
    head = "".join(f"<th{NUM if i in num_cols else ''}>{h}</th>" for i, h in enumerate(headers))
    body = []
    for row in rows:
        cells = "".join(
            f"<td{NUM if i in num_cols else ''}>{c}</td>" for i, c in enumerate(row)
        )
        body.append(f"<tr>{cells}</tr>")
    return f'<div class="tw"><table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


# --- shared table fragments ---------------------------------------------------

def arm_table(arms: list[dict], baseline: dict | None) -> str:
    pairs = {}
    if baseline is not None:
        for a in arms:
            if a is baseline:
                continue
            pairs[id(a)] = pair_for_display(baseline, a)
    rows = []
    for a in arms:
        s = a["stats"]
        delta = "—"
        if baseline is not None and a is not baseline:
            p = pairs[id(a)]
            delta = f'{delta_txt(p["delta"])} <span class="muted">({pct_ci(p["ci"])})</span>'
        elif baseline is not None:
            delta = '<span class="chip info">baseline</span>'
        runs = len(a["jobs"]) if isinstance(a.get("jobs"), list) else 1
        exc = ", ".join(f"{k} ×{v}" for k, v in sorted(s["exceptions"].items())) or "—"
        rows.append(
            [
                f'<strong>{esc(a["label"])}</strong>',
                esc(a["version"]),
                f'<code>{esc(a["model"])}</code>',
                str(runs),
                f'{s["solved"]}/{s["attempts"]}',
                f'<strong>{pct(s["score"])}</strong> <span class="muted">({pct_ci(s["ci"])})</span>',
                delta,
                fmt_min(s["median_agent_seconds"]),
                fmt_tok_detail(s),
                fmt_money_or_est(s["cost_per_solved"], s.get("est_cost_per_solved"), complete=s.get("cost_reported_complete", True)),
                esc(exc),
            ]
        )
    return table(
        ["arm", "version", "model", "runs", "solved", "score (95 % task-bootstrap CI)",
         "vs moca", "median agent time", "tokens / solved", "$ / solved", "exceptions"],
        rows,
        num_cols={3, 4, 5, 7, 8, 9},
    )


def pairwise_table(pairs: list[dict], baseline_label: str, tb2_deltas: dict[str, float] | None = None) -> str:
    rows = []
    for p in pairs:
        o = p["other"]
        delta_cell = delta_txt(p["delta"])
        if tb2_deltas and o["label"] in tb2_deltas and abs(tb2_deltas[o["label"]] - p["delta"]) > 1e-12:
            delta_cell += f'<br><span class="muted">TB2 {delta_txt(tb2_deltas[o["label"]])}</span>'
        rows.append(
            [
                f'<strong>{esc(o["label"])}</strong>',
                f'{pct(o["stats"]["score"])}',
                delta_cell,
                f'{pct_ci(p["ci"])}<br><span class="muted">hier. {pct_ci(p["hier_ci"])}</span>',
                f'{p["other_only"]} / {p["baseline_only"]}',
                f'{p["p"]:.3f} <span class="muted">({p["mcnemar_p"]:.3f})</span>',
                f'{p["tokens_ratio"]:.2f}× <span class="muted">({p["tokens_ci"][0]:.2f}–{p["tokens_ci"][1]:.2f})</span>',
                f'{p["speed_ratio"]:.2f}× <span class="muted">({p["speed_ci"][0]:.2f}–{p["speed_ci"][1]:.2f})</span>',
                verdict_chip(p["reading"]),
            ]
        )
    return table(
        [
            "arm",
            "score",
            f"Δ score vs {baseline_label}",
            "95 % CI (task bootstrap · hierarchical)",
            "discordant cells (arm / moca)",
            "perm p <span class=\"muted\">(McNemar)</span>",
            "tokens ratio",
            "median-time ratio",
            "correctness verdict",
        ],
        rows,
        num_cols={1, 2, 4, 5, 6, 7},
    )


def missing_notice(missing: list[str], *, hint: str) -> str:
    if not missing:
        return ""
    names = ", ".join(DISPLAY.get(a, a) for a in missing)
    return (
        f'<div class="note"><strong>{esc(names)}</strong>: no run in the store yet — not measured. '
        f"Run <code>{esc(hint)}</code> and rebuild (<code>make site</code>) to add the arm.</div>"
    )


# --- bench scoring -------------------------------------------------------------

# The bench's 100-point score, divided across the three axes the bench measures.
# Correctness keeps the pre-registered quantity (mean of per-cell pass rates)
# and carries half the points; speed and token efficiency share the other half
# and are normalised against the best arm on the page (the fastest median
# agent time = full speed points, the leanest tokens-per-solved = full token
# points), so the index is relative to the field, not an absolute unit.
# Cost ($/solved) is displayed but not scored: it correlates with tokens at a
# fixed model price and not every harness reports it.
SCORE_POINTS = {"correctness": 50.0, "speed": 25.0, "tokens": 25.0}


def bench_scores(arms: list[dict]) -> list[dict]:
    """Divide the 100 bench points per arm: 50 correctness + 25 speed + 25 tokens."""
    speed_ref = min(
        (a["stats"].get("median_agent_seconds") or 0.0 for a in arms if a["stats"].get("median_agent_seconds")),
        default=0.0,
    )
    tokens_ref = min(
        (a["stats"].get("tokens_per_solved") or 0.0 for a in arms if a["stats"].get("tokens_per_solved")),
        default=0.0,
    )
    scores = []
    for a in arms:
        s = a["stats"]
        c_pts = SCORE_POINTS["correctness"] * s["score"]
        sec = s.get("median_agent_seconds") or 0.0
        s_pts = SCORE_POINTS["speed"] * (speed_ref / sec) if sec > 0 and speed_ref > 0 else 0.0
        tok = s.get("tokens_per_solved") or 0.0
        t_pts = SCORE_POINTS["tokens"] * (tokens_ref / tok) if tok > 0 and tokens_ref > 0 else 0.0
        scores.append(
            {
                "arm": a,
                "correctness_pts": c_pts,
                "speed_pts": s_pts,
                "tokens_pts": t_pts,
                "total": c_pts + s_pts + t_pts,
                "speed_ref": speed_ref,
                "tokens_ref": tokens_ref,
            }
        )
    return scores


def score_stack_svg(scores: list[dict]) -> str:
    """Stacked horizontal bars of the 100-point split, one row per arm."""
    width, row_h, label_w, right, top, bottom = 880, 30, 200, 96, 54, 36
    height = top + row_h * len(scores) + bottom
    plot_w = width - label_w - right
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        'font-family="system-ui, -apple-system, Segoe UI, sans-serif" role="img">',
        f'<text x="8" y="22" font-size="15" font-weight="600" fill="#f1f5f9">{esc("Bench score by arm — 100 points divided")}</text>',
        f'<text x="8" y="40" font-size="11.5" fill="#94a3b8">{esc("correctness 50 (mean cell rate) · speed 25 (fastest median ÷ arm median) · token efficiency 25 (leanest tokens/solved ÷ arm)")}</text>',
    ]
    for i in range(5):
        x = label_w + plot_w * i / 4
        out.append(f'<line x1="{x:.1f}" y1="{top - 6}" x2="{x:.1f}" y2="{height - bottom + 4}" stroke="#223047" stroke-width="1"/>')
        out.append(f'<text x="{x:.1f}" y="{height - 18}" font-size="10.5" fill="#94a3b8" text-anchor="middle">{i * 25}</text>')
    segs = (
        ("correctness_pts", "correctness", "#60a5fa"),
        ("speed_pts", "speed", "#2dd4bf"),
        ("tokens_pts", "token efficiency", "#c084fc"),
    )
    for idx, row in enumerate(scores):
        y = top + idx * row_h
        bar_h = max(row_h - 12, 10)
        arm = row["arm"]
        out.append(
            f'<text x="{label_w - 8}" y="{y + bar_h - 1}" font-size="11.5" fill="#cbd5e1" text-anchor="end">'
            f'{esc(arm["short"])}</text>'
        )
        cursor = 0.0
        for key, _name, color in segs:
            v = max(row[key], 0.0)
            w = plot_w * v / 100.0
            if w > 0:
                out.append(
                    f'<rect x="{label_w + plot_w * cursor / 100.0:.1f}" y="{y + 1}" width="{w:.1f}" height="{bar_h}" fill="{color}" rx="2"/>'
                )
            cursor += v
        out.append(
            f'<text x="{width - 6}" y="{y + bar_h - 1}" font-size="11" fill="#e2e8f0" text-anchor="end">'
            f'{row["total"]:.1f} / 100</text>'
        )
    lx = label_w
    for _key, name, color in segs:
        out.append(f'<rect x="{lx}" y="{height - 14}" width="10" height="10" fill="{color}" rx="2"/>')
        out.append(f'<text x="{lx + 14}" y="{height - 5}" font-size="10.5" fill="#94a3b8">{esc(name)}</text>')
        lx += 34 + 6.2 * len(name)
    out.append("</svg>")
    return "\n".join(out)


def task_meta() -> dict[str, dict]:
    """Task metadata (category, difficulty) from docs/tb2-meta.json; empty if absent."""
    path = REPO / "docs" / "tb2-meta.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return {}
    tasks = data.get("tasks")
    return tasks if isinstance(tasks, dict) else {}


def category_table(arms: list[dict]) -> str:
    """Correctness split by task category — mean of per-cell rates per group."""
    meta = task_meta()
    if not meta:
        return ""
    groups: dict[str, dict[str, dict]] = {}
    for a in arms:
        for task, cell in a["cells"].items():
            if not cell["scoreable"] or cell["rate"] is None:
                continue
            cell_task = cell.get("task") or task
            info = meta.get(cell_task)
            if not info:
                continue  # excluded (task-side) cells carry no scored category rate
            cat = info.get("category") or "uncategorized"
            per_arm = groups.setdefault(cat, {})
            bucket = per_arm.setdefault(a["label"], {"rates": [], "solved": 0, "attempts": 0})
            bucket["rates"].append(cell["rate"])
            bucket["solved"] += int(round(sum(cell["rates"])))
            bucket["attempts"] += len(cell["rates"])
    if not groups:
        return ""
    order = sorted(groups, key=lambda c: (-max(len(g["rates"]) for g in groups[c].values()) if groups[c] else 0, c))
    rows = []
    for cat in order:
        per_arm = groups[cat]
        cell_n = max((len(b["rates"]) for b in per_arm.values()), default=0)
        row = [f"<strong>{esc(cat)}</strong> <span class=\"muted\">({cell_n} cell{'s' if cell_n != 1 else ''})</span>"]
        for a in arms:
            b = per_arm.get(a["label"])
            if not b or not b["rates"]:
                row.append("—")
                continue
            rate = sum(b["rates"]) / len(b["rates"])
            row.append(f'{pct(rate)} <span class="muted">({b["solved"]}/{b["attempts"]})</span>')
        rows.append(row)
    return table(["task category"] + [f'<span style="color:{a["color"]}">{esc(a["short"])}</span>' for a in arms], rows)


def score_section(arms: list[dict], pairs: list[dict] | None = None) -> str:
    """The scoring block: the 100-point split, its stacked chart and the category split.

    v2: when the baseline comparison's correctness verdict is `undetermined`, the composite
    is greyed with an explicit badge and the axis readings (correctness verdict chip in the
    table, secondary-axis chips in the reliability strip) carry the reading instead.
    """
    scores = bench_scores(arms)
    readings = {p["other"]["label"]: p for p in (pairs or [])}
    out: list[str] = []
    out.append(
        '<div class="note"><strong>Bench score — 100 points divided across the measured axes:</strong> '
        f'<strong>correctness {SCORE_POINTS["correctness"]:.0f} pts</strong> = {SCORE_POINTS["correctness"]:.0f} × the pre-registered '
        "solve rate (mean of per-cell pass rates); "
        f'<strong>speed {SCORE_POINTS["speed"]:.0f} pts</strong> = {SCORE_POINTS["speed"]:.0f} × (fastest median agent time ÷ arm median agent time); '
        f'<strong>token efficiency {SCORE_POINTS["tokens"]:.0f} pts</strong> = {SCORE_POINTS["tokens"]:.0f} × (leanest tokens per solved ÷ arm tokens per solved). '
        "Speed and token points are relative to the best arm on this page; cost ($/solved) is shown but not scored "
        "(same model price for the arms, and not every harness reports it). The index is descriptive — the pre-registered "
        "correctness verdict (95 % CI + paired sign-flip permutation p) stays in the pairwise table; when that verdict is "
        "<strong>undetermined</strong> the composite is greyed with a badge and the axis readings carry the reading.</div>"
    )
    rows = []
    for row in scores:
        a = row["arm"]
        s = a["stats"]
        p = readings.get(a["label"])
        if p is None:
            total_cell = f'<strong>{row["total"]:.1f}</strong>'
            call_cell = '<span class="muted">baseline</span>'
        elif p["reading"] == "undetermined":
            total_cell = (f'<span class="muted" style="text-decoration:line-through">{row["total"]:.1f}</span>'
                          '<br><span class="chip warn">correctness undetermined</span>')
            call_cell = verdict_chip(p["reading"])
        else:
            total_cell = f'<strong>{row["total"]:.1f}</strong>'
            call_cell = verdict_chip(p["reading"])
        rows.append(
            [
                f'<strong>{esc(a["label"])}</strong>',
                f'{row["correctness_pts"]:.1f} / {SCORE_POINTS["correctness"]:.0f} <span class="muted">({pct(s["score"])})</span>',
                f'{row["speed_pts"]:.1f} / {SCORE_POINTS["speed"]:.0f} <span class="muted">({fmt_min(s["median_agent_seconds"])})</span>',
                f'{row["tokens_pts"]:.1f} / {SCORE_POINTS["tokens"]:.0f} <span class="muted">({fmt_tok(s["tokens_per_solved"])} / solved)</span>',
                total_cell,
                call_cell,
                fmt_money_or_est(s["cost_per_solved"], s.get("est_cost_per_solved"), complete=s.get("cost_reported_complete", True)),
            ]
        )
    out.append(
        table(
            ["arm", "correctness (50 pts)", "speed (25 pts)", "token efficiency (25 pts)", "bench score (/100)",
             "correctness verdict vs moca", "$ / solved"],
            rows,
            num_cols={1, 2, 3, 4, 6},
        )
    )
    out.append('<div class="chart">' + score_stack_svg(scores) + "</div>")
    cat = category_table(arms)
    if cat:
        out.append("<h2>Scoring by task category</h2>")
        out.append(
            '<div class="sub">Correctness split by the category recorded in each task\'s <code>task.toml</code> '
            "(<code>docs/tb2-meta.json</code>): mean of the per-cell pass rates in the group, with solved/scored attempts. "
            "Small groups are noisy — read them as a map of where the arms differ, not as verdicts.</div>"
        )
        out.append(cat)
    return "\n".join(out)


def telemetry_cell(s: dict) -> str:
    """Compact 'missing telemetry' cell for the reliability strip."""
    bits = []
    timeouts = s.get("zero_token_timeouts") or 0
    zero_scored = s.get("zero_token_scored_trials") or 0
    legacy = s.get("reasoning_underreported_trials") or 0
    if timeouts:
        bits.append(f"{timeouts} timeout 0-tok")
    other = max(zero_scored - timeouts, 0)
    if other:
        bits.append(f"{other} scored 0-tok")
    if legacy:
        bits.append(f"{legacy} legacy out&lt;reasoning")
    return "; ".join(bits) or "—"


def telemetry_notice(arms: list[dict]) -> str:
    """Warning note when any arm's token totals are a lower bound / not comparable."""
    parts = []
    for a in arms:
        s = a["stats"]
        timeouts = s.get("zero_token_timeouts") or 0
        zero_scored = s.get("zero_token_scored_trials") or 0
        legacy = s.get("reasoning_underreported_trials") or 0
        if timeouts:
            parts.append(
                f'<strong>{esc(a["label"])}</strong>: {timeouts} timeout trial(s) missing token telemetry '
                "(0 tokens recorded) — its token totals are a lower bound."
            )
        elif zero_scored:
            parts.append(
                f'<strong>{esc(a["label"])}</strong>: {zero_scored} scored trial(s) recorded 0 tokens — '
                "its token totals are a lower bound."
            )
        if legacy:
            parts.append(
                f'<strong>{esc(a["label"])}</strong>: {legacy} legacy trial(s) report '
                "<code>n_output_tokens &lt; reasoning_tokens</code> — output excludes reasoning "
                "(adapter defect), so its output ratios are not apples-to-apples."
            )
    if not parts:
        return ""
    return '<div class="note"><strong>Telemetry:</strong> ' + " ".join(parts) + "</div>"


def reliability_section(arms: list[dict], pairs: list[dict] | None = None) -> str:
    """Reliability strip (v2): descriptive only, not scored — no-verdict trials, exception
    classes, mixed cells (0 < rate < 1), contaminated trials, missing token telemetry and
    the secondary-axis chips."""
    readings = {p["other"]["label"]: p for p in (pairs or [])}
    rows = []
    for a in arms:
        s = a["stats"]
        exc = s.get("exceptions") or {}
        exc_txt = ", ".join(f"{k} ×{v}" for k, v in sorted(exc.items(), key=lambda kv: -kv[1])[:3]) or "—"
        cells_n = s.get("cells") or 0
        mixed = s.get("mixed_cells") or 0
        flake = s.get("flake_ratio")
        mix_txt = (f"{mixed}/{cells_n} ({flake * 100:.0f} %)"
                   if flake is not None and cells_n else "—")
        contam = s.get("contaminated_trials") or 0
        p = readings.get(a["label"])
        if p is not None:
            sec_txt = (f"time {verdict_chip(p['speed_reading'])} · tokens {verdict_chip(p['tokens_reading'])} "
                       f'<span class="muted">({p["speed_ratio"]:.2f}× · {p["tokens_ratio"]:.2f}×)</span>')
        else:
            sec_txt = '<span class="muted">baseline</span>'
        rows.append(
            [
                f'<strong>{esc(a["label"])}</strong>',
                f'{s.get("trial_count", 0)}',
                f'{s.get("no_verdict", 0)}',
                esc(exc_txt),
                mix_txt,
                f'{contam}' if contam else "0",
                telemetry_cell(s),
                sec_txt,
            ]
        )
    return (
        '<div class="sub">Reliability strip (v2) — descriptive only, never scored. A <em>mixed cell</em> has '
        '0 &lt; rate &lt; 1; no-verdict trials leave the denominator; contaminated trials are excluded from '
        'the gate’s clean score. Secondary axes: a ratio call needs its CI clear of 1.0 and ≥ 20 % separation.</div>'
        + table(
            ["arm", "trials", "no verdict", "exceptions", "mixed cells", "contaminated",
             "missing telemetry", "secondary axes (vs moca)"],
            rows,
            num_cols={1, 2, 5},
        )
        + telemetry_notice(arms)
    )


# --- pages --------------------------------------------------------------------

def render_summary_page(jobs: list[dict], task_side: dict[str, str]) -> str:
    comp = [j for j in jobs if j["kind"] == "comparison"]
    arms = latest_version_arms(comp, task_side) if comp else []
    baseline = pick_baseline(arms)
    missing = expected_agents(arms)
    body: list[str] = []
    body.append("<h1>moca vs OpenCode, Pi &amp; Hermes Agent</h1>")
    if not arms:
        body.append('<div class="sub">No comparison run in results/jobs yet.</div>')
        body.append(missing_notice(list(EXPECTED_AGENTS), hint="AGENTS=… make subset"))
        return "\n".join(body)

    versions = " · ".join(
        f'{DISPLAY.get(a["agent"], a["agent"])} {a["version"]}' for a in arms
    )
    cells_n = max((a["stats"]["cells"] for a in arms), default=0)
    baseline_label = baseline["label"]
    pairs = [pair_for_display(baseline, a) for a in arms if a is not baseline]
    cell_txt = f"{cells_n} scoreable cells (task-side cells excluded)"
    body.append(
        f'<div class="sub">Latest release of each agent in <code>results/jobs/</code> · '
        f'{esc(versions)} · {cell_txt} · Terminal-Bench 2.0, '
        f"same model <code>opencode-go/deepseek-v4.1-flash</code> for the zen arms, one Docker sandbox, each task's own verifier.</div>"
    )

    # cards
    cards = []
    pair_by_arm = {id(p["other"]): p for p in pairs}
    for a in arms:
        s = a["stats"]
        color = a["color"]
        if id(a) in pair_by_arm:
            p = pair_by_arm[id(a)]
            extra = f'{delta_txt(p["delta"])} vs {esc(baseline_label)} · {pct_ci(p["ci"])}'
        else:
            extra = "baseline arm"
        cards.append(
            f'<div class="card"><div class="name"><span class="dot" style="background:{color}"></span>{esc(a["label"])} '
            f'<span class="muted">{esc(a["version"])}</span></div>'
            f'<div class="big">{pct(s["score"])}</div>'
            f'<div class="small">95 % CI {pct_ci(s["ci"])}<br>{esc(extra)}</div></div>'
        )
    for agent in missing:
        cards.append(
            f'<div class="card missing"><div class="name">{esc(DISPLAY.get(agent, agent))}</div>'
            f'<div class="big">not yet measured</div><div class="small">no run in results/jobs</div></div>'
        )
    body.append(f'<div class="cards">{"".join(cards)}</div>')

    if pairs:
        decided = [p for p in pairs if p["reading"] in ("better", "worse")]
        on_par = [p for p in pairs if p["reading"] == "on par"]
        unknown = [p for p in pairs if p["reading"] == "undetermined"]
        if decided:
            parts = [
                f'{esc(p["other"]["label"])} vs {esc(baseline_label)}: {delta_txt(p["delta"])} ({pct_ci(p["ci"])}), '
                f'perm p = {p["p"]:.3f} (McNemar {p["mcnemar_p"]:.3f}) → {esc(ca.verdict_label(p["reading"]))}'
                for p in decided
            ]
            body.append(f'<div class="note"><strong>Decided at this power:</strong> {"; ".join(parts)}.</div>')
        if on_par:
            parts = [
                f'{esc(p["other"]["label"])} vs {esc(baseline_label)}: {delta_txt(p["delta"])} ({pct_ci(p["ci"])})'
                for p in on_par
            ]
            body.append(
                f'<div class="note"><strong>On par (±{ca.DELTA_EQUIVALENCE * 100:g} pts):</strong> '
                f'{"; ".join(parts)} — the 95 % CI sits inside ±δ.</div>'
            )
        if unknown:
            parts = [
                f'{esc(p["other"]["label"])} vs {esc(baseline_label)}: {delta_txt(p["delta"])} ({pct_ci(p["ci"])}), '
                f'perm p = {p["p"]:.3f} (McNemar {p["mcnemar_p"]:.3f})'
                for p in unknown
            ]
            lead = "Undetermined (underpowered):" if decided else (
                f'No arm separates from <strong>{esc(baseline_label)}</strong> on correctness at this power:'
            )
            body.append(
                f'<div class="note"><strong>{lead}</strong> {"; ".join(parts)}. '
                "A difference needs the CI clear of zero and the paired sign-flip permutation p &lt; 0.10 "
                "(McNemar kept as a secondary diagnostic); read the table as one instrument, not a ranking.</div>"
            )

    body.append("<h2>Arms</h2>")
    body.append(arm_table(arms, baseline))
    c_note = contamination_notice(arms)
    if c_note:
        body.append(c_note)
    body.append(missing_notice(missing, hint="AGENTS=hermes TASK_FILE=docs/tb2-comparison-27.txt ./scripts/bench.sh run subset"))

    body.append("<h2>Scoring</h2>")
    body.append(score_section(arms, pairs))
    body.append("<h2>Reliability</h2>")
    body.append(reliability_section(arms, pairs))

    body.append("<h2>Charts</h2>")
    score_rows = [
        {"label": a["short"], "value": a["stats"]["score"] * 100, "lo": a["stats"]["ci"][0] * 100,
         "hi": a["stats"]["ci"][1] * 100, "color": a["color"],
         "text": f'{a["stats"]["score"] * 100:.1f} %'}
        for a in arms
    ]
    body.append(
        '<div class="chart">'
        + hbar_svg(
            "Solve rate by arm",
            f"mean of per-cell pass rates over {cells_n} scoreable cells · whiskers: 95 % task-bootstrap CI",
            score_rows, y_max=100.0, unit="%",
        )
        + "</div>"
    )
    tok_rows = [
        {"label": a["short"], "value": (a["stats"]["tokens_per_solved"] or 0) / 1000.0,
         "color": a["color"], "text": fmt_tok(a["stats"]["tokens_per_solved"]) + " / solved"}
        for a in arms
    ]
    body.append(
        '<div class="chart">'
        + hbar_svg(
            "Tokens per solved task",
            "input (incl. cache) + output tokens ÷ solved trials, thousands — lower is leaner",
            tok_rows, unit="k",
        )
        + "</div>"
    )

    if pairs:
        body.append(f"<h2>Pairwise vs {esc(baseline_label)}</h2>")
        body.append(pairwise_table(pairs, esc(baseline_label)))
        pair_note = "Pairing is by task on TB2 cells. "
        body.append(
            '<div class="sub">' + pair_note +
            "The delta is the mean per-cell pass-rate difference, the CI resamples cells "
            "(never trials), and McNemar runs on the cells that crossed the 0.5 line. A delta whose CI includes zero is not a finding.</div>"
        )
    body.append('<p class="muted">Every run, per-task detail and the all-runs view: <a href="runs.html">Runs</a> · <a href="overall.html">Overall</a>.</p>')
    return page("Summary", "summary", "", "\n".join(body))


def render_overall_page(jobs: list[dict], task_side: dict[str, str]) -> str:
    comp = [j for j in jobs if j["kind"] == "comparison"]
    pools = agent_pools(comp, task_side) if comp else []
    arms = arms_from_jobs(comp, task_side) if comp else []
    baseline = pick_baseline(pools)
    body: list[str] = []
    body.append("<h1>Overall comparison — all runs</h1>")
    if not pools:
        body.append('<div class="sub">No comparison run in results/jobs yet.</div>')
        return page("Overall", "overall", "", "\n".join(body))
    dates = [j["started_at"][:10] for j in comp if j["started_at"]]
    span = f"{min(dates)} → {max(dates)}" if dates else "—"
    n_trials = sum(len(j["rows"]) for j in comp)
    body.append(
        f'<div class="sub">Every comparison run in <code>results/jobs/</code> pooled per agent — '
        f"{len(comp)} run(s), {n_trials} trials, {esc(span)}. All versions of an agent are pooled here; "
        f"the latest-release comparison is on the <a href=\"index.html\">Summary</a> page.</div>"
    )
    missing = expected_agents(pools)
    body.append(missing_notice(missing, hint="AGENTS=hermes TASK_FILE=docs/tb2-comparison-27.txt ./scripts/bench.sh run subset"))
    if any(len(p["versions"]) > 1 for p in pools):
        body.append('<div class="note">Versions are mixed in at least one pooled row — treat it as history, not a release result.</div>')

    pairs = []
    if baseline is not None:
        for a in pools:
            if a is not baseline:
                pairs.append(pair_for_display(baseline, a))
    pair_by_arm = {id(p["other"]): p for p in pairs}
    rows = []
    for a in pools:
        s = a["stats"]
        delta = "—"
        if id(a) in pair_by_arm:
            p = pair_by_arm[id(a)]
            delta = f'{delta_txt(p["delta"])} <span class="muted">({pct_ci(p["ci"])})</span>'
        elif baseline is not None and a is baseline:
            delta = '<span class="chip info">baseline</span>'
        exc = ", ".join(f"{k} ×{v}" for k, v in sorted(s["exceptions"].items())) or "—"
        rows.append(
            [
                f'<strong>{esc(a["label"])}</strong>',
                f'<code>{esc(a["version"])}</code>',
                str(len(a["jobs"])),
                f'{s["solved"]}/{s["attempts"]}',
                f'<strong>{pct(s["score"])}</strong> <span class="muted">({pct_ci(s["ci"])})</span>',
                delta,
                fmt_min(s["median_agent_seconds"]),
                fmt_tok_detail(s),
                fmt_money_or_est(s["cost_per_solved"], s.get("est_cost_per_solved"), complete=s.get("cost_reported_complete", True)),
                esc(exc),
            ]
        )
    body.append("<h2>By agent (all runs pooled)</h2>")
    body.append(
        table(
            ["agent", "versions", "runs", "solved", "score (95 % task-bootstrap CI)",
             "vs moca", "median agent time", "tokens / solved", "$ / solved", "exceptions"],
            rows, num_cols={2, 3, 4, 6, 7, 8},
        )
    )
    c_note = contamination_notice(pools)
    if c_note:
        body.append(c_note)
    cells_n = max((a["stats"]["cells"] for a in pools), default=0)
    body.append("<h2>Scoring</h2>")
    body.append(score_section(pools, pairs))
    body.append("<h2>Reliability</h2>")
    body.append(reliability_section(pools, pairs))
    body.append("<h2>Charts</h2>")
    body.append(
        '<div class="chart">'
        + hbar_svg(
            "Solve rate by agent (all runs)",
            f"mean of per-cell pass rates over {cells_n} scoreable cells · whiskers: 95 % task-bootstrap CI",
            [{"label": a["short"], "value": a["stats"]["score"] * 100, "lo": a["stats"]["ci"][0] * 100,
              "hi": a["stats"]["ci"][1] * 100, "color": a["color"]} for a in pools],
            y_max=100.0, unit="%",
        )
        + "</div>"
    )
    body.append(
        '<div class="chart">'
        + hbar_svg(
            "Tokens per solved task by agent (all runs)",
            "input (incl. cache) + output tokens ÷ solved trials, thousands",
            [{"label": a["short"], "value": (a["stats"]["tokens_per_solved"] or 0) / 1000.0,
              "color": a["color"], "text": fmt_tok(a["stats"]["tokens_per_solved"]) + " / solved"} for a in pools],
            unit="k",
        )
        + "</div>"
    )
    if pairs:
        body.append("<h2>Pairwise vs moca</h2>")
        body.append(pairwise_table(pairs, esc(baseline["label"]) if baseline is not None else ""))

    if arms:
        body.append("<h2>Arms across all runs</h2>")
        body.append(arm_table(arms, pick_baseline(arms)))
    body.append('<p class="muted">Per-run pages: <a href="runs.html">Runs</a>.</p>')
    return page("Overall", "overall", "", "\n".join(body))


# --- history page (moca release timeline, instrument-aware) -------------------

# Frozen core instruments the history page can recognise from a job's task list.
# A core job whose name carries `-confirm` is a Stage-2 confirmation subset, never
# a release row; an unrecognised task set (e.g. a legacy or synthetic job) is
# labelled simply `core` rather than guessed into one of the instruments.
_CORE_INSTRUMENTS: list[tuple[str, frozenset[str]]] = []
for _label, _list_path in (("core-v2", REPO / "docs" / "tb2-core-v2.txt"),
                           ("core-v1", REPO / "docs" / "tb2-core-v1.txt")):
    if _list_path.is_file():
        _names = frozenset(
            line.split()[0] for line in _list_path.read_text().splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        )
        _CORE_INSTRUMENTS.append((_label, _names))
_CORE_INSTRUMENT_SIZES = {label: len(names) for label, names in _CORE_INSTRUMENTS}


def core_instrument(task_names: list[str] | None) -> str:
    """The frozen core instrument a job's task list matches, else `core`."""
    names = frozenset(task_names or [])
    for label, known in _CORE_INSTRUMENTS:
        if names and names == known:
            return label
    return "core"


def job_label(name: str) -> str:
    """The JOB_LABEL slug inside a job name (cab-<profile>[-s<k>of<n>][-<label>]-<stamp>-<pid>)."""
    parts = name.split("-")
    if len(parts) < 3 or parts[0] != "cab":
        return ""
    rest = parts[2:]
    if rest and rest[0].startswith("s") and "of" in rest[0]:
        rest = rest[1:]
    out = []
    for part in rest:
        if len(part) == 8 and part.isdigit():
            break
        out.append(part)
    return "-".join(out)


def _iso(stamp: str | None) -> dt.datetime | None:
    if not stamp:
        return None
    try:
        return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None


def moca_history(jobs: list[dict], task_side: dict[str, str]) -> list[dict]:
    """One row per (moca version, core instrument): score, tokens/time, solved and the
    core job. Core-v1 and core-v2 rows never pool — they are different frozen
    instruments and a version re-measured on the new one gets its own row; `-confirm`
    subset jobs are skipped (they re-measure a cell, they are not a release)."""
    core_jobs: list[dict] = []
    for job in jobs:
        if job["kind"] != "core":
            continue
        if {r["agent"] for r in job["rows"]} != {"moca"}:
            continue
        if len({r.get("version") or "?" for r in job["rows"]}) != 1:
            continue
        if "confirm" in job_label(job["name"]).split("-"):
            continue
        core_jobs.append(job)

    def ver(job: dict) -> str:
        return job["rows"][0].get("version") or "?"

    versions = sorted({ver(j) for j in core_jobs})
    rows: list[dict] = []
    for version in versions:
        cs = [j for j in core_jobs if ver(j) == version]
        instruments = sorted({core_instrument(j.get("task_names")) for j in cs}) or [""]
        for instr in instruments:
            group = [j for j in cs if core_instrument(j.get("task_names")) == instr]
            core = max(group, key=lambda j: (j["started_at"], j["name"])) if group else None
            if core is None:
                continue
            rows.append(_history_row(version, instr, core, task_side))
    return rows


def _history_row(version: str, instr: str, core: dict, task_side: dict[str, str]) -> dict:
    arms = arms_from_jobs([core], task_side)
    c_arm = arms[0] if arms else None
    stats = c_arm["stats"] if c_arm else None
    started = core.get("started_at") or ""
    return {
        "version": version,
        "instrument": instr or "—",
        "date": started[:10] if started else "—",
        "score": (stats["score"], stats["ci"]) if stats else None,
        "tokens_per_solved": stats.get("tokens_per_solved") if stats else None,
        "median_agent_seconds": stats.get("median_agent_seconds") if stats else None,
        "p90_agent_seconds": stats.get("p90_agent_seconds") if stats else None,
        "solved": stats.get("solved") if stats else None,
        "attempts": stats.get("attempts") if stats else None,
        "exceptions": stats.get("exceptions") if stats else {},
        "core_job": core["name"],
    }


def svg_trend(rows: list[dict], instrument: str | None = None) -> str:
    """Deterministic line + whisker chart of overall score by version (dark palette).

    One chart per core instrument on the history page: `instrument` puts the instrument
    label in the chart title (the x labels then carry the plain version)."""
    width, height = 880, 230
    left, right, top, bottom = 58, 24, 54, 42
    plot_w, plot_h = width - left - right, height - top - bottom
    n = len(rows)
    multiple = len({r.get("instrument") for r in rows}) > 1
    title = "moca score by version" + (f" — {instrument}" if instrument else "")
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        'font-family="system-ui, -apple-system, Segoe UI, sans-serif" role="img">',
        f'<text x="8" y="22" font-size="15" font-weight="600" fill="#f1f5f9">{esc(title)}</text>',
        f'<text x="8" y="40" font-size="11.5" fill="#94a3b8">{esc("core score (TB2-only; the authored arm was dropped 2026-12-26) · whiskers: 95 % task-bootstrap CI")}</text>',
    ]
    for i in range(5):
        val = i * 25
        y = top + plot_h * (1 - i / 4)
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="#223047" stroke-width="1"/>')
        out.append(f'<text x="{left - 8}" y="{y + 4:.1f}" font-size="10.5" fill="#94a3b8" text-anchor="end">{val}%</text>')

    def x_at(idx: int) -> float:
        return left + plot_w / 2 if n == 1 else left + plot_w * idx / (n - 1)

    prev: tuple[float, float] | None = None
    for idx, row in enumerate(rows):
        x = x_at(idx)
        label = row["version"]
        if multiple and row.get("instrument") not in ("", "—", None):
            label += f" · {str(row['instrument']).replace('core-', '')}"
        out.append(f'<text x="{x:.1f}" y="{height - 12}" font-size="11" fill="#cbd5e1" text-anchor="middle">{esc(label)}</text>')
        if not row["score"]:
            out.append(f'<circle cx="{x:.1f}" cy="{top + plot_h - 6:.1f}" r="3.5" fill="none" stroke="#94a3b8" stroke-width="1.5"/>')
            prev = None
            continue
        score, (lo, hi) = row["score"]
        y = top + plot_h * (1 - score)
        if prev is not None:
            out.append(f'<line x1="{prev[0]:.1f}" y1="{prev[1]:.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="#60a5fa" stroke-width="2"/>')
        y_hi = top + plot_h * (1 - hi)
        y_lo = top + plot_h * (1 - lo)
        out.append(f'<line x1="{x:.1f}" y1="{y_hi:.1f}" x2="{x:.1f}" y2="{y_lo:.1f}" stroke="#e2e8f0" stroke-width="1.5"/>')
        out.append(f'<line x1="{x - 5:.1f}" y1="{y_hi:.1f}" x2="{x + 5:.1f}" y2="{y_hi:.1f}" stroke="#e2e8f0" stroke-width="1.5"/>')
        out.append(f'<line x1="{x - 5:.1f}" y1="{y_lo:.1f}" x2="{x + 5:.1f}" y2="{y_lo:.1f}" stroke="#e2e8f0" stroke-width="1.5"/>')
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#60a5fa"/>')
        out.append(f'<text x="{x:.1f}" y="{y - 9:.1f}" font-size="11" fill="#cbd5e1" text-anchor="middle">{score * 100:.1f} %</text>')
        prev = (x, y)
    out.append("</svg>")
    return "\n".join(out)


def render_history_page(jobs: list[dict], task_side: dict[str, str]) -> str:
    rows = moca_history(jobs, task_side)
    body: list[str] = ["<h1>moca release history</h1>"]
    if not rows:
        body.append(
            '<div class="note">No core runs yet. Run <code>AGENTS=moca JOB_LABEL=vX ./scripts/bench.sh run core -y</code> '
            "and rebuild the site (<code>make site</code>).</div>"
        )
        return page("History", "history", "", "\n".join(body))
    instruments = []
    for r in rows:
        if r["instrument"] != "—" and r["instrument"] not in instruments:
            instruments.append(r["instrument"])
    detail = ", ".join(
        f"{label} ({_CORE_INSTRUMENT_SIZES[label]} cells × 3 attempts)"
        if label in _CORE_INSTRUMENT_SIZES else label
        for label in instruments
    ) or "core"
    body.append(
        f'<div class="sub">moca release timeline on the frozen core instruments ({esc(detail)}, '
        "<code>AGENTS=moca</code>); scores are TB2-only (the authored arm was dropped 2026-12-26). "
        "Chart and table are split per core instrument — rows never pool across instruments.</div>"
    )

    def pair_txt(pair) -> str:
        if not pair:
            return "—"
        return f'<strong>{pct(pair[0])}</strong> <span class="muted">({pct_ci(pair[1])})</span>'

    # One chart + one table per core instrument, in frozen-instrument order (core-v2,
    # core-v1, …) with any unrecognised `core` label last.
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(r["instrument"], []).append(r)
    order = [label for label, _ in _CORE_INSTRUMENTS if label in groups]
    order += sorted(label for label in groups if label not in order)
    for label in order:
        grp = groups[label]
        size = _CORE_INSTRUMENT_SIZES.get(label)
        suffix = f' <span class="muted">({size} cells × 3 attempts)</span>' if size else ""
        body.append(f"<h2>{esc(label)}{suffix}</h2>")
        body.append('<div class="chart">' + svg_trend(grp, instrument=label if label in _CORE_INSTRUMENT_SIZES else None) + "</div>")
        trows = []
        for r in grp:
            exc = ", ".join(f"{k} ×{v}" for k, v in sorted((r["exceptions"] or {}).items())) or "—"
            links = []
            if r["core_job"]:
                links.append(f'<a href="runs/{esc(r["core_job"])}.html">core</a>')
            trows.append(
                [
                    f'<strong>{esc(r["version"])}</strong>',
                    esc(r["date"]),
                    pair_txt(r["score"]),
                    fmt_tok(r["tokens_per_solved"]) if r["tokens_per_solved"] is not None else "—",
                    f'{fmt_min(r["median_agent_seconds"])} / {fmt_min(r["p90_agent_seconds"])}',
                    f'{r["solved"]}/{r["attempts"]}' if r["attempts"] is not None else "—",
                    esc(exc),
                    " · ".join(links) or "—",
                ]
            )
        body.append(
            table(
                ["version", "date", "score (95 % CI)",
                 "tokens / solved", "median / p90 agent time", "solved", "exceptions", "runs"],
                trows,
                num_cols={3, 4, 5},
            )
        )
    body.append(
        '<div class="sub">Core cannot resolve below ~20 pts at k = 3 — read a flat row as '
        '\"no regression detected at core resolution\", not as equality.</div>'
    )
    return page("History", "history", "", "\n".join(body))


def run_score(arm: dict) -> str:
    s = arm["stats"]
    return f'{pct(s["score"])} <span class="muted">({pct_ci(s["ci"])})</span>'


def render_runs_page(jobs: list[dict], task_side: dict[str, str]) -> str:
    body = ["<h1>Runs</h1>"]
    body.append(
        f'<div class="sub">{len(jobs)} run(s) in <code>results/jobs/</code> — the comparison runs, core gates and the smoke gates. '
        "Each links to its own page (summary, per-task table, charts).</div>"
    )
    if not jobs:
        body.append('<div class="note">No runs yet.</div>')
        return page("Runs", "runs", "", "\n".join(body))
    rows = []
    for job in sorted(jobs, key=lambda j: (j["started_at"], j["name"]), reverse=True):
        arms = arms_from_jobs([job], task_side)
        date = job["started_at"][:16].replace("T", " ") if job["started_at"] else "—"
        for arm in arms:
            s = arm["stats"]
            profile_chip = f'<span class="chip{" warn" if job["kind"] != "comparison" else ""}">{esc(job["profile"])}</span>'
            score = (
                run_score(arm)
                if job["kind"] == "comparison"
                else f'{s["solved"]}/{s["attempts"]} trials <span class="muted">({pct(s["score"])})</span>'
            )
            rows.append(
                [
                    f'<a href="runs/{esc(job["name"])}.html"><code>{esc(job["name"])}</code></a>',
                    esc(date),
                    profile_chip,
                    f'<strong>{esc(arm["label"])}</strong>',
                    esc(arm["version"]),
                    f'<code>{esc(arm["model"])}</code>',
                    str(job["tasks"] or "—"),
                    f'{s["solved"]}/{s["attempts"]}',
                    score,
                ]
            )
    body.append(
        table(
            ["run", "started (UTC)", "profile", "agent", "version", "model", "tasks", "solved", "score"],
            rows, num_cols={6, 7},
        )
    )
    return page("Runs", "runs", "", "\n".join(body))


SHOWN_KNOBS = frozenset({
    "AGENTS", "HARBOR_PYTHON", "HARBOR_VERSION", "HERMES_BASE_URL", "HERMES_VERSION",
    "JOB_LABEL", "MOCA_MAX_STEPS", "MOCA_MODE", "MOCA_VERSION", "N_ATTEMPTS",
    "N_CONCURRENT", "OPENCODE_VERSION", "PI_VERSION", "SHARD", "TASK_FILE",
    "TASK_NAMES", "ZEN_EFFORT", "ZEN_MODEL",
})
SHOWN_AGENT_KWARGS = frozenset({
    "version", "max_steps", "mode", "effort", "opencode_config",
    "reasoning_effort", "max_turns", "default_tools",
})


def _shown_knobs(manifest: dict) -> dict:
    """Only current-schema knobs go on a page; retired keys in older manifests stay hidden."""
    return {k: v for k, v in (manifest.get("knobs") or {}).items() if k in SHOWN_KNOBS}


def _shown_agents(manifest: dict) -> list:
    """Agent metadata with only current kwargs keys shown (retired fields stay hidden)."""
    out: list = []
    for entry in manifest.get("agents") or []:
        if not isinstance(entry, dict):
            continue
        item = dict(entry)
        kwargs = entry.get("kwargs")
        if isinstance(kwargs, dict):
            item["kwargs"] = {k: v for k, v in kwargs.items() if k in SHOWN_AGENT_KWARGS}
        out.append(item)
    return out


def render_run_page(job: dict, task_side: dict[str, str]) -> str:
    arms = arms_from_jobs([job], task_side)
    manifest = job["manifest"] or {}
    body: list[str] = []
    body.append(f'<h1>{esc(job["name"])}</h1>')
    chips = [f'<span class="chip info">{esc(job["profile"])}</span>']
    if job["started_at"]:
        chips.append(f'<span class="chip">{esc(job["started_at"][:16].replace("T", " "))} UTC</span>')
    if manifest.get("duration_s") is not None:
        chips.append(f'<span class="chip">{manifest["duration_s"] / 3600:.1f} h wall</span>')
    if (manifest.get("harbor") or {}).get("version"):
        chips.append(f'<span class="chip">Harbor {esc(manifest["harbor"]["version"])}</span>')
    if job["tasks"]:
        chips.append(f'<span class="chip">{job["tasks"]} tasks</span>')
    n_attempts = (job["config"] or {}).get("n_attempts") or (manifest.get("config") or {}).get("n_attempts")
    if n_attempts:
        chips.append(f'<span class="chip">{n_attempts} attempts</span>')
    total_contam = sum(a["stats"].get("contaminated_trials") or 0 for a in arms)
    if total_contam:
        chips.append(f'<span class="chip warn">contaminated ×{total_contam}</span>')
    else:
        chips.append('<span class="chip good">integrity clean</span>')
    body.append(f'<div class="sub">{" ".join(chips)}</div>')
    body.append('<p class="muted"><a href="../runs.html">← all runs</a> · <a href="../index.html">summary</a> · <a href="../overall.html">overall</a></p>')

    body.append("<h2>Summary</h2>")
    rows = []
    for a in arms:
        s = a["stats"]
        exc = ", ".join(f"{k} ×{v}" for k, v in sorted(s["exceptions"].items())) or "—"
        rows.append(
            [
                f'<strong>{esc(a["label"])}</strong>',
                esc(a["version"]),
                f'<code>{esc(a["model"])}</code>',
                str(s["cells"]),
                f'{s["solved"]}/{s["attempts"]}',
                f'<strong>{pct(s["score"])}</strong> <span class="muted">({pct_ci(s["ci"])})</span>',
                str(s["no_verdict"]),
                fmt_min(s["median_agent_seconds"]),
                f'{fmt_tok(s["input_tokens"])} / {fmt_tok(s["output_tokens"])}',
                fmt_money_or_est(s["cost_usd"] if s["cost_usd"] > 0 else None, s.get("est_cost_usd"), complete=s.get("cost_reported_complete", True)),
                fmt_money_or_est(s["cost_per_solved"], s.get("est_cost_per_solved"), complete=s.get("cost_reported_complete", True)),
                esc(exc),
            ]
        )
    body.append(
        table(
            ["agent", "version", "model", "cells", "solved", "score (95 % task-bootstrap CI)", "no verdict",
             "median agent time", "tokens in / out", "cost", "$ / solved", "exceptions"],
            rows, num_cols={3, 4, 5, 6, 7, 9, 10},
        )
    )
    notice = telemetry_notice(arms)
    if notice:
        body.append(notice)
    if job["kind"] == "core":
        body.append(
            '<div class="note"><strong>Core release gate</strong> run — frozen core-v2 cells; the regression gate '
            "(<code>scripts/regress.py</code>) reads this job.</div>"
        )
    elif job["kind"] != "comparison":
        body.append('<div class="note">This is a pipeline/gate run (smoke), not a comparison measurement — the score is a single hello-world task.</div>')

    if len(arms) == 1:
        arm = arms[0]
        cells = arm["cells"]
        tasks = sorted(cells)
        body.append("<h2>Charts</h2>")
        rate_rows = []
        for t in tasks:
            c = cells[t]
            solved_k = int(round(sum(c["rates"]))) if c["rates"] else 0
            rate_val = (c["rate"] * 100) if c["rate"] is not None else 0.0
            rate_rows.append(
                {
                    "label": t,
                    "value": rate_val,
                    "color": arm["color"] if c["scoreable"] else "#cbd5e1",
                    "text": f"{solved_k}/{len(c['rates'])}" if c["rates"] else "no verdict",
                    "muted": not c["scoreable"],
                }
            )
        body.append(
            '<div class="chart">'
            + hbar_svg(
                "Per-task solve rate",
                "solved / scored attempts per cell · grey = excluded task-side cell",
                rate_rows, y_max=100.0, unit="%", row_h=22, label_w=230,
            )
            + "</div>"
        )
        tok_rows = []
        for t in tasks:
            c = cells[t]
            tok = sum((r.get("input_tokens") or 0) + (r.get("output_tokens") or 0) for r in c["rows"])
            tok_rows.append(
                {
                    "label": t,
                    "value": tok / 1000.0,
                    "color": arm["color"] if c["scoreable"] else "#cbd5e1",
                    "text": fmt_tok(tok),
                    "muted": not c["scoreable"],
                }
            )
        body.append(
            '<div class="chart">'
            + hbar_svg(
                "Tokens per task (all attempts)",
                "input (incl. cache) + output, summed over the cell's trials",
                tok_rows, unit="k", row_h=22, label_w=230,
            )
            + "</div>"
        )

    body.append("<h2>Per task</h2>")
    for a in arms:
        cells = a["cells"]
        rows = []
        for t in sorted(cells):
            c = cells[t]
            scored = len(c["rates"])
            k = int(round(sum(c["rates"]))) if c["rates"] else 0
            wlo, whi = br.wilson(k, scored) if scored else (0.0, 0.0)
            rate = pct(c["rate"]) if c["rate"] is not None else "—"
            ci = f'<span class="muted">({wlo * 100:.0f}–{whi * 100:.0f} %)</span>' if scored else ""
            secs = [r["agent_seconds"] for r in c["rows"] if r.get("agent_seconds") is not None]
            tok = sum((r.get("input_tokens") or 0) + (r.get("output_tokens") or 0) for r in c["rows"])
            excs = sorted({r.get("exception") for r in c["rows"] if r.get("exception")})
            chips = []
            if not c["scoreable"]:
                chips.append('<span class="chip warn">excluded (task-side)</span>')
            if c["no_verdict"]:
                chips.append(f'<span class="chip warn">no verdict ×{c["no_verdict"]}</span>')
            c_contam = sum(1 for r in c["rows"] if r.get("contaminated"))
            if c_contam:
                chips.append(f'<span class="chip warn">contaminated ×{c_contam}</span>')
            if not chips and scored and c["rate"] == 1.0:
                chips.append('<span class="chip pass">pass</span>')
            if not chips and scored and c["rate"] == 0.0:
                chips.append('<span class="chip fail">fail</span>')
            rows.append(
                [
                    f'<code>{esc(t)}</code>',
                    str(len(c["rows"])),
                    f'{k}/{scored}' if scored else "—",
                    f"{rate} {ci}",
                    fmt_min(ca.median(secs)) if secs else "—",
                    fmt_tok(tok),
                    esc(", ".join(excs)) if excs else "—",
                    " ".join(chips) or "—",
                ]
            )
        if len(arms) > 1:
            body.append(f'<h3>{esc(a["label"])} · {esc(a["version"])}</h3>')
        body.append(
            table(
                ["task", "trials", "solved", "rate (95 % Wilson)", "median agent time", "tokens", "exceptions", "verdict"],
                rows, num_cols={1, 2, 4, 5},
            )
        )

    # manifest / config record
    body.append("<h2>Run record</h2>")
    ds = manifest.get("dataset") or {}
    ds_label = " ".join(str(x) for x in (ds.get("name"), ds.get("version")) if x) or None
    repo_meta = manifest.get("repo") or {}
    repo_txt = f'{repo_meta.get("short")} (dirty={repo_meta.get("dirty")}'
    if "dirty_bench" in repo_meta:
        repo_txt += f', dirty_bench={repo_meta.get("dirty_bench")}'
    repo_txt += ")"
    meta_rows = []
    for key, value in (
        ("harbor", (manifest.get("harbor") or {}).get("version")),
        ("dataset", ds_label),
        ("task list sha256", ds.get("task_list_sha256")),
        ("repo commit", repo_txt),
        ("started", manifest.get("started_at")),
        ("finished", manifest.get("finished_at")),
        ("shard", manifest.get("shard") or "—"),
    ):
        if value not in (None, ""):
            meta_rows.append([f"<strong>{esc(key)}</strong>", f"<code>{esc(value)}</code>"])
    if meta_rows:
        body.append(table(["field", "value"], meta_rows))
    knobs_dict = _shown_knobs(manifest)
    if knobs_dict:
        knobs = " · ".join(f"{esc(k)}={esc(v)}" for k, v in sorted(knobs_dict.items()) if v not in ("", None))
        if knobs:
            body.append(f'<p class="sub"><strong>knobs:</strong> <code>{knobs}</code></p>')
    agents_meta = _shown_agents(manifest)
    if agents_meta:
        body.append(f'<p class="sub"><strong>agents:</strong> <code>{esc(json.dumps(agents_meta, ensure_ascii=False))}</code></p>')
    return page(job["name"], "runs", "../", "\n".join(body))


# --- main ---------------------------------------------------------------------

def build(jobs_dir: Path, out_dir: Path) -> None:
    task_side = br.task_side_tasks(REPO)
    jobs = load_jobs(jobs_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    runs_dir = out_dir / "runs"
    runs_dir.mkdir(exist_ok=True)

    (out_dir / "style.css").write_text(CSS.strip() + "\n")
    (out_dir / "index.html").write_text(render_summary_page(jobs, task_side))
    (out_dir / "overall.html").write_text(render_overall_page(jobs, task_side))
    (out_dir / "history.html").write_text(render_history_page(jobs, task_side))
    visible = [j for j in jobs if j["kind"] != "other"]
    (out_dir / "runs.html").write_text(render_runs_page(visible, task_side))

    keep = set()
    for job in visible:
        target = runs_dir / f"{job['name']}.html"
        target.write_text(render_run_page(job, task_side))
        keep.add(target.name)
    for stale in runs_dir.glob("*.html"):
        if stale.name not in keep:
            stale.unlink()

    n_comp = sum(1 for j in visible if j["kind"] == "comparison")
    print(f"site: {out_dir} — {len(visible)} run page(s) ({n_comp} comparison), 5 index pages")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the static comparison site from results/jobs.")
    parser.add_argument("--jobs-dir", default=str(REPO / "results" / "jobs"))
    parser.add_argument("--out-dir", default=str(REPO / "site"))
    opts = parser.parse_args()
    jobs_dir = Path(opts.jobs_dir)
    if not jobs_dir.is_dir():
        sys.exit(f"build_site: no job store at {jobs_dir}")
    build(jobs_dir, Path(opts.out_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
