#!/usr/bin/env python3
"""Contract test for the OpenCode v2 arm's web-tool policy (no container, no spend).

Harbor 0.25.0 declares OpenCode's native web tools and turns the shared
``disable_web_search`` option into ``permission: {"websearch": "deny",
"webfetch": "deny"}`` in ``~/.config/opencode/opencode.json``. OpenCodeV2
inherits that writer and calls it from run(), so WEB_POLICY=disabled reaches
the CLI without an override. Pin the generated config here.

Run under the Harbor tool interpreter (needs harbor imports):

  PYTHONPATH=. "$(uv tool dir)/harbor/bin/python" test/opencode_web_policy_test.py
"""
from __future__ import annotations

import shlex
from pathlib import Path

import agents.opencode_v2 as oc

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def config_from_command(cmd: str | None) -> dict:
    """Decode the opencode.json payload out of the echo-based writer command."""
    import json

    if not cmd or "echo " not in cmd:
        return {}
    payload = cmd.split("echo ", 1)[1].rsplit(" > ~/.config/opencode/opencode.json", 1)[0]
    return json.loads(shlex.split(payload)[0])


def make_agent(disable: bool, opencode_config: dict | None = None) -> "oc.OpenCodeV2":
    return oc.OpenCodeV2(
        logs_dir=Path("/tmp/oc-web-policy-logs"),
        model_name="opencode-go/deepseek-v4.1-flash",
        opencode_config=opencode_config if opencode_config is not None else {
            "agent": {"build": {"reasoningEffort": "low", "steps": 250}}
        },
        disable_web_search=disable,
        version="2.6.7",
    )


def main() -> int:
    check("opencode adapter declares native_web_tools (Harbor drives the deny)",
          oc.OpenCodeV2.capabilities.native_web_tools is True)
    cfg = config_from_command(make_agent(True)._build_register_config_command())
    check("disable_web_search=true writes permission denies",
          cfg.get("permission") == {"websearch": "deny", "webfetch": "deny"}, str(cfg.get("permission")))
    check("the effort/step overlay survives the deny",
          cfg.get("agent") == {"build": {"reasoningEffort": "low", "steps": 250}}, str(cfg.get("agent")))
    check("the provider registration survives the deny",
          "opencode-go" in (cfg.get("provider") or {}), str(cfg.get("provider")))
    cfg_off = config_from_command(make_agent(False)._build_register_config_command())
    check("disable_web_search=false leaves permissions alone",
          "permission" not in cfg_off, str(cfg_off.get("permission")))

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
