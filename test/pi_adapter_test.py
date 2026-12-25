#!/usr/bin/env python3
"""Unit tests for the Pi parity adapter (no container, no spend).

Run under the Harbor tool interpreter (needs harbor imports):

  PYTHONPATH=. "$(uv tool dir)/harbor/bin/python" test/pi_adapter_test.py
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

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
    check("settings_command also covers Harbor's isolated config dir",
          "/tmp/harbor-pi-agent/settings.json" in cmd, cmd)
    check("settings_command embeds the JSON payload",
          json.dumps({"defaultTools": tools}, separators=(",", ":")) in cmd, cmd)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        isolated = tmp / "isolated"
        shell_cmd = p.settings_command(tools, isolated_dir=str(isolated))
        env = dict(os.environ, HOME=str(tmp / "home"))
        proc = subprocess.run(["sh", "-c", shell_cmd], env=env, capture_output=True, text=True)
        home_file = tmp / "home" / ".pi" / "agent" / "settings.json"
        isolated_file = isolated / "settings.json"
        check("settings_command succeeds and writes both files",
              proc.returncode == 0 and home_file.is_file() and isolated_file.is_file(),
              proc.stderr)
        check("both settings files carry defaultTools",
              home_file.is_file() and isolated_file.is_file()
              and json.loads(home_file.read_text()) == {"defaultTools": tools}
              and json.loads(isolated_file.read_text()) == {"defaultTools": tools})

    options = p.PiOptions(default_tools=tools, reasoning_effort="low", max_turns=250)
    check("PiOptions accepts parity kwargs",
          options.default_tools == tools and options.reasoning_effort == "low" and options.max_turns == 250,
          str(options))
    plain = p.PiOptions()
    check("PiOptions defaults stay stock",
          plain.default_tools is None and plain.reasoning_effort is None and plain.max_turns is None,
          str(plain))
    check("custom adapter keeps the upstream agent name", p.Pi.name() == "pi", p.Pi.name())
    check("Pi declares no native web tools (structurally web-less)", p.Pi.capabilities.native_web_tools is False)

    # web-tool guard: no web/browser name may enter the default-tools whitelist
    check("web_capable_tools flags web*/browser* names",
          p.web_capable_tools(["read", "web", "web_search", "browser_exec", "bash"])
          == ["web", "web_search", "browser_exec"],
          str(p.web_capable_tools(["read", "web", "web_search", "browser_exec", "bash"])))
    check("the parity seven are not web-capable", p.web_capable_tools(tools) == [])
    try:
        p.PiOptions(default_tools=["read", "webfetch"])
        check("PiOptions rejects a web tool in default_tools", False, "no ValidationError")
    except ValueError as exc:
        check("PiOptions rejects a web tool in default_tools", "webfetch" in str(exc), str(exc))
    try:
        p.PiOptions(default_tools=["browser_exec"])
        check("PiOptions rejects a browser tool in default_tools", False, "no ValidationError")
    except ValueError as exc:
        check("PiOptions rejects a browser tool in default_tools", "browser_exec" in str(exc), str(exc))

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
