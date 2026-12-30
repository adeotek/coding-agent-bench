#!/usr/bin/env python3
"""Contract tests for scripts/compare_arms.py — the five-arm comparison math (no spend).

Builds a tiny synthetic job store (two single-agent jobs, three attempts per
cell) and checks: the score is the mean of per-cell pass rates; task-side cells
are excluded from every score; the token ratio is B/A aggregated over cells; the
bootstrap is deterministic for a fixed seed; the exact McNemar values match the
table the pre-registration quotes; and the SVG writers emit the expected marks.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("compare_arms", REPO / "scripts" / "compare_arms.py")
assert spec and spec.loader
ca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ca)

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def trial(job_dir: Path, task: str, n: int, reward: float, in_tok: int, out_tok: int, seconds: float,
          agent: str | None = None, exception: str | None = None, reasoning: int | None = None) -> None:
    d = job_dir / f"{task}__{n:04d}"
    d.mkdir(parents=True, exist_ok=True)
    start = "2026-12-17T00:00:00+00:00"
    (d / "result.json").write_text(json.dumps({
        "task_name": task,
        "trial_name": d.name,
        "agent_info": {"name": agent or job_dir.name, "version": "vX", "model_info": {"name": "m"}},
        "agent_result": {"n_input_tokens": in_tok, "n_cache_tokens": in_tok // 2,
                         "n_output_tokens": out_tok, "cost_usd": 0.001},
        "verifier_result": {"rewards": {"reward": reward}},
        "exception_info": {"exception_type": exception} if exception else None,
        "started_at": start,
        "finished_at": start,
        "agent_execution": {"started_at": start, "finished_at": f"2026-12-17T00:{int(seconds // 60):02d}:{int(seconds % 60):02d}+00:00"},
    }))
    if reasoning is not None:
        agent_dir = d / "agent"
        agent_dir.mkdir(exist_ok=True)
        (agent_dir / "trajectory.json").write_text(json.dumps({
            "schema_version": "ATIF-v1.7",
            "steps": [],
            "final_metrics": {"total_completion_tokens": out_tok,
                              "extra": {"reasoning_tokens": reasoning}},
        }))


def make_store(tmp: Path) -> None:
    a, b = tmp / "arm-a", tmp / "arm-b"
    for job, reward_t1, tok in ((a, 1.0, 1000), (b, 1.0, 500)):
        scale = 1.0 if job is a else 0.5
        for n in range(3):
            trial(job, "task-one", n, reward_t1 if (job is a or n == 0) else 0.0, tok, 100, 60 * scale)
            trial(job, "task-two", n, 0.0, tok, 100, 120 * scale)
            trial(job, "configure-git-webserver", n, 1.0, 999999, 999999, 500)  # task-side → excluded


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        make_store(tmp)
        ca.JOBS = tmp
        arms, task_side = ca.load_arms([("A", "arm-a"), ("B", "arm-b")])
        check("load: two arms", [a["label"] for a in arms] == ["A", "B"], str(arms))
        check("load: task-side registry read", "configure-git-webserver" in task_side, str(task_side))
        cells = {a["label"]: ca.cells_of(a, task_side) for a in arms}
        stats = {a["label"]: ca.arm_stats(a, cells[a["label"]], task_side) for a in arms}
        check("score: A is 1/2 (task-one 3/3, task-two 0/3)", abs(stats["A"]["score"] - 0.5) < 1e-9, str(stats["A"]["score"]))
        check("score: B is 1/6 (task-one 1/3, task-two 0/3)", abs(stats["B"]["score"] - 1 / 6) < 1e-9, str(stats["B"]["score"]))
        check("task-side cell excluded from scored cells", stats["A"]["cells"] == 2, str(stats["A"]["cells"]))
        check("task-side tokens excluded from totals", stats["A"]["input_tokens"] == 2 * 3 * 1000, str(stats["A"]["input_tokens"]))
        check("tokens per solved = total / solved trials",
              abs(stats["A"]["tokens_per_solved"] - (stats["A"]["input_tokens"] + stats["A"]["output_tokens"]) / 3) < 1e-9,
              str(stats["A"]["tokens_per_solved"]))
        check("fresh input tokens = input − cache",
              stats["A"]["fresh_input_tokens"] == stats["A"]["input_tokens"] - stats["A"]["cache_tokens"],
              str(stats["A"]["fresh_input_tokens"]))
        check("tokens on failed trials: B's five 0-reward trials × (500+100)",
              stats["B"]["tokens_on_failed_trials"] == 5 * (500 + 100),
              str(stats["B"]["tokens_on_failed_trials"]))

        # reliability fields on a mixed arm: one cell 3/3, one cell 1/3
        make_job_c = tmp / "arm-c"
        for n in range(3):
            trial(make_job_c, "task-one", n, 1.0, 1000, 100, 60.0, agent="arm-a")
        for n, reward in enumerate((1.0, 0.0, 0.0)):
            trial(make_job_c, "task-two", n, reward, 1000, 100, 60.0, agent="arm-a")
        ca.JOBS = tmp
        arms_c, task_side_c = ca.load_arms([("C", "arm-c")])
        cells_c = ca.cells_of(arms_c[0], task_side_c)
        sc = ca.arm_stats(arms_c[0], cells_c, task_side_c)
        check("reliability: mixed_cells counts 0<rate<1 cells", sc["mixed_cells"] == 1, str(sc["mixed_cells"]))
        check("reliability: consistent_cells counts rate==1 cells", sc["consistent_cells"] == 1, str(sc["consistent_cells"]))
        check("reliability: maybe_cells counts rate>0 cells", sc["maybe_cells"] == 2, str(sc["maybe_cells"]))
        check("reliability: flake_ratio = mixed / cells", abs(sc["flake_ratio"] - 0.5) < 1e-9, str(sc["flake_ratio"]))
        check("tokens on failed trials: 2 failed rows × 1100",
              sc["tokens_on_failed_trials"] == 2 * 1100, str(sc["tokens_on_failed_trials"]))
        check("fresh input = 6 × (1000 − 500)", sc["fresh_input_tokens"] == 3000, str(sc["fresh_input_tokens"]))
        ca.JOBS = tmp

        shared, correctness, tok_ratios, speed_ratios = ca.pair_outcomes(arms, cells, task_side)
        check("pair: shared cells exclude task-side", shared == ["task-one", "task-two"], str(shared))
        p = correctness[0]
        check("pair: Δ = 0.5 − 1/6", abs(p["delta"] - (0.5 - 1 / 6)) < 1e-9, str(p))
        check("pair: discordant counts", (p["a_only"], p["b_only"]) == (1, 0), str((p["a_only"], p["b_only"])))
        check("pair: McNemar p for 1 discordant is 1.0", abs(p["p"] - 1.0) < 1e-9, str(p["p"]))
        tok = next(r for r in tok_ratios if r.get("metric") != "output")
        # A: 6 trials × (1000+100); B: 6 trials × (500+100) + same output
        check("token ratio: B ÷ A tokens", abs(tok["ratio"] - 3600 / 6600) < 1e-9, str(tok))
        sec = speed_ratios[0]
        check("speed ratio: B ÷ A median time", abs(sec["ratio"] - 0.5) < 1e-9, str(sec))

    # deterministic bootstrap + exact McNemar values the pre-registration quotes
    check("mcnemar(5,0)=0.0625", abs(ca.mcnemar_exact(5, 0) - 0.0625) < 1e-9)
    check("mcnemar(4,0)=0.125", abs(ca.mcnemar_exact(4, 0) - 0.125) < 1e-9)
    check("mcnemar(0,0)=1.0", ca.mcnemar_exact(0, 0) == 1.0)
    # verdict v2 (full-v3): paired sign-flip permutation p on per-cell rate differences is
    # the primary test; hierarchical bootstrap is a sensitivity check.
    check("permutation_p: no difference (all-zero diffs) → p = 1.0",
          ca.permutation_p([0.0] * 8, iters=500) == 1.0)
    check("permutation_p: consistent differences are extreme",
          ca.permutation_p([1.0] * 8, iters=2000) < 0.01, str(ca.permutation_p([1.0] * 8, iters=2000)))
    check("permutation_p: balanced noise is not significant",
          ca.permutation_p([0.1, -0.1] * 8, iters=2000) > 0.5,
          str(ca.permutation_p([0.1, -0.1] * 8, iters=2000)))
    check("permutation_p: deterministic for a fixed seed",
          ca.permutation_p([0.2] * 6 + [-0.1] * 4, iters=400)
          == ca.permutation_p([0.2] * 6 + [-0.1] * 4, iters=400))
    h_lo, h_hi = ca.hierarchical_ci([([1.0, 1.0, 0.0], [1.0, 0.0, 0.0])] * 6, iters=300)
    check("hierarchical_ci brackets the point delta (1/3)", h_lo <= 1 / 3 <= h_hi, f"{h_lo:.3f}..{h_hi:.3f}")
    v = [0.1, 0.2, 0.3, 0.4, 0.5]
    check("bootstrap is deterministic for a fixed seed", ca.boot_ci(v) == ca.boot_ci(v), str((ca.boot_ci(v), ca.boot_ci(v))))

    # verdict() — the single shared decision rule (D5/D6): CI clear of 0 AND p < 0.10;
    # on par when the CI sits inside ±δ; otherwise undetermined.
    check("verdict: CI inside ±5 pts is on par", ca.verdict(0.01, -0.04, 0.03, 0.5) == "on par")
    check("verdict: wide CI is undetermined", ca.verdict(0.01, -0.02, 0.10, 0.5) == "undetermined")
    check("verdict: CI clear of 0 and p<0.10 is better", ca.verdict(0.05, 0.01, 0.12, 0.05) == "better")
    check("verdict: CI clear of 0 but p>=0.10 is undetermined", ca.verdict(0.05, 0.01, 0.12, 0.2) == "undetermined")
    check("verdict: negative CI and p<0.10 is worse", ca.verdict(-0.05, -0.08, -0.01, 0.05) == "worse")
    check("verdict: δ override shrinks the on-par band",
          ca.verdict(-0.02, -0.03, -0.01, 0.4) == "on par"
          and ca.verdict(-0.02, -0.03, -0.01, 0.4, delta_equiv=0.02) == "undetermined")
    check("verdict label: on par prints the margin", ca.verdict_label("on par") == "on par (±5 pts)", ca.verdict_label("on par"))
    check("verdict label: undetermined is marked underpowered",
          ca.verdict_label("undetermined") == "undetermined (underpowered)", ca.verdict_label("undetermined"))
    check("verdict label: δ override shown in the label",
          ca.verdict_label("on par", 0.02) == "on par (±2 pts)", ca.verdict_label("on par", 0.02))
    check("ratio verdict: 0.8x with CI clear of 1 is better", ca.ratio_verdict(0.8, 0.7, 0.9) == "better")
    check("ratio verdict: 1.3x with CI clear of 1 is worse", ca.ratio_verdict(1.3, 1.1, 1.5) == "worse")
    check("ratio verdict: <20% separation is undetermined", ca.ratio_verdict(1.15, 1.01, 1.3) == "undetermined")
    check("ratio verdict: CI spanning 1 is undetermined", ca.ratio_verdict(0.85, 0.7, 1.05) == "undetermined")

    # a pooled arm: main job + top-up job, same agent/version/model
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        make_store(tmp)
        pool = tmp / "arm-pool"
        trial(pool, "task-one", 0, 1.0, 1000, 100, 60, agent="arm-a")
        trial(pool, "task-two", 0, 0.0, 1000, 100, 120, agent="arm-a")
        ca.JOBS = tmp
        pooled, _ = ca.load_arms([("P", "arm-a+arm-pool")])
        check("pooled arm: rows from both jobs", len(pooled[0]["rows"]) == 11, str(len(pooled[0]["rows"])))
        check("pooled arm: job spec recorded", pooled[0]["job"] == "arm-a+arm-pool", pooled[0]["job"])
        pcells = ca.cells_of(pooled[0], {})
        check("pooled arm: attempts accumulate per cell", pcells["task-one"]["attempts"] == 4, str(pcells["task-one"]["attempts"]))

    # the authored arm was dropped 2026-12-26: local-dataset jobs are refused as
    # benchmark arms, rows carry no instrument tag, and there is no D11 union merge
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        tb2 = tmp / "arm-tb2"
        auth = tmp / "arm-auth"
        for n in range(3):
            trial(tb2, "task-one", n, 1.0, 1000, 100, 60.0, agent="arm-a")
            trial(tb2, "task-two", n, 0.0, 1000, 100, 60.0, agent="arm-a")
            trial(auth, "auth-one", n, 1.0, 1000, 100, 60.0, agent="arm-a")
        (tb2 / "config.json").write_text(json.dumps({"datasets": [{"name": "terminal-bench", "version": "2.0"}]}))
        (auth / "config.json").write_text(json.dumps({"datasets": [{"path": "tasks/authored", "task_names": ["auth-one"]}]}))
        ca.JOBS = tmp
        arms_m, task_side_m = ca.load_arms([("A", "arm-tb2")])
        check("load_arms: rows are untagged (TB2-only)",
              "_instrument" not in arms_m[0]["rows"][0] and "instruments" not in arms_m[0],
              str(list(arms_m[0].keys())))
        try:
            ca.load_arms([("Auth", "arm-auth")])
            refused = False
        except SystemExit as exc:
            refused = "LOCAL dataset" in str(exc)
        check("load_arms: a local-dataset job is refused as a benchmark arm", refused)
        check("compare_arms: the D11 merge/combine helpers are gone",
              not hasattr(ca, "merge_arm_cells") and not hasattr(ca, "combine_instruments"))
        ms = ca.arm_stats(arms_m[0], ca.cells_of(arms_m[0], task_side_m), task_side_m)
        check("arm stats: TB2-only score on the two cells (0.5)", abs(ms["score"] - 0.5) < 1e-9, str(ms["score"]))

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        ca.svg_bar_chart(tmp / "c.svg", "Title", "Sub", ["a", "b"], [{"name": "x", "values": [1.0, 2.0], "errors": [(0.5, 1.5), (1.5, 2.5)]}], "%", y_max=10)
        s = (tmp / "c.svg").read_text()
        check("bar chart: svg with title, bars and error bars",
              "<svg" in s and "Title" in s and s.count("<rect") >= 3 and "<line" in s)
        ca.svg_heatmap(tmp / "m.svg", "T", "S", ["task-one"], ["A", "B"], {("task-one", "A"): 1.0, ("task-one", "B"): 0.0})
        h = (tmp / "m.svg").read_text()
        check("heatmap: draws rate labels", "3/3" in h and "0/3" in h, h[:200])

    # telemetry integrity: zero-token timeouts + legacy output<reasoning flags
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        job = tmp / "arm-telemetry"
        trial(job, "task-one", 0, 1.0, 1000, 100, 60.0, agent="arm-t")
        trial(job, "task-one", 1, 0.0, 0, 0, 30.0, agent="arm-t", exception="AgentTimeoutError")
        trial(job, "task-two", 0, 1.0, 1000, 100, 60.0, agent="arm-t", reasoning=5000)
        trial(job, "task-two", 1, 0.0, 0, 0, 30.0, agent="arm-t")  # scored zero-token, not a timeout
        ca.JOBS = tmp
        arms_t, task_side_t = ca.load_arms([("T", "arm-telemetry")])
        cells_t = ca.cells_of(arms_t[0], task_side_t)
        st = ca.arm_stats(arms_t[0], cells_t, task_side_t)
        check("telemetry: zero_token_scored_trials counts scored all-zero rows (2)",
              st["zero_token_scored_trials"] == 2, str(st["zero_token_scored_trials"]))
        check("telemetry: zero_token_timeouts counts only AgentTimeoutError rows (1)",
              st["zero_token_timeouts"] == 1, str(st["zero_token_timeouts"]))
        check("telemetry: reasoning_underreported_trials counts output < reasoning (1)",
              st["reasoning_underreported_trials"] == 1, str(st["reasoning_underreported_trials"]))
        check("telemetry audit label reports both findings",
              ca.telemetry_audit(st) == "1 timeout 0-tok; 1 scored 0-tok; 1 legacy out<reasoning",
              ca.telemetry_audit(st))
        warnings = ca.telemetry_warnings([st])
        check("telemetry warnings: timeout sentence says lower bound",
              any("1 timeout trial(s) missing token telemetry" in w and "lower bound" in w
                  for w in warnings), str(warnings))
        check("telemetry warnings: legacy sentence calls out non-comparable output",
              any("n_output_tokens < reasoning_tokens" in w and "not apples-to-apples" in w
                  for w in warnings), str(warnings))
        md = ca.render_markdown(arms_t, [st], ["task-one", "task-two"], [], [], [], {"T": cells_t}, {})
        check("markdown tokens table carries the telemetry audit column",
              "telemetry audit" in md and "1 timeout 0-tok; 1 scored 0-tok; 1 legacy out<reasoning" in md,
              md)
        check("markdown warns about missing telemetry",
              "**Telemetry warning:**" in md and "lower bound" in md, md)
        check("markdown labels standardized estimated cost on the model-pricing rate card",
              "docs/model-pricing.json" in md and "standardized" in md, md)

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
