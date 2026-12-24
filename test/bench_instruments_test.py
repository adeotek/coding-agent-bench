#!/usr/bin/env python3
"""Contract tests for the core/full/all instrument profiles (no spend).

Pins what scripts/render_config.py renders for the frozen instruments:
  * core  -> docs/tb2-core-v1.txt: 12 cells, k=3, no watch/task-side cell, all 8 categories;
  * full  -> docs/tb2-full-v2.txt: 41 rendered cells (build-cython-ext dropped), k=3;
  * all   -> terminal-bench@2.0 with no task_names (89 tasks), k=3;
  * subset stays legacy; TASK_FILE overrides every profile; bad input exits before a job.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("render_config", REPO / "scripts" / "render_config.py")
assert spec and spec.loader, "cannot load scripts/render_config.py"
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)

FAILS: list[str] = []
KNOBS = ("MOCA_CODEMODE", "MOCA_VERSION", "MOCA_MODE", "MOCA_MAX_STEPS", "AGENTS",
         "ZEN_MODEL", "ZEN_EFFORT", "TASK_NAMES", "TASK_FILE", "LOCAL_TASKS", "SHARD", "N_ATTEMPTS",
         "N_CONCURRENT", "HERMES_VERSION", "HERMES_BASE_URL", "ALLOW_DEFECTIVE", "N_TASKS")


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def build_with(profile: str = "core", **env):
    saved = {k: os.environ.pop(k, None) for k in KNOBS}
    try:
        os.environ.update({k: v for k, v in env.items() if v is not None})
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            try:
                cfg = rc.build(profile)
            except SystemExit as exc:
                return None, err.getvalue(), str(exc)
        return cfg, err.getvalue(), None
    finally:
        for key in KNOBS:
            os.environ.pop(key, None)
        for key, value in saved.items():
            if value is not None:
                os.environ[key] = value


def task_names(path: Path) -> list[str]:
    return [l.split()[0] for l in path.read_text().splitlines() if l.strip() and not l.strip().startswith("#")]


def numbers(path: Path) -> set[str]:
    return {l.split()[0] for l in path.read_text().splitlines() if l.strip() and not l.strip().startswith("#")}


def main_exits(argv: list[str]) -> str | None:
    old = sys.argv
    sys.argv = ["render_config.py", *argv]
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc.main()
        return None
    except SystemExit as exc:
        return str(exc)
    finally:
        sys.argv = old


def main() -> int:
    core_names = task_names(REPO / "docs" / "tb2-core-v1.txt")
    full_names = task_names(REPO / "docs" / "tb2-full-v2.txt")
    v1_names = task_names(REPO / "docs" / "tb2-full-v1.txt")

    cfg, err, exc = build_with("core")
    check("core profile renders", exc is None and cfg is not None, str(exc))
    if cfg:
        ds = cfg["datasets"][0]
        check("core job is cab-core-…", cfg["job_name"].startswith("cab-core-"), cfg["job_name"])
        check("core renders the frozen 12 cells", len(ds.get("task_names") or []) == 12, str(ds))
        check("core list matches docs/tb2-core-v1.txt", ds.get("task_names") == core_names)
        check("core attempts default to 3", cfg["n_attempts"] == 3, str(cfg["n_attempts"]))

    meta = json.loads((REPO / "docs" / "tb2-meta.json").read_text())["tasks"]
    cats = {meta[t]["category"] for t in core_names if t in meta}
    check("core spans all 8 categories", len(cats) == 8, str(sorted(cats)))
    measurable = numbers(REPO / "docs" / "tb2-measurable.txt")
    watch = numbers(REPO / "docs" / "tb2-watch.txt")
    task_side = set(json.loads((REPO / "docs" / "task-side.json").read_text()).get("tasks") or {})
    check("core cells are all measurable", set(core_names) <= measurable, str(sorted(set(core_names) - measurable)))
    check("core has no watch cell", not (set(core_names) & watch), str(sorted(set(core_names) & watch)))
    check("core has no task-side cell", not (set(core_names) & task_side), str(sorted(set(core_names) & task_side)))

    cfg, err, exc = build_with("full")
    check("full profile renders", exc is None and cfg is not None, str(exc))
    if cfg:
        ds = cfg["datasets"][0]
        names = ds.get("task_names") or []
        check("full job is cab-full-…", cfg["job_name"].startswith("cab-full-"), cfg["job_name"])
        check("full renders 41 cells", len(names) == 41, str(len(names)))
        check("full drops build-cython-ext (watch list)", "build-cython-ext" not in names and "build-cython-ext" in full_names)
        check("full attempts default to 3", cfg["n_attempts"] == 3, str(cfg["n_attempts"]))
        check("full source list matches docs/tb2-full-v2.txt", full_names == task_names(REPO / "docs" / "tb2-full-v2.txt"))
        check("full-v2 is full-v1 plus the 14 screened candidates",
              full_names[:len(v1_names)] == v1_names and len(full_names) == len(v1_names) + 14,
              f"{len(full_names)} vs {len(v1_names)}+14")
    check("full stderr names the dropped watch cell", "build-cython-ext" in err, err[:200])

    cfg, _, exc = build_with("all")
    check("all profile renders", exc is None and cfg is not None, str(exc))
    if cfg:
        ds = cfg["datasets"][0]
        check("all has no task_names (the full 89-task dataset)",
              "task_names" not in ds and ds.get("name") == "terminal-bench" and ds.get("version") == "2.0", str(ds))
        check("all attempts default to 3", cfg["n_attempts"] == 3, str(cfg["n_attempts"]))

    cfg, _, exc = build_with("subset")
    check("subset stays legacy (n_tasks=20, no task_names)",
          exc is None and cfg is not None and cfg["datasets"][0].get("n_tasks") == 20 and "task_names" not in cfg["datasets"][0],
          str(exc or (cfg or {}).get("datasets")))

    cfg, _, exc = build_with("full", TASK_FILE="docs/tb2-core-v1.txt")
    check("TASK_FILE overrides a profile's frozen list",
          exc is None and cfg is not None and cfg["datasets"][0].get("task_names") == core_names, str(exc))

    authored_names = task_names(REPO / "docs" / "authored-v1.txt")
    check("authored-v1 list has the six Go/.NET cells",
          len(authored_names) == 6
          and {"goos-suffix-trap", "lockfile-single-writer", "casefold-relative-path",
               "dotnet-pack-staticwebassets", "dotnet-culture-invariant-report",
               "dotnet-stale-test-gate"} == set(authored_names),
          str(authored_names))
    check("authored-v1 cells exist as local task dirs",
          all((REPO / "tasks" / "authored" / n / "task.toml").is_file() for n in authored_names))
    cfg, _, exc = build_with("authored")
    check("authored profile renders", exc is None and cfg is not None, str(exc))
    if cfg:
        ds = cfg["datasets"][0]
        check("authored job is cab-authored-…", cfg["job_name"].startswith("cab-authored-"), cfg["job_name"])
        check("authored renders the frozen 6 cells", ds.get("task_names") == authored_names, str(ds))
        check("authored dataset path ends tasks/authored",
              str(ds.get("path", "")).replace("\\", "/").rstrip("/").endswith("tasks/authored"), str(ds))
        check("authored dataset has no registry name/version",
              "name" not in ds and "version" not in ds, str(ds))
        check("authored attempts default to 3", cfg["n_attempts"] == 3, str(cfg["n_attempts"]))

    cfg, _, exc = build_with("authored", LOCAL_TASKS="tasks/repairs")
    check("LOCAL_TASKS overrides the authored profile path",
          exc is None and cfg is not None
          and str(cfg["datasets"][0].get("path", "")).replace("\\", "/").rstrip("/").endswith("tasks/repairs")
          and "task_names" not in cfg["datasets"][0], str(exc or (cfg or {}).get("datasets")))

    mk = (REPO / "Makefile").read_text()
    try:
        rc.read_authored_list("docs/tb2-core-v1.txt")
        msg = None
    except SystemExit as exc2:
        msg = str(exc2)
    check("authored list check rejects names missing from tasks/authored",
          msg is not None and "missing from tasks/authored" in msg, str(msg))
    check("Makefile has authored target", "authored: ## run the authored-v1" in mk and "run authored" in mk)
    check("Makefile has release target running core then authored",
          "release: ## run core-v1 + authored-v1" in mk
          and "run core && ./scripts/bench.sh run authored" in mk)

    msg = main_exits(["bogus"])
    check("unknown profile exits with the profile list",
          msg is not None and "unknown profile" in msg and "core|full|all" in msg, str(msg))

    try:
        rc.read_task_list("docs/tb2-does-not-exist.txt")
        msg = None
    except SystemExit as exc:
        msg = str(exc)
    check("missing task list exits before a job", msg is not None and "missing task list" in msg, str(msg))

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
