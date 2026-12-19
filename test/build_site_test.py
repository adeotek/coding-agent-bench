#!/usr/bin/env python3
"""Contract test for scripts/build_site.py — the static comparison site.

Pins what the published pages are allowed to say:

  * numbers come from result.json (score = mean of per-cell pass rates);
  * ollama-model jobs never reach a page (the bench archives them);
  * a cell in docs/task-side.json is excluded from the score, not scored as 0;
  * Hermes is named on the summary even before its first run — as not measured;
  * the output is deterministic (same store, same bytes).

Builds a tiny synthetic job store under a temp dir; no Harbor, no network, no spend.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("build_site", REPO / "scripts" / "build_site.py")
assert _spec and _spec.loader
bs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bs)

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def trial(job_dir: Path, task: str, reward: float | None, *, agent: str, version: str, model: str,
          i: int = 0, exception: str | None = None) -> None:
    d = job_dir / f"{task}__t{i}"
    d.mkdir(parents=True)
    payload = {
        "task_name": task,
        "trial_name": f"{task}__t{i}",
        "agent_info": {"name": agent, "version": version, "model_info": {"name": model}},
        "agent_result": {"n_input_tokens": 1000, "n_output_tokens": 100, "cost_usd": 0.002, "n_cache_tokens": 0},
        "verifier_result": {"rewards": {"reward": reward}} if reward is not None else None,
        "exception_info": {"exception_type": exception} if exception else None,
        "agent_execution": {"started_at": "2026-12-17T00:00:00Z", "finished_at": "2026-12-17T00:01:00Z"},
        "started_at": "2026-12-17T00:00:00Z",
        "finished_at": "2026-12-17T00:02:00Z",
    }
    (d / "result.json").write_text(json.dumps(payload))


def make_job(root: Path, name: str, *, agent: str, version: str, model: str, tasks: list[str],
             trials: list[tuple[str, float | None]], kwargs: dict | None = None) -> Path:
    job = root / name
    job.mkdir(parents=True)
    for i, (task, reward) in enumerate(trials):
        trial(job, task, reward, agent=agent, version=version, model=model, i=i,
              exception=None if reward is not None else "AgentTimeoutError")
    agent_cfg = {"name": agent, "model_name": model, "kwargs": kwargs or {"version": version}}
    if agent == "moca":
        agent_cfg = {"import_path": "agents.moca:Moca", "model_name": model,
                     "kwargs": {"version": version, "max_steps": 250, "mode": "yolo",
                                "codemode": (kwargs or {}).get("codemode", "off")}}
    (job / "config.json").write_text(json.dumps({
        "job_name": name,
        "n_attempts": 3,
        "agents": [agent_cfg],
        "datasets": [{"name": "terminal-bench", "version": "2.0", "task_names": tasks}],
    }))
    (job / "manifest.json").write_text(json.dumps({
        "job_name": name,
        "started_at": "2026-12-17T00:00:00+00:00",
        "finished_at": "2026-12-17T01:00:00+00:00",
        "duration_s": 3600.0,
        "harbor": {"version": "0.25.0"},
        "dataset": {"name": "terminal-bench", "version": "2.0", "n_tasks": len(tasks),
                    "task_list_sha256": "x" * 64},
        "agents": [agent_cfg],
        "knobs": {},
    }))
    return job


def main() -> int:
    # pick a real task-side cell so the exclusion path is exercised on a live entry
    task_side_file = REPO / "docs" / "task-side.json"
    task_side_name = None
    if task_side_file.is_file():
        side = json.loads(task_side_file.read_text()).get("tasks") or {}
        task_side_name = sorted(side)[0] if side else None

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "jobs"
        out = Path(tmp) / "site"
        root.mkdir()
        tasks = ["task-a", "task-b"] + ([task_side_name] if task_side_name else [])
        # moca-off: task-a 3/3, task-b 1/3 (+ task-side cell 0/3 if present)
        trials = [("task-a", 1.0), ("task-a", 1.0), ("task-a", 1.0),
                  ("task-b", 1.0), ("task-b", 0.0), ("task-b", 0.0)]
        if task_side_name:
            trials += [(task_side_name, 0.0)] * 3
        make_job(root, "cab-subset-moca-off-20261217-000001-1", agent="moca", version="v0.9.2",
                 model="opencode-go/deepseek-v4.1-flash", tasks=tasks, trials=trials)
        # pi: task-a 2/3, task-b 0/3
        make_job(root, "cab-subset-pi-20261217-000002-2", agent="pi", version="1.10.0",
                 model="opencode-go/deepseek-v4.1-flash", tasks=tasks,
                 trials=[("task-a", 1.0), ("task-a", 1.0), ("task-a", 0.0),
                         ("task-b", 0.0), ("task-b", 0.0), ("task-b", 0.0)])
        # ollama job must never appear
        make_job(root, "cab-subset-moca-ollama-20261217-000003-3", agent="moca", version="v0.9.2",
                 model="ollama/qwen4:35b-a3b", tasks=["task-a"],
                 trials=[("task-a", 1.0), ("task-a", 1.0), ("task-a", 1.0)])
        # smoke job is listed but is not a comparison arm
        make_job(root, "cab-smoke-20261217-000004-4", agent="pi", version="1.10.0",
                 model="opencode-go/deepseek-v4.1-flash", tasks=["task-a"], trials=[("task-a", 1.0)])

        bs.build(root, out)
        index = (out / "index.html").read_text()
        overall = (out / "overall.html").read_text()
        runs = (out / "runs.html").read_text()
        run_pages = sorted(p.name for p in (out / "runs").glob("*.html"))

    check("index.html written", "moca (codemode off)" in index and "Pi" in index)
    # moca score = mean(1.0, 1/3) = 66.7 %; pi = mean(2/3, 0) = 33.3 %
    check("moca score is the mean of per-cell rates", "66.7 %" in index, index[:400])
    check("pi score is the mean of per-cell rates", "33.3 %" in index)
    check("task-side cell is excluded from the score",
          task_side_name is None or "66.7 %" in index)
    check("ollama job is absent from the summary", "moca-ollama" not in index and "qwen4" not in index)
    check("hermes is named as not measured", "Hermes" in index and "not yet measured" in index)
    check("verdict: summary carries the shared verdict label", "undetermined (underpowered)" in index, index[:400])
    check("verdict: undetermined renders as a muted chip", 'class="chip muted"' in index, "")
    check("verdict: better maps to the good chip", 'class="chip good">better' in bs.verdict_chip("better"), bs.verdict_chip("better"))
    # bench score = 50 x cell-rate + 25 x fastest/arm median + 25 x leanest/arm tokens-per-solved.
    # moca 66.7 % correctness (33.3 pts) + 25 speed (both 60 s) + 25 tokens (1650 vs 3300) = 83.3
    # pi 33.3 % (16.7 pts) + 25 speed + 12.5 tokens = 54.2
    check("scoring section is on the summary", "Bench score — 100 points divided" in index)
    check("moca bench score is 50/25/25 of its components", "<strong>83.3</strong>" in index, "")
    check("pi bench score is 50/25/25 of its components", "<strong>54.2</strong>" in index, "")
    check("overall page carries the scoring section", "Bench score — 100 points divided" in overall)
    check("overall page has the stacked score chart", "Bench score by arm — 100 points divided" in overall)
    check("overall page exists and pools the agents", "Overall comparison" in overall and "Pi" in overall)
    check("runs page lists the runs and links pages",
          "cab-subset-moca-off-20261217-000001-1" in runs and "runs/cab-subset-moca-off-20261217-000001-1.html" in runs)
    check("ollama run has no page and is not listed",
          not any("ollama" in p for p in run_pages) and "moca-ollama" not in runs)
    check("smoke run has a page", "cab-smoke-20261217-000004-4.html" in run_pages)
    check("comparison runs have pages",
          "cab-subset-moca-off-20261217-000001-1.html" in run_pages and "cab-subset-pi-20261217-000002-2.html" in run_pages)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "jobs"
        out = Path(tmp) / "site"
        root.mkdir()
        make_job(root, "cab-subset-pi-20261217-000002-2", agent="pi", version="1.10.0",
                 model="opencode-go/deepseek-v4.1-flash", tasks=["task-a"], trials=[("task-a", 1.0)])
        bs.build(root, out)
        first = (out / "index.html").read_bytes()
        bs.build(root, out)
        second = (out / "index.html").read_bytes()
    check("output is deterministic", first == second)

    # category split: real task names carry category metadata in docs/tb2-meta.json
    if (REPO / "docs" / "tb2-meta.json").is_file():
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "jobs"
            out = Path(tmp) / "site"
            root.mkdir()
            make_job(root, "cab-subset-moca-off-20261217-000010-a", agent="moca", version="v0.9.2",
                     model="opencode-go/deepseek-v4.1-flash", tasks=["fix-git", "dna-insert"],
                     trials=[("fix-git", 1.0), ("fix-git", 1.0), ("dna-insert", 0.0), ("dna-insert", 0.0)])
            bs.build(root, out)
            cat_index = (out / "index.html").read_text()
        check("category table splits correctness by task category",
              "Scoring by task category" in cat_index
              and "software-engineering" in cat_index and "scientific-computing" in cat_index)

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
