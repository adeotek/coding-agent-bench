#!/usr/bin/env python3
"""Contract tests for the moca knobs render_config.py renders (no spend).

`codemode` is the knob a moca comparison arm varies; the arm list (moca,
OpenCode, Pi, Hermes) and each arm's pin must be visible in the rendered
JobConfig (the place the run's record lives) and must not leak into
environments that did not ask for them.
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
KNOBS = ("MOCA_CODEMODE", "MOCA_VERSION", "MOCA_MODE", "MOCA_MAX_STEPS", "AGENTS",
         "ZEN_MODEL", "ZEN_EFFORT", "TASK_NAMES", "TASK_FILE", "LOCAL_TASKS", "SHARD", "N_ATTEMPTS",
         "HERMES_VERSION", "HERMES_BASE_URL")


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


def by_import(cfg: dict, path: str) -> dict:
    return next(a for a in cfg["agents"] if a.get("import_path") == path)


def hermes(cfg: dict) -> dict:
    return next(
        a for a in cfg["agents"]
        if a.get("name") == "hermes" or a.get("import_path") == "agents.hermes:Hermes"
    )


def main() -> int:
    cfg, _ = build_with(TASK_NAMES="fix-git")
    kw = moca_kwargs(cfg)
    check("default codemode is off", kw.get("codemode") == "off", str(kw))
    check("default kwargs carry only the supported knobs",
          set(kw) == {"version", "max_steps", "mode", "codemode", "effort"}, str(kw))
    check("default pin is v0.9.5", kw.get("version") == "v0.9.5", str(kw))
    check("mode is rendered", kw.get("mode") == "yolo", str(kw))
    check("parity effort is rendered", kw.get("effort") == "low", str(kw))

    oc = by_import(cfg, "agents.opencode_v2:OpenCodeV2")
    check("opencode parity config pins effort + step cap",
          (oc.get("kwargs") or {}).get("opencode_config")
          == {"agent": {"build": {"reasoningEffort": "low", "steps": 250}}}, str(oc))
    pi = by_import(cfg, "agents.pi:Pi")
    check("pi uses the custom parity adapter",
          pi.get("import_path") == "agents.pi:Pi" and pi.get("model_name") == "opencode-go/deepseek-v4.1-flash", str(pi))
    check("pi parity kwargs pin tools, effort and turn cap",
          (pi.get("kwargs") or {}).get("default_tools") == ["read", "bash", "edit", "write", "grep", "find", "ls"]
          and (pi.get("kwargs") or {}).get("reasoning_effort") == "low"
          and (pi.get("kwargs") or {}).get("max_turns") == 250, str(pi))
    check("hermes parity kwargs pin effort and turn cap",
          (hermes(cfg).get("kwargs") or {}).get("reasoning_effort") == "low"
          and (hermes(cfg).get("kwargs") or {}).get("max_turns") == 250, str(hermes(cfg)))

    cfg, _ = build_with(TASK_NAMES="fix-git", ZEN_EFFORT="medium", MOCA_MAX_STEPS="100")
    check("effort/step knobs propagate to every arm",
          moca_kwargs(cfg).get("effort") == "medium"
          and (by_import(cfg, "agents.opencode_v2:OpenCodeV2").get("kwargs") or {}).get("opencode_config")
          == {"agent": {"build": {"reasoningEffort": "medium", "steps": 100}}}
          and (by_import(cfg, "agents.pi:Pi").get("kwargs") or {}).get("reasoning_effort") == "medium"
          and (by_import(cfg, "agents.pi:Pi").get("kwargs") or {}).get("max_turns") == 100
          and (by_import(cfg, "agents.hermes:Hermes").get("kwargs") or {}).get("reasoning_effort") == "medium"
          and (by_import(cfg, "agents.hermes:Hermes").get("kwargs") or {}).get("max_turns") == 100, str(cfg["agents"]))

    cfg, _ = build_with(TASK_NAMES="fix-git", MOCA_CODEMODE="on")
    check("MOCA_CODEMODE=on is rendered", moca_kwargs(cfg).get("codemode") == "on", str(moca_kwargs(cfg)))

    cfg, _ = build_with(TASK_NAMES="fix-git", ZEN_EFFORT="MEDIUM")
    check("ZEN_EFFORT is normalized to lowercase",
          moca_kwargs(cfg).get("effort") == "medium"
          and (by_import(cfg, "agents.pi:Pi").get("kwargs") or {}).get("reasoning_effort") == "medium", str(cfg["agents"]))
    try:
        build_with(TASK_NAMES="fix-git", ZEN_EFFORT="hgih")
    except SystemExit as exc:
        check("unknown ZEN_EFFORT fails at render", "ZEN_EFFORT" in str(exc), str(exc))
    else:
        check("unknown ZEN_EFFORT fails at render", False, "no SystemExit raised")

    cfg, _ = build_with(TASK_NAMES="fix-git")
    names = [a.get("name") or a.get("import_path") for a in cfg["agents"]]
    check("four arms: moca, opencode, pi, hermes", len(names) == 4 and
          any(a.get("name") == "hermes" or a.get("import_path") == "agents.hermes:Hermes"
              for a in cfg["agents"]) and
          not any(a.get("name") == "claude-code" for a in cfg["agents"]), str(names))
    h = hermes(cfg)
    check("hermes is the custom adapter with the install-line fix",
          h.get("import_path") == "agents.hermes:Hermes", str(h))
    check("hermes shares ZEN_MODEL", h.get("model_name") == "opencode-go/deepseek-v4.1-flash", str(h))
    check("hermes base_url is the zen go gateway",
          h.get("base_url") == "https://opencode.ai/zen/go/v1", str(h))
    check("hermes reads the one zen key name",
          h.get("model_api_key_name") == "OPENCODE_API_KEY", str(h))
    check("hermes format is openai_chat_completions",
          h.get("model_api_format") == "openai_chat_completions", str(h))
    check("hermes default pin is v1.0.7", (h.get("kwargs") or {}).get("version") == "v1.0.7", str(h))
    check("pi default_tools covers the seven built-ins",
          set((by_import(cfg, "agents.pi:Pi").get("kwargs") or {}).get("default_tools") or [])
          == {"read", "bash", "edit", "write", "grep", "find", "ls"})

    cfg, _ = build_with(TASK_NAMES="fix-git", HERMES_VERSION="v1.0.6",
                        HERMES_BASE_URL="https://zen.example.test/v1", AGENTS="hermes")
    h = hermes(cfg)
    check("HERMES_VERSION overrides the pin", (h.get("kwargs") or {}).get("version") == "v1.0.6", str(h))
    check("HERMES_BASE_URL overrides the gateway", h.get("base_url") == "https://zen.example.test/v1", str(h))
    check("AGENTS=hermes renders one arm", len(cfg["agents"]) == 1, str(cfg["agents"]))

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
