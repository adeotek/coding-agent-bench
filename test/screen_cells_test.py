#!/usr/bin/env python3
"""Contract tests for scripts/screen_cells.py — candidate flags (no spend)."""
from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("screen_cells", REPO / "scripts" / "screen_cells.py")
assert spec and spec.loader
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def trial(job: Path, task: str, agent: str, n: int, reward: float | None) -> None:
    d = job / f"{task}__{n:04d}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "result.json").write_text(json.dumps({
        "task_name": task,
        "trial_name": d.name,
        "agent_info": {"name": agent, "version": "vX", "model_info": {"name": "m"}},
        "agent_result": {"n_input_tokens": 1, "n_cache_tokens": 0, "n_output_tokens": 1, "cost_usd": 0.0},
        "verifier_result": {"rewards": {"reward": reward}},
        "exception_info": None,
        "started_at": "2026-12-18T00:00:00+00:00",
        "finished_at": "2026-12-18T00:01:00+00:00",
        "agent_execution": {"started_at": "2026-12-18T00:00:00+00:00", "finished_at": "2026-12-18T00:01:00+00:00"},
    }))


def make_job(job: Path, agent: str, cells: dict[str, list[float | None]]) -> None:
    for task, rewards in cells.items():
        for n, reward in enumerate(rewards):
            trial(job, task, agent, n, reward)


def reward_list(k: int, solved: int) -> list[float | None]:
    return [1.0] * solved + [0.0] * (k - solved)


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        job_a = root / "arm-a"
        job_b = root / "arm-b"
        # real cell names so meta/category and the 27/watch/task-side lists apply
        # fix-git (in 27, no band/spread), cobol-modernization (in 27? maybe) use synthetic non-real names
        # for pure screen logic; real names for the list flags.
        make_job(job_a, "arm-a", {
            "fix-git": reward_list(3, 3),
            "cell-band": reward_list(10, 5),
            "cell-spread": reward_list(10, 10),
            "cell-boring": reward_list(3, 3),
            "build-pmars": reward_list(10, 5),                 # watch list
            "filter-js-from-html": reward_list(10, 5),         # task-side
        })
        make_job(job_b, "arm-b", {
            "fix-git": reward_list(3, 0),
            "cell-band": reward_list(10, 4),
            "cell-spread": reward_list(10, 1),
            "cell-boring": reward_list(3, 3),
            "build-pmars": reward_list(10, 8),
            "filter-js-from-html": reward_list(10, 8),
        })
        arms = [("A", sc.arm_rates(sc.load_arm(root, [str(job_a)]))),
                ("B", sc.arm_rates(sc.load_arm(root, [str(job_b)])))]
        rows = {
            r["task"]: r
            for r in sc.build_table(
                arms,
                meta=sc.load_meta(),
                watch=sc.names_from(sc.WATCH_PATH),
                task_side=sc.load_task_side(),
                in27=sc.names_from(sc.IN27_PATH),
                band=(0.2, 0.8),
            )
        }
        check("in-band rates mark a candidate", rows["cell-band"]["candidate"] is True,
              str(rows["cell-band"]))
        check("spread >= 1/3 marks a candidate", rows["cell-spread"]["candidate"] is True,
              str(rows["cell-spread"]))
        check("unanimous cell outside the band is not a candidate",
              rows["cell-boring"]["candidate"] is False, str(rows["cell-boring"]))
        check("fix-git (in-27, 100 % vs 0 %) is a spread candidate",
              rows["fix-git"]["candidate"] is True and rows["fix-git"]["in27"] is True,
              str(rows["fix-git"]))
        check("watch-list cell is never a candidate",
              rows["build-pmars"]["watch"] is True and rows["build-pmars"]["candidate"] is False,
              str(rows["build-pmars"]))
        check("task-side cell is never a candidate",
              rows["filter-js-from-html"]["task_side"] is True
              and rows["filter-js-from-html"]["candidate"] is False,
              str(rows["filter-js-from-html"]))
        check("category comes from tb2-meta.json",
              rows["fix-git"]["category"] not in ("", "uncategorized"), rows["fix-git"]["category"])

        md = sc.render_markdown(list(rows.values()), ["A", "B"], (0.2, 0.8))
        check("markdown has the table header", "| task | category | A | B | spread | in-27 | candidate |" in md, md[:200])
        check("markdown flags candidates and exclusions",
              "| cell-band |" in md and "| yes |" in md and "no (watch)" in md and "no (task-side)" in md, md)

        # --out writes the same markdown; band override changes candidate flags
        out = root / "screen.md"
        rc = sc.main([f"--label=A={job_a}", f"--label=B={job_b}", "--out", str(out),
                      "--band", "0.4", "0.6"])
        check("--out writes the markdown file", rc == 0 and out.is_file()
              and out.read_text().startswith("# Screen"), str(out))
        # with band 0.4-0.6: cell-band A=0.5 in band, cell-spread rates 1.0 / 0.1 stay candidate by spread
        check("band override keeps spread candidates and applies the band",
              "| cell-band |" in out.read_text() and "| yes |" in out.read_text(), out.read_text())

    if FAILS:
        print(f"\nFAIL {len(FAILS)}: {FAILS}")
        return 1
    print("\nPASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
