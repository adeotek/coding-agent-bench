#!/usr/bin/env python3
"""Contract tests for scripts/regress.py — the moca core-v1 + authored-v1 gate (no spend).

Synthetic finished core/authored job pairs: pass, anchor dip, authored drop,
token/time regressions, significant score drop, tiny dip → WARN, and the
usage/refusal paths that must exit 2.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("regress", REPO / "scripts" / "regress.py")
assert spec and spec.loader
rg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rg)

FAILS: list[str] = []
MODEL = "opencode-go/deepseek-v4.1-flash"
VERSION = "v0.9.2"
CORE_TASKS = ["fix-git", "mailman", "extract-elf"]            # 2 anchors + 1 signal
AUTH_TASKS = ["goos-suffix-trap", "lockfile-single-writer"]
SIGNALS = ["extract-elf", "large-scale-text-editing", "pytorch-model-cli",
           "sanitize-git-repo", "dna-assembly"]


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def full_pass(tasks: list[str], k: int = 3) -> dict[str, list[float | None]]:
    return {t: [1.0] * k for t in tasks}


def make_job(root: Path, name: str, trials: dict[str, list[float | None]], *, authored: bool,
             version: str = VERSION, model: str = MODEL, in_tok: int = 1000, out_tok: int = 100,
             seconds: float = 60.0, repo_commit: str = "abc123", finished: bool = True,
             exceptions: dict[tuple[str, int], str] | None = None) -> Path:
    job = root / name
    job.mkdir(parents=True)
    for task, rewards in trials.items():
        for n, reward in enumerate(rewards):
            d = job / f"{task}__{n:04d}"
            d.mkdir(parents=True)
            exc = (exceptions or {}).get((task, n))
            end_seconds = seconds + n * 0.1
            (d / "result.json").write_text(json.dumps({
                "task_name": task,
                "trial_name": d.name,
                "agent_info": {"name": "moca", "version": version, "model_info": {"name": model}},
                "agent_result": {"n_input_tokens": in_tok, "n_cache_tokens": in_tok // 2,
                                 "n_output_tokens": out_tok, "cost_usd": 0.001},
                "verifier_result": {"rewards": {"reward": reward}},
                "exception_info": ({"exception_type": exc} if exc else
                                   (None if reward is not None else {"exception_type": "VerifierError"})),
                "started_at": "2026-12-18T00:00:00+00:00",
                "finished_at": "2026-12-18T00:01:00+00:00",
                "agent_execution": {"started_at": "2026-12-18T00:00:00+00:00",
                                    "finished_at": f"2026-12-18T00:{int(end_seconds // 60):02d}:{int(end_seconds % 60):02d}+00:00"},
            }))
    tasks = list(trials)
    dataset = ({"path": "tasks/authored", "task_names": tasks} if authored
               else {"name": "terminal-bench", "version": "2.0", "task_names": tasks})
    (job / "config.json").write_text(json.dumps({
        "job_name": name,
        "n_attempts": 3,
        "agents": [{"import_path": "agents.moca:Moca", "model_name": model,
                    "kwargs": {"version": version, "max_steps": 250, "mode": "yolo", "codemode": "off"}}],
        "datasets": [dataset],
    }))
    manifest: dict = {
        "job_name": name,
        "started_at": "2026-12-18T00:00:00+00:00",
        "harbor": {"version": "0.25.0"},
        "repo": {"commit": repo_commit},
        "dataset": {"name": None if authored else "terminal-bench",
                    "version": None if authored else "2.0",
                    "n_tasks": len(tasks),
                    "task_list_sha256": rg.sha256_json(sorted(tasks))},
    }
    if finished:
        manifest["finished_at"] = "2026-12-18T01:00:00+00:00"
    (job / "manifest.json").write_text(json.dumps(manifest))
    return job


def run_gate(base_core, base_auth, cand_core, cand_auth, *,
             base_kw=None, cand_core_kw=None, cand_auth_kw=None) -> dict:
    """Create the pair in a temp store, seed the baseline, run the gate; return results."""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        base_core_dir = make_job(root, "cab-core-base-20261218-000001-1", base_core, authored=False,
                                 **(base_kw or {}))
        base_auth_dir = make_job(root, "cab-authored-base-20261218-000002-2", base_auth, authored=True,
                                 **(base_kw or {}))
        cand_core_dir = make_job(root, "cab-core-cand-20261218-000003-3", cand_core, authored=False,
                                 **(cand_core_kw or {}))
        cand_auth_dir = make_job(root, "cab-authored-cand-20261218-000004-4", cand_auth, authored=True,
                                 **(cand_auth_kw or {}))
        baseline = root / "moca-baseline.json"
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            up_rc = rg.main([str(base_core_dir), str(base_auth_dir), "--baseline", str(baseline),
                             "--update-baseline"])
        base_obj = json.loads(baseline.read_text()) if baseline.is_file() else {}
        out2, err2 = io.StringIO(), io.StringIO()
        rc: int | None = None
        exc = None
        try:
            with contextlib.redirect_stdout(out2), contextlib.redirect_stderr(err2):
                rc = rg.main([str(cand_core_dir), str(cand_auth_dir), "--baseline", str(baseline), "--json"])
        except SystemExit as e:
            exc = e
            rc = e.code if isinstance(e.code, int) else 1
        parsed = None
        if out2.getvalue().strip().startswith("{"):
            parsed = json.loads(out2.getvalue())
        return {"up_rc": up_rc, "rc": rc, "json": parsed, "stdout": out2.getvalue(),
                "stderr": err2.getvalue(), "baseline": base_obj, "exc": exc,
                "base_core_dir": base_core_dir, "base_auth_dir": base_auth_dir,
                "cand_core_dir": cand_core_dir, "cand_auth_dir": cand_auth_dir,
                "baseline_path": baseline}


def main() -> int:
    base_core = full_pass(CORE_TASKS)
    base_auth = full_pass(AUTH_TASKS)

    # 1. pass case + baseline file shape
    res = run_gate(base_core, base_auth, full_pass(CORE_TASKS), full_pass(AUTH_TASKS))
    check("pass: exit 0 + PASS status", res["rc"] == 0 and res["json"] and res["json"]["status"] == "PASS",
          f"{res['rc']} {res['stdout'][:200]} {res['stderr'][:200]}")
    check("pass: message is the pre-registered line",
          res["json"] and res["json"]["message"] == "no regression detected at core-v1 resolution (~20 pts)")
    b = res["baseline"]
    check("baseline has tb2/authored/overall blocks",
          set(b) >= {"version", "set_at", "tb2", "authored", "overall"} and b["tb2"]["cells"]["fix-git"]["rate"] == 1.0)
    check("baseline records list shas", b["tb2"]["list_sha"] == rg.sha256_json(sorted(CORE_TASKS))
          and b["authored"]["list_sha"] == rg.sha256_json(sorted(AUTH_TASKS)))
    check("pass: metrics carry the three scopes",
          res["json"] and set(res["json"]["metrics"]) == {"tb2", "authored", "overall"}
          and res["json"]["metrics"]["overall"]["delta"] == 0.0)

    # 2. anchor below 2/3 → FAIL
    cand_core = full_pass(CORE_TASKS)
    cand_core["fix-git"] = [1.0, 0.0, 0.0]
    res = run_gate(base_core, base_auth, cand_core, full_pass(AUTH_TASKS))
    check("anchor < 2/3 → FAIL", res["rc"] == 1 and res["json"]["status"] == "FAIL"
          and any("anchor fix-git" in c["message"] for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"]))

    # 3. authored cell drop >= 2 attempts → FAIL
    cand_auth = full_pass(AUTH_TASKS)
    cand_auth["goos-suffix-trap"] = [1.0, 0.0, 0.0]
    res = run_gate(base_core, base_auth, full_pass(CORE_TASKS), cand_auth)
    check("authored cell drop → FAIL",
          res["rc"] == 1 and any(c["level"] == "FAIL" and c["scope"] == "authored"
                                 and "dropped 2 attempt" in c["message"] for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"]))

    # 4. authored one-attempt slip → WARN (exit 0)
    cand_auth = full_pass(AUTH_TASKS)
    cand_auth["goos-suffix-trap"] = [1.0, 1.0, 0.0]
    res = run_gate(base_core, base_auth, full_pass(CORE_TASKS), cand_auth)
    check("authored one-attempt slip → WARN",
          res["rc"] == 0 and res["json"]["status"] == "WARN"
          and any(c["level"] == "WARN" and "one-attempt slip" in c["message"] for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"]))

    # 5. tokens/solved 1.3× baseline → FAIL
    res = run_gate(base_core, base_auth, full_pass(CORE_TASKS), full_pass(AUTH_TASKS),
                   cand_core_kw={"in_tok": 1200, "out_tok": 230},
                   cand_auth_kw={"in_tok": 1200, "out_tok": 230})
    check("tokens/solved 1.3× → FAIL",
          res["rc"] == 1 and any(c["level"] == "FAIL" and "tokens/solved 1.30× baseline" in c["message"]
                                 for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"]))

    # 6. score drop with p<0.10 and CI upper <= 0 → FAIL (no cell drops 2 attempts)
    drop_core_tasks = ["fix-git", "mailman"] + SIGNALS
    drop_base_core = {t: ([1.0] * 3 if t in ("fix-git", "mailman") else [1.0, 1.0, 0.0]) for t in drop_core_tasks}
    drop_cand_core = {t: ([1.0] * 3 if t in ("fix-git", "mailman") else [1.0, 0.0, 0.0]) for t in drop_core_tasks}
    res = run_gate(drop_base_core, base_auth, drop_cand_core, full_pass(AUTH_TASKS))
    check("score drop (CI upper ≤ 0, p < 0.10) → FAIL",
          res["rc"] == 1 and any(c["level"] == "FAIL" and c["scope"] == "tb2"
                                 and "score drop" in c["message"] and "McNemar" in c["message"]
                                 for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"]))
    check("score drop: no per-cell FAIL from the one-attempt slips",
          not any(c["level"] == "FAIL" and "dropped" in c["message"] for c in res["json"]["checks"]),
          str(res["json"]["checks"]))
    check("score drop: p is the exact McNemar value (0.0625)",
          abs(res["json"]["metrics"]["tb2"]["p"] - 0.0625) < 1e-9, str(res["json"]["metrics"]["tb2"]))

    # 7. p90 agent time 1.6× baseline → FAIL
    res = run_gate(base_core, base_auth, full_pass(CORE_TASKS), full_pass(AUTH_TASKS),
                   cand_core_kw={"seconds": 96.0}, cand_auth_kw={"seconds": 96.0})
    check("p90 agent time 1.6× → FAIL",
          res["rc"] == 1 and any(c["level"] == "FAIL" and "p90 agent time 1.60×" in c["message"]
                                 for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"]))

    # 8. tiny non-significant dip → WARN
    cand_core = full_pass(CORE_TASKS)
    cand_core["extract-elf"] = [1.0, 1.0, 0.0]
    res = run_gate(base_core, base_auth, cand_core, full_pass(AUTH_TASKS))
    check("tiny non-significant dip → WARN",
          res["rc"] == 0 and res["json"]["status"] == "WARN"
          and any(c["level"] == "WARN" and c["scope"] == "overall" and "not significant" in c["message"]
                  for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"]))

    # 9. mismatched task list vs baseline → exit 2 (refusal)
    res = run_gate(base_core, base_auth, full_pass(["fix-git", "mailman", "other-cell"]), full_pass(AUTH_TASKS))
    check("mismatched TB2 list → exit 2",
          res["rc"] == 2 and "TB2 task list differs from baseline" in res["stderr"],
          f"{res['rc']} {res['stderr']}")
    res = run_gate(base_core, base_auth, full_pass(CORE_TASKS),
                   full_pass(["goos-suffix-trap", "casefold-relative-path"]))
    check("mismatched authored list → exit 2",
          res["rc"] == 2 and "authored task list differs from baseline" in res["stderr"],
          f"{res['rc']} {res['stderr']}")

    # 10. single job → exit 2
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        only = make_job(root, "cab-core-solo-20261218-000001-1", full_pass(CORE_TASKS), authored=False)
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = rg.main([str(only)])
            code = None
        except SystemExit as e:
            code = e.code
        check("single job exits 2", code == 2 and "exactly two jobs" in err.getvalue(), f"{code} {err.getvalue()}")

    # 11. jobs from different repo commits → exit 2
    res = run_gate(base_core, base_auth, full_pass(CORE_TASKS), full_pass(AUTH_TASKS),
                   cand_auth_kw={"repo_commit": "def456"})
    check("different repo commits → exit 2",
          res["rc"] == 2 and "different repo commits" in res["stderr"],
          f"{res['rc']} {res['stderr']}")

    # 12. unfinished candidate job → FAIL
    res = run_gate(base_core, base_auth, full_pass(CORE_TASKS), full_pass(AUTH_TASKS),
                   cand_auth_kw={"finished": False})
    check("unfinished job → FAIL", res["rc"] == 1 and res["json"]["status"] == "FAIL"
          and any("not finished" in c["message"] for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"]))

    if FAILS:
        print(f"\nFAIL {len(FAILS)}: {FAILS}")
        return 1
    print("\nPASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
