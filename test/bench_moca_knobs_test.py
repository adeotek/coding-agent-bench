#!/usr/bin/env python3
"""Contract tests for the moca knobs render_config.py renders (no spend).

`codemode`, `ollama_base_url` and `ollama_context_window` are the knobs a
comparison arm varies; they must be visible in the rendered JobConfig (the
place the run's record lives) and must not leak into environments that did
not ask for them.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("render_config", REPO / "scripts" / "render_config.py")
assert spec and spec.loader, "cannot load scripts/render_config.py"
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)

FAILS: list[str] = []
KNOBS = ("MOCA_CODEMODE", "OLLAMA_BASE_URL", "OLLAMA_CONTEXT_WINDOW", "MOCA_VERSION",
         "MOCA_MODE", "MOCA_MAX_STEPS", "AGENTS", "ZEN_MODEL", "TASK_NAMES", "TASK_FILE",
         "LOCAL_TASKS", "SHARD", "N_ATTEMPTS")


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def build_with(**env):
    saved = {k: os.environ.pop(k, None) for k in KNOBS}
    try:
        os.environ.update({k: v for k, v in env.items() if v is not None})
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            cfg = rc.build("subset")
        return cfg, err.getvalue()
    finally:
        for key in KNOBS:
            os.environ.pop(key, None)
        for key, value in saved.items():
            if value is not None:
                os.environ[key] = value


def moca_kwargs(cfg: dict) -> dict:
    return next(a for a in cfg["agents"] if a.get("import_path") == "agents.moca:Moca")["kwargs"]


def main() -> int:
    cfg, _ = build_with(TASK_NAMES="fix-git")
    kw = moca_kwargs(cfg)
    check("default codemode is off", kw.get("codemode") == "off", str(kw))
    check("default has no ollama keys", "ollama_base_url" not in kw and "ollama_context_window" not in kw, str(kw))
    check("default pin is v0.9.2", kw.get("version") == "v0.9.2", str(kw))
    check("mode is rendered", kw.get("mode") == "yolo", str(kw))

    cfg, _ = build_with(TASK_NAMES="fix-git", MOCA_CODEMODE="on")
    check("MOCA_CODEMODE=on is rendered", moca_kwargs(cfg).get("codemode") == "on", str(moca_kwargs(cfg)))

    cfg, _ = build_with(TASK_NAMES="fix-git", OLLAMA_BASE_URL="https://ollama.example.test",
                        OLLAMA_CONTEXT_WINDOW="131072", ZEN_MODEL="ollama/qwen4:35b-a3b", AGENTS="moca")
    kw = moca_kwargs(cfg)
    check("ollama baseUrl is rendered", kw.get("ollama_base_url") == "https://ollama.example.test", str(kw))
    check("ollama context window is rendered as an int", kw.get("ollama_context_window") == 131072, str(kw))
    check("the ollama model reaches model_name",
          next(a for a in cfg["agents"] if a.get("import_path") == "agents.moca:Moca")["model_name"]
          == "ollama/qwen4:35b-a3b", str(cfg["agents"]))

    try:
        build_with(TASK_NAMES="fix-git", OLLAMA_CONTEXT_WINDOW="wide")
        check("a non-numeric window is refused", False, "no SystemExit")
    except SystemExit:
        check("a non-numeric window is refused", True)

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
