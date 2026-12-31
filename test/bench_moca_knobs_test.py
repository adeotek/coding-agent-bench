#!/usr/bin/env python3
"""Contract tests for the moca knobs render_config.py renders (no spend).

The arm list (moca, OpenCode, Pi, Hermes) and each arm's pin must be visible in
the rendered JobConfig (the place the run's record lives) and must not leak
into environments that did not ask for them.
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
KNOBS = ("MOCA_VERSION", "MOCA_MODE", "MOCA_MAX_STEPS", "AGENTS",
         "ZEN_MODEL", "ZEN_EFFORT", "TASK_NAMES", "TASK_FILE", "LOCAL_TASKS", "SHARD", "N_ATTEMPTS",
         "HERMES_VERSION", "HERMES_BASE_URL", "OPENCODE_VERSION", "PI_VERSION", "WEB_POLICY")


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
    check("default kwargs carry only the supported knobs",
          set(kw) == {"version", "max_steps", "mode", "effort", "disable_web_search"}, str(kw))
    check("default pin is v0.9.9", kw.get("version") == "v0.9.9", str(kw))
    check("mode is rendered", kw.get("mode") == "yolo", str(kw))
    check("parity effort is rendered", kw.get("effort") == "low", str(kw))

    oc = by_import(cfg, "agents.opencode_v2:OpenCodeV2")
    check("opencode default pin is 2.6.7", (oc.get("kwargs") or {}).get("version") == "2.6.7", str(oc))
    check("opencode parity config pins effort + step cap",
          (oc.get("kwargs") or {}).get("opencode_config")
          == {"agent": {"build": {"reasoningEffort": "low", "steps": 250}}}, str(oc))
    pi = by_import(cfg, "agents.pi:Pi")
    check("pi uses the custom parity adapter",
          pi.get("import_path") == "agents.pi:Pi" and pi.get("model_name") == "opencode-go/deepseek-v4.1-flash", str(pi))
    check("pi default pin is 1.11.0", (pi.get("kwargs") or {}).get("version") == "1.11.0", str(pi))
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
    check("hermes default pin is v1.1.0", (h.get("kwargs") or {}).get("version") == "v1.1.0", str(h))
    check("pi default_tools covers the seven built-ins",
          set((by_import(cfg, "agents.pi:Pi").get("kwargs") or {}).get("default_tools") or [])
          == {"read", "bash", "edit", "write", "grep", "find", "ls"})

    cfg, _ = build_with(TASK_NAMES="fix-git", HERMES_VERSION="v1.0.6",
                        HERMES_BASE_URL="https://zen.example.test/v1", AGENTS="hermes")
    h = hermes(cfg)
    check("HERMES_VERSION overrides the pin", (h.get("kwargs") or {}).get("version") == "v1.0.6", str(h))
    check("HERMES_BASE_URL overrides the gateway", h.get("base_url") == "https://zen.example.test/v1", str(h))
    check("AGENTS=hermes renders one arm", len(cfg["agents"]) == 1, str(cfg["agents"]))

    # --- WEB_POLICY=disabled is the default (core-v2 / full-v3 parity) ------
    cfg, err = build_with(TASK_NAMES="fix-git")
    oc_kw = by_import(cfg, "agents.opencode_v2:OpenCodeV2").get("kwargs") or {}
    pi_kw = by_import(cfg, "agents.pi:Pi").get("kwargs") or {}
    h_kw = by_import(cfg, "agents.hermes:Hermes").get("kwargs") or {}
    check("web default: opencode + hermes get disable_web_search",
          oc_kw.get("disable_web_search") is True and h_kw.get("disable_web_search") is True,
          str((oc_kw, h_kw)))
    check("web default: moca gets disable_web_search too (v0.9.8 web.enabled switch)",
          moca_kwargs(cfg).get("disable_web_search") is True, str(moca_kwargs(cfg)))
    check("web default: pi carries no disable flag (ships no web tool)",
          "disable_web_search" not in pi_kw, str(pi_kw))
    check("web default: the v0.9.8 pin prints no moca residual warning",
          "predates the web toggle" not in err and "moca has no config/CLI switch" not in err, err)
    cfg_old, err_old = build_with(TASK_NAMES="fix-git", MOCA_VERSION="v0.9.7")
    check("web default: an old moca pin warns that it predates the web toggle",
          "predates the web toggle (v0.9.8)" in err_old
          and moca_kwargs(cfg_old).get("disable_web_search") is True, err_old)
    check("web default: opencode kwargs also keep version + parity overlay",
          set(oc_kw) == {"version", "opencode_config", "disable_web_search"}
          and oc_kw["opencode_config"] == {"agent": {"build": {"reasoningEffort": "low", "steps": 250}}},
          str(oc_kw))
    check("web default: hermes kwargs are the parity set + disable flag",
          set(h_kw) == {"version", "reasoning_effort", "max_turns", "disable_web_search"}, str(h_kw))

    cfg, err = build_with(TASK_NAMES="fix-git", AGENTS="opencode,pi")
    check("web default: AGENTS without moca prints no moca web warning",
          "predates the web toggle" not in err and "moca has no config/CLI switch" not in err, err)
    check("web default: opencode arm alone still gets the deny",
          (by_import(cfg, "agents.opencode_v2:OpenCodeV2").get("kwargs") or {}).get("disable_web_search") is True)

    cfg, err = build_with(TASK_NAMES="fix-git", WEB_POLICY="default")
    check("WEB_POLICY=default leaves opencode/hermes untouched",
          "disable_web_search" not in (by_import(cfg, "agents.opencode_v2:OpenCodeV2").get("kwargs") or {})
          and "disable_web_search" not in (by_import(cfg, "agents.hermes:Hermes").get("kwargs") or {})
          and "disable_web_search" not in moca_kwargs(cfg)
          and "predates the web toggle" not in err,
          str(cfg["agents"]) + err)
    check("WEB_POLICY=default still keeps the parity knobs",
          (by_import(cfg, "agents.opencode_v2:OpenCodeV2").get("kwargs") or {}).get("opencode_config")
          == {"agent": {"build": {"reasoningEffort": "low", "steps": 250}}}
          and (by_import(cfg, "agents.hermes:Hermes").get("kwargs") or {}).get("max_turns") == 250)

    cfg, err = build_with(TASK_NAMES="fix-git", WEB_POLICY="Disabled")
    check("WEB_POLICY is case-insensitive",
          (by_import(cfg, "agents.opencode_v2:OpenCodeV2").get("kwargs") or {}).get("disable_web_search") is True,
          err)
    try:
        build_with(TASK_NAMES="fix-git", WEB_POLICY="bogus")
    except SystemExit as exc:
        check("unknown WEB_POLICY fails at render", "WEB_POLICY" in str(exc), str(exc))
    else:
        check("unknown WEB_POLICY fails at render", False, "no SystemExit raised")

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
