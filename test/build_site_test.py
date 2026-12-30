#!/usr/bin/env python3
"""Contract test for scripts/build_site.py — the static comparison site.

Pins what the published pages are allowed to say:

  * numbers come from result.json (score = mean of per-cell pass rates);
  * ollama-model jobs never reach a page (the bench archives them);
  * screen shards are analysis inputs, never pooled into Summary/Overall;
  * a cell in docs/task-side.json is excluded from the score, not scored as 0;
  * scores are TB2-only — the authored arm was dropped 2026-12-26: a local
    (authored) job never reaches a page, a column or a score;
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
          i: int = 0, exception: str | None = None, tokens: tuple[int, int] = (1000, 100),
          reasoning: int | None = None) -> None:
    d = job_dir / f"{task}__t{i}"
    d.mkdir(parents=True)
    payload = {
        "task_name": task,
        "trial_name": f"{task}__t{i}",
        "agent_info": {"name": agent, "version": version, "model_info": {"name": model}},
        "agent_result": {"n_input_tokens": tokens[0], "n_output_tokens": tokens[1], "cost_usd": 0.002, "n_cache_tokens": 0},
        "verifier_result": {"rewards": {"reward": reward}} if reward is not None else None,
        "exception_info": {"exception_type": exception} if exception else None,
        "agent_execution": {"started_at": "2026-12-17T00:00:00Z", "finished_at": "2026-12-17T00:01:00Z"},
        "started_at": "2026-12-17T00:00:00Z",
        "finished_at": "2026-12-17T00:02:00Z",
    }
    (d / "result.json").write_text(json.dumps(payload))
    if reasoning is not None:
        agent_dir = d / "agent"
        agent_dir.mkdir(exist_ok=True)
        (agent_dir / "trajectory.json").write_text(json.dumps({
            "schema_version": "ATIF-v1.7",
            "steps": [],
            "final_metrics": {"total_completion_tokens": tokens[1],
                              "extra": {"reasoning_tokens": reasoning}},
        }))


def make_job(root: Path, name: str, *, agent: str, version: str, model: str, tasks: list[str],
             trials: list[tuple[str, float | None]], kwargs: dict | None = None,
             local: bool = False) -> Path:
    job = root / name
    job.mkdir(parents=True)
    for i, (task, reward) in enumerate(trials):
        trial(job, task, reward, agent=agent, version=version, model=model, i=i,
              exception=None if reward is not None else "AgentTimeoutError")
    agent_cfg = {"name": agent, "model_name": model, "kwargs": kwargs or {"version": version}}
    if agent == "moca":
        agent_cfg = {"import_path": "agents.moca:Moca", "model_name": model,
                     "kwargs": {"version": version, "max_steps": 250, "mode": "yolo",
                                "legacy_switch": "on"}}
    dataset = (
        {"path": "tasks/authored", "task_names": tasks}
        if local else {"name": "terminal-bench", "version": "2.0", "task_names": tasks}
    )
    (job / "config.json").write_text(json.dumps({
        "job_name": name,
        "n_attempts": 3,
        "agents": [agent_cfg],
        "datasets": [dataset],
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
        "knobs": {"N_ATTEMPTS": 3, "RETIRED_KNOB": "on"},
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
        # screen shard must never pool into Summary/Overall or get a run page
        make_job(root, "cab-subset-s1of4-screen-opencode-20261221-000005-5", agent="opencode",
                 version="2.5.1", model="opencode-go/deepseek-v4.1-flash", tasks=["task-a"],
                 trials=[("task-a", 1.0), ("task-a", 1.0), ("task-a", 1.0)])
        # a local (authored) job must never reach a page: the authored arm was
        # dropped 2026-12-26 — it is not a comparison arm, a column or a score
        make_job(root, "cab-authored-20261217-000005-5", agent="moca", version="v0.9.2",
                 model="opencode-go/deepseek-v4.1-flash", tasks=["auth-one", "auth-two"],
                 trials=[("auth-one", 1.0), ("auth-one", 1.0), ("auth-one", 1.0),
                         ("auth-two", 0.0), ("auth-two", 0.0), ("auth-two", 0.0)],
                 local=True)

        bs.build(root, out)
        index = (out / "index.html").read_text()
        overall = (out / "overall.html").read_text()
        runs = (out / "runs.html").read_text()
        run_pages = sorted(p.name for p in (out / "runs").glob("*.html"))
        moca_page = (out / "runs" / "cab-subset-moca-off-20261217-000001-1.html").read_text()

    check("index.html written", "moca" in index and "Pi" in index)
    # moca score = TB2-only mean(1.0, 1/3) = 66.7 %; pi = mean(2/3, 0) = 33.3 %
    check("moca score is the mean of TB2 per-cell rates (66.7 %)", "66.7 %" in index, index[:400])
    check("no 58.3 % union score any more", "58.3 %" not in index)
    check("pi score is the mean of its per-cell rates (33.3 %)", "33.3 %" in index)
    check("the authored arm is gone from summary and overall",
          "authored" not in index.lower() and "authored" not in overall.lower()
          and "authored run missing" not in index)
    check("no components column", "components (" not in index and "components (" not in overall)
    check("task-side cell is excluded from the score",
          task_side_name is None or "66.7 %" in index)
    check("ollama job is absent from the summary", "moca-ollama" not in index and "qwen4" not in index)
    check("screen shard is absent from summary/overall/runs",
          "screen-opencode" not in index and "screen-opencode" not in overall
          and "screen-opencode" not in runs
          and not any("screen-opencode" in p for p in run_pages))
    check("hermes is named as not measured", "Hermes" in index and "not yet measured" in index)
    check("authored section is gone",
          "Authored Go/.NET cells" not in index and "Authored Go/.NET cells" not in overall)
    check("verdict: summary carries the shared verdict label", "undetermined (underpowered)" in index, index[:400])
    check("verdict: undetermined renders as a muted chip", 'class="chip muted"' in index, "")
    check("verdict: better maps to the good chip", 'class="chip good">better' in bs.verdict_chip("better"), bs.verdict_chip("better"))
    # bench score = 50 x cell-rate + 25 x fastest/arm median + 25 x leanest/arm tokens-per-solved.
    # moca (TB2 66.7 % → 33.3) + 25 speed (60 s) + 25 tokens (2 k vs 3 k /solved) = 83.3
    # pi (TB2 33.3 % → 16.7) + 25 speed + 12.5 tokens = 54.2
    check("scoring section is on the summary", "Bench score — 100 points divided" in index)
    check("moca bench score is 50/25/25 of its TB2 cells", "<strong>83.3</strong>" in index, "")
    check("pi composite greyed + badged when correctness is undetermined (site v2)",
          "text-decoration:line-through" in index and "correctness undetermined" in index,
          "greyed composite/badge missing")
    check("site v2 carries the correctness-verdict column and reliability strip",
          "correctness verdict vs moca" in index and "Reliability strip (v2)" in index
          and "mixed cells" in index and "secondary axes (vs moca)" in index, "v2 sections missing")
    check("pairwise table shows permutation p with McNemar as the secondary diagnostic",
          "perm p" in index and "(McNemar)" in index and "hier." in index, "p columns missing")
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
    check("a local (authored) job has no page and is not listed",
          "cab-authored-20261217-000005-5" not in runs
          and not any("cab-authored" in p for p in run_pages)
          and "auth-one" not in index and "auth-one" not in overall)
    check("run pages hide retired knobs and kwargs",
          "RETIRED_KNOB" not in moca_page and "legacy_switch" not in moca_page
          and "N_ATTEMPTS=3" in moca_page, moca_page[:300])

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

    # TB2-only equal-weight pin: one attempt flip on a TB2 cell moves the arm
    # score by 1/(3·N) = 1/6 here; a local (authored) job never enters the score.
    def overall_fixture(flip: str) -> float:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "jobs"
            root.mkdir()
            tb2_b = [1.0, 1.0, 0.0] if flip == "tb2" else [1.0, 1.0, 1.0]
            model = "opencode-go/deepseek-v4.1-flash"
            make_job(root, "cab-subset-moca-off-20261217-100001-1", agent="moca", version="v0.9.2",
                     model=model, tasks=["task-a", "task-b"],
                     trials=[("task-a", 1.0)] * 3 + [("task-b", r) for r in tb2_b])
            make_job(root, "cab-authored-20261217-100002-2", agent="moca", version="v0.9.2",
                     model=model, tasks=["auth-a", "auth-b"],
                     trials=[("auth-a", 1.0)] * 3 + [("auth-b", 0.0)] * 3, local=True)
            jobs = bs.load_jobs(root)
            task_side = bs.br.task_side_tasks(REPO)
            comp = [j for j in jobs if j["kind"] == "comparison"]
            arms = bs.latest_version_arms(comp, task_side)
            assert arms and arms[0]["stats"]["cells"] == 2
            return arms[0]["stats"]["score"]

    base_score = overall_fixture("none")
    flip_tb2 = base_score - overall_fixture("tb2")
    check("TB2-only pin: base score is 1.0 and ignores the local authored job",
          abs(base_score - 1.0) < 1e-9, str(base_score))
    check("TB2-only pin: one TB2 attempt flip moves the score by 1/(3·2)",
          abs(flip_tb2 - 1 / 6) < 1e-9, str(flip_tb2))

    # overall page: local (authored) jobs never pool into the comparison page
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "jobs"
        out = Path(tmp) / "site"
        root.mkdir()
        model = "opencode-go/deepseek-v4.1-flash"
        make_job(root, "cab-subset-moca-off-20261217-110001-1", agent="moca", version="v0.9.2",
                 model=model, tasks=["task-a"], trials=[("task-a", 1.0)] * 3)
        make_job(root, "cab-authored-20261217-110002-2", agent="moca", version="v0.9.2",
                 model=model, tasks=["auth-a"], trials=[("auth-a", 1.0)] * 3, local=True)
        bs.build(root, out)
        ov = (out / "overall.html").read_text()
        check("overall page ignores local (authored) jobs",
              "v0.9.2" in ov and "auth-a" not in ov and "authored" not in ov.lower(), ov[:400])

    # history page: core jobs per moca version (the authored job is ignored)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "jobs"
        out = Path(tmp) / "site"
        root.mkdir()
        model = "opencode-go/deepseek-v4.1-flash"
        make_job(root, "cab-core-v0.9.3-20261218-000001-1", agent="moca", version="v0.9.3",
                 model=model, tasks=["fix-git", "dna-assembly"],
                 trials=[("fix-git", 1.0)] * 3
                 + [("dna-assembly", 1.0), ("dna-assembly", 0.0), ("dna-assembly", 0.0)])
        make_job(root, "cab-authored-v0.9.3-20261218-000002-2", agent="moca", version="v0.9.3",
                 model=model, tasks=["goos-suffix-trap", "lockfile-single-writer"],
                 trials=[("goos-suffix-trap", 1.0)] * 3 + [("lockfile-single-writer", 0.0)] * 3,
                 local=True)
        make_job(root, "cab-core-v0.9.4-20261218-000003-3", agent="moca", version="v0.9.4",
                 model=model, tasks=["fix-git"], trials=[("fix-git", 1.0)] * 3)
        bs.build(root, out)
        hist = (out / "history.html").read_text()
        idx = (out / "index.html").read_text()
        runs_txt = (out / "runs.html").read_text()
        check("history page lists the version row with its core score (66.7 %)",
              "v0.9.3" in hist and "66.7 %" in hist, hist[:300])
        check("history has no authored column or incomplete marker",
              ">authored<" not in hist and "authored (" not in hist
              and "incomplete" not in hist)
        check("history lists the version without an authored job too (v0.9.4)",
              "v0.9.4" in hist)
        check("history links the run pages", "runs/cab-core-v0.9.3-20261218-000001-1.html" in hist)
        check("core jobs are not comparison arms", "v0.9.3" not in idx)
        check("runs page includes the core job, not the authored job",
              "cab-core-v0.9.3-20261218-000001-1" in runs_txt
              and "cab-authored-v0.9.3-20261218-000002-2" not in runs_txt)
        check("no authored run page is written",
              not any("authored" in x.name for x in (out / "runs").glob("*.html")))

    # history page: one chart and one table per frozen core instrument (never pooled)
    def frozen_names(path: Path) -> list[str]:
        return [line.split()[0] for line in path.read_text().splitlines()
                if line.strip() and not line.lstrip().startswith("#")]

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "jobs"
        out = Path(tmp) / "site"
        root.mkdir()
        model = "opencode-go/deepseek-v4.1-flash"
        core_v1 = frozen_names(REPO / "docs" / "tb2-core-v1.txt")
        core_v2 = frozen_names(REPO / "docs" / "tb2-core-v2.txt")
        make_job(root, "cab-core-v0.9.5-20261220-000001-1", agent="moca", version="v0.9.5",
                 model=model, tasks=core_v1,
                 trials=[(t, 1.0) for t in core_v1 for _ in range(3)])
        make_job(root, "cab-core-v0.9.8-20261225-000002-2", agent="moca", version="v0.9.8",
                 model=model, tasks=core_v2,
                 trials=[(t, 1.0) for t in core_v2 for _ in range(3)])
        # a Stage-2 confirmation subset re-measures cells; it is not a history row
        make_job(root, "cab-core-v0.9.8-core2-confirm-20261225-000003-3", agent="moca",
                 version="v0.9.8", model=model, tasks=["dna-assembly"],
                 trials=[("dna-assembly", 0.0)] * 3)
        jobs = bs.load_jobs(root)
        rows = bs.moca_history(jobs, {})
        check("history classifies core jobs by frozen instrument",
              [(r["version"], r["instrument"]) for r in rows]
              == [("v0.9.5", "core-v1"), ("v0.9.8", "core-v2")],
              str([(r["version"], r["instrument"]) for r in rows]))
        bs.build(root, out)
        hist = (out / "history.html").read_text()
        check("history splits into one chart + heading per core instrument",
              hist.count("<svg") == 2 and hist.count("<h2>core-v1") == 1
              and hist.count("<h2>core-v2") == 1,
              f"svg={hist.count('<svg')} h2v1={hist.count('<h2>core-v1')} h2v2={hist.count('<h2>core-v2')}")
        secs = {}
        for label in ("core-v1", "core-v2"):
            start = hist.index(f"<h2>{label}")
            rest = hist[start + len(f"<h2>{label}"):]
            nxt = rest.find("<h2>")
            secs[label] = rest if nxt < 0 else rest[:nxt]
        check("each instrument section carries its own chart title",
              "moca score by version — core-v1" in secs["core-v1"]
              and "moca score by version — core-v2" in secs["core-v2"])
        check("each instrument table lists only its own versions",
              "v0.9.5" in secs["core-v1"] and "v0.9.8" not in secs["core-v1"]
              and "v0.9.8" in secs["core-v2"] and "v0.9.5" not in secs["core-v2"],
              str({k: ("v0.9.5" in v, "v0.9.8" in v) for k, v in secs.items()}))
        check("history keeps the instrument size labels",
              "core-v2 <span class=\"muted\">(14 cells × 3 attempts)</span>" in hist, hist[:400])
        check("x labels stay plain versions inside a split chart (no · v1/· v2 suffix)",
              " · v1" not in hist and " · v2" not in hist)
        check("history ignores a Stage-2 confirmation subset job",
              "cab-core-v0.9.8-core2-confirm" not in hist and "core-v2" in hist, hist[:600])

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "jobs"
        out = Path(tmp) / "site"
        root.mkdir()
        bs.build(root, out)
        check("history empty state names the core run command",
              "No core runs yet" in (out / "history.html").read_text())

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

    # telemetry integrity indicators: zero-token timeout + legacy reasoning accounting
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "jobs"
        out = Path(tmp) / "site"
        root.mkdir()
        model = "opencode-go/deepseek-v4.1-flash"
        make_job(root, "cab-subset-hermes-20261230-000001-1", agent="hermes", version="v1.1.0",
                 model=model, tasks=["task-a"], trials=[])
        job = root / "cab-subset-hermes-20261230-000001-1"
        trial(job, "task-a", 1.0, agent="hermes", version="v1.1.0", model=model, i=0)
        trial(job, "task-a", 0.0, agent="hermes", version="v1.1.0", model=model, i=1,
              exception="AgentTimeoutError", tokens=(0, 0))
        trial(job, "task-a", 1.0, agent="hermes", version="v1.1.0", model=model, i=2,
              reasoning=5000)
        bs.build(root, out)
        idx = (out / "index.html").read_text()
        run_page = (out / "runs" / "cab-subset-hermes-20261230-000001-1.html").read_text()
        check("reliability strip carries a missing-telemetry column",
              "missing telemetry" in idx and "1 timeout 0-tok" in idx
              and "1 legacy out&lt;reasoning" in idx, idx[:400])
        check("summary warns that the timeout arm's tokens are a lower bound",
              "1 timeout trial(s) missing token telemetry" in idx and "lower bound" in idx)
        check("summary flags legacy output < reasoning accounting",
              "n_output_tokens &lt; reasoning_tokens" in idx
              and "not apples-to-apples" in idx)
        check("run page carries the telemetry notice",
              "Telemetry:" in run_page and "1 timeout trial(s) missing token telemetry" in run_page
              and "1 legacy trial(s)" in run_page, run_page[:400])

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
