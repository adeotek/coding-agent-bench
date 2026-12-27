#!/usr/bin/env python3
"""Contract tests for scripts/topup_cells.py — adaptive second leg of a full round (no spend)."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("topup_cells", REPO / "scripts" / "topup_cells.py")
assert spec and spec.loader
tc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tc)

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def trial(job: Path, task: str, agent: str, n: int, reward: float | None) -> None:
    d = job / f"{task}__{agent}__{n:04d}"
    d.mkdir(parents=True, exist_ok=True)
    data = {
        "task_name": task,
        "trial_name": d.name,
        "agent_info": {"name": agent, "version": "vX", "model_info": {"name": "m"}},
        "agent_result": {"n_input_tokens": 10, "n_cache_tokens": 0, "n_output_tokens": 5, "cost_usd": 0.0},
        "verifier_result": {"rewards": {"reward": reward}},
        "exception_info": None if reward is not None else {"exception_type": "VerifierError"},
        "started_at": "2026-12-17T00:00:00+00:00",
        "finished_at": "2026-12-17T00:01:00+00:00",
        "agent_execution": {"started_at": "2026-12-17T00:00:00+00:00", "finished_at": "2026-12-17T00:01:00+00:00"},
    }
    (d / "result.json").write_text(json.dumps(data))


def make_job(root: Path, name: str, cells: dict[str, dict[str, tuple[float | None, ...]]],
             *, finished: bool = True, n_attempts: int = 3) -> Path:
    job = root / name
    job.mkdir(parents=True)
    for task, arms in cells.items():
        for agent, rewards in arms.items():
            for n, reward in enumerate(rewards):
                trial(job, task, agent, n, reward)
    (job / "config.json").write_text(json.dumps({"n_attempts": n_attempts, "datasets": [{"task_names": list(cells)}]}))
    manifest: dict = {"job_name": name, "started_at": "2026-12-17T00:00:00+00:00"}
    if finished:
        manifest["finished_at"] = "2026-12-17T01:00:00+00:00"
    (job / "manifest.json").write_text(json.dumps(manifest))
    return job


def run_main(argv: list[str]) -> tuple[int, str, str, SystemExit | None]:
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = tc.main(argv)
        return rc, out.getvalue(), err.getvalue(), None
    except SystemExit as exc:
        return (exc.code if isinstance(exc.code, int) else 1), out.getvalue(), err.getvalue(), exc


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        # unanimous cells are not selected; mixed, disagreed and no-verdict cells are
        job = make_job(
            root,
            "cab-full-20261218-000001-1",
            {
                "task-pass": {"moca": (1.0, 1.0, 1.0), "opencode": (1.0, 1.0, 1.0)},
                "task-fail": {"moca": (0.0, 0.0, 0.0), "opencode": (0.0, 0.0, 0.0)},
                "task-mixed": {"moca": (1.0, 1.0, 0.0), "opencode": (1.0, 1.0, 1.0)},
                "task-disagree": {"moca": (1.0, 1.0, 1.0), "opencode": (0.0, 0.0, 0.0)},
                "task-noverdict": {"moca": (1.0, 1.0, None), "opencode": (1.0, 1.0, 1.0)},
            },
        )
        out = root / "topup.txt"
        rc, stdout, stderr, exc = run_main([str(job), "--out", str(out), "--target-k", "10"])
        selected = out.read_text().splitlines() if out.exists() else []
        check("unanimous cells are not selected", "task-pass" not in selected and "task-fail" not in selected, str(selected))
        check("mixed cell selected", "task-mixed" in selected, str(selected))
        check("disagreed cell selected", "task-disagree" in selected, str(selected))
        check("no-verdict cell selected", "task-noverdict" in selected, str(selected))
        check("selected list is exactly the three cells",
              selected == ["task-disagree", "task-mixed", "task-noverdict"], str(selected))
        check("one command per arm with the top-up attempts (10 - 3 = 7)",
              rc == 0 and stdout.count("N_ATTEMPTS=7 JOB_LABEL=") == 2
              and "AGENTS=moca" in stdout and "AGENTS=opencode" in stdout,
              stdout)
        check("profile detected from the job name (run full)", "run full -y --max-retries 1" in stdout, stdout)
        check("TASK_FILE points at the written list", f"TASK_FILE={out}" in stdout, stdout)
        check("pooled compare line names each arm", "moca=cab-full-20261218-000001-1+" in stdout, stdout)

        # an authored job is refused: the authored arm was dropped 2026-12-26
        auth_job = make_job(root, "cab-authored-20261218-000002-2",
                            {"goos-suffix-trap": {"moca": (1.0, 0.0, 0.0)}})
        # priority-ranked budget (full-v3, --max-cells): no-verdict cells are always kept,
        # the rest ranked by priority = spread + Σ p(1-p) → disagree (1.0) beats mixed (0.556)
        out_cap = root / "topup_cap.txt"
        rc_cap, stdout_cap, _, _ = run_main([str(job), "--out", str(out_cap),
                                             "--target-k", "10", "--max-cells", "2"])
        cap_sel = out_cap.read_text().splitlines() if out_cap.exists() else []
        check("--max-cells caps the list at 2 and says so",
              rc_cap == 0 and len(cap_sel) == 2 and "cap 2" in stdout_cap,
              f"{rc_cap} {cap_sel} {stdout_cap[:160]}")
        check("--max-cells keeps the no-verdict cell (always topped up)",
              "task-noverdict" in cap_sel, str(cap_sel))
        check("--max-cells ranks by priority (disagree 1.0 > mixed 0.556)",
              sorted(cap_sel) == ["task-disagree", "task-noverdict"], str(cap_sel))
        rc_badcap, _, err_badcap, _ = run_main([str(job), "--max-cells", "-1"])
        check("--max-cells rejects a negative cap",
              rc_badcap == 2 and "at least 0" in err_badcap, f"{rc_badcap} {err_badcap}")

        out2 = root / "topup-auth.txt"
        rc2, _, err2, _ = run_main([str(auth_job), "--out", str(out2)])
        check("authored job is refused (not a full job)",
              rc2 == 2 and "not a full job" in err2 and not out2.exists(), f"{rc2} {err2}")

        # an all-decided job selects nothing and writes no list
        decided = make_job(root, "cab-full-20261218-000003-3",
                           {"task-pass": {"moca": (1.0, 1.0, 1.0)}})
        out3 = root / "topup-none.txt"
        rc3, stdout3, _, _ = run_main([str(decided), "--out", str(out3)])
        check("all-decided job prints no selection", rc3 == 0 and "no cell selected" in stdout3 and not out3.exists(), stdout3)

        # a not-finished job is refused with exit 2
        running = make_job(root, "cab-full-20261218-000004-4", {"task-mixed": {"moca": (1.0, 0.0, 0.0)}},
                           finished=False)
        rc4, _, err4, exc4 = run_main([str(running), "--out", str(root / "x.txt")])
        check("not-finished job exits 2", rc4 == 2 and exc4 is not None and "not finished" in err4, f"{rc4} {err4}")

        # top-up equal to base k: nothing to do
        rc5, stdout5, _, _ = run_main([str(job), "--target-k", "3"])
        check("target k <= base k reports no top-up needed", rc5 == 0 and "no top-up needed" in stdout5, stdout5)

        # wrong profile refused
        subset = make_job(root, "cab-subset-20261218-000005-5", {"task-mixed": {"moca": (1.0, 0.0, 0.0)}})
        rc6, _, err6, _ = run_main([str(subset), "--out", str(root / "y.txt")])
        check("non-full profile exits 2", rc6 == 2 and "not a full job" in err6, f"{rc6} {err6}")

        # pooled base jobs: selection reads every arm's rate across the pool,
        # excludes task-side cells, and prints sharded commands
        pool_a = make_job(root, "cab-full-20261218-000006-6", {
            "task-pooled": {"moca": (1.0, 1.0, 0.0)},
            "task-split": {"moca": (1.0, 1.0, 1.0)},
            "configure-git-webserver": {"moca": (1.0, 1.0, 1.0)},
        })
        pool_b = make_job(root, "cab-full-20261218-000007-7", {
            "task-split": {"opencode": (0.0, 0.0, 0.0)},
            "configure-git-webserver": {"opencode": (0.0, 0.0, 0.0)},
        })
        out_pool = root / "topup-pool.txt"
        rc7, stdout7, _, _ = run_main([
            str(pool_a), str(pool_b), "--out", str(out_pool), "--shards", "4",
        ])
        pooled = out_pool.read_text().splitlines() if out_pool.exists() else []
        check("pooled jobs select mixed and opposite-side cells, not unanimous or task-side",
              pooled == ["task-pooled", "task-split"], str(pooled))
        check("pooled jobs print sharded commands per arm and pooled base lines",
              rc7 == 0
              and stdout7.count("N_ATTEMPTS=7 JOB_LABEL=") == 2
              and "./scripts/sharded_run.sh full 4 -y --max-retries 1" in stdout7
              and f"moca={pool_a.name}+<moca-topup-job(s)>" in stdout7
              and f"opencode={pool_b.name}+<opencode-topup-job(s)>" in stdout7
              and "2 pooled jobs" in stdout7,
              stdout7)

    if FAILS:
        print(f"\nFAIL {len(FAILS)}: {FAILS}")
        return 1
    print("\nPASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
