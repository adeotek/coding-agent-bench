#!/usr/bin/env python3
"""Unit tests for the Pi parity adapter (no container, no spend).

Run under the Harbor tool interpreter (needs harbor imports):

  PYTHONPATH=. "$(uv tool dir)/harbor/bin/python" test/pi_adapter_test.py
"""
from __future__ import annotations

import json

import agents.pi as p

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def main() -> int:
    tools = ["read", "bash", "edit", "write", "grep", "find", "ls"]
    check("settings_dict writes defaultTools", p.settings_dict(tools) == {"defaultTools": tools})
    check("settings_dict copies the list (no aliasing)",
          p.settings_dict(tools)["defaultTools"] is not tools)
    cmd = p.settings_command(tools)
    check("settings_command writes ~/.pi/agent/settings.json",
          ".pi/agent/settings.json" in cmd and "mkdir -p" in cmd, cmd)
    check("settings_command embeds the JSON payload",
          json.dumps({"defaultTools": tools}, separators=(",", ":")) in cmd, cmd)

    options = p.PiOptions(default_tools=tools, reasoning_effort="low", max_turns=250)
    check("PiOptions accepts parity kwargs",
          options.default_tools == tools and options.reasoning_effort == "low" and options.max_turns == 250,
          str(options))
    plain = p.PiOptions()
    check("PiOptions defaults stay stock",
          plain.default_tools is None and plain.reasoning_effort is None and plain.max_turns is None,
          str(plain))
    check("custom adapter keeps the upstream agent name", p.Pi.name() == "pi", p.Pi.name())

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
