#!/usr/bin/env python3
"""Contract tests for agents.moca.agent_config — the generated config.jsonc.

The config the adapter writes is what actually reaches moca, so its shape is a
contract, not an implementation detail:

  * the API key is an `env:` reference, never a literal;
  * `codemode` is written only when `on` (v0.8.x pins reject a key they predate);
  * bad knobs fail loudly instead of producing a config moca rejects at start.

Run it with the Harbor tool environment (the adapter imports harbor):

    PYTHONPATH=$PWD "$(uv tool dir)/harbor/bin/python" test/moca_agent_config_test.py
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from agents.moca import agent_config, effort_supported, permission_flags  # noqa: E402

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def expect_error(name: str, fn) -> None:
    try:
        fn()
        check(name, False, "no ValueError raised")
    except ValueError:
        check(name, True)


def main() -> int:
    zen = agent_config("opencode-go/deepseek-v4.1-flash", max_steps=250, codemode="off")
    check("zen: model recorded", zen["model"] == "opencode-go/deepseek-v4.1-flash", str(zen))
    check("zen: key is an env reference",
          zen["providers"] == {"opencode-go": {"apiKey": "env:OPENCODE_API_KEY"}}, str(zen["providers"]))
    check("zen: maxSteps written", zen["context"] == {"maxSteps": 250}, str(zen.get("context")))
    check("zen: codemode off writes no codemode block", "codemode" not in zen, str(zen))
    check("zen: empty effort writes no modelEffort", "modelEffort" not in zen, str(zen))

    low = agent_config("opencode-go/deepseek-v4.1-flash", effort="low")
    check("effort: modelEffort written", low.get("modelEffort") == "low", str(low))
    check("effort: does not disturb maxSteps",
          low.get("context") == {"maxSteps": 250}, str(low.get("context")))

    on = agent_config("opencode-go/deepseek-v4.1-flash", codemode="on")
    check("codemode on: block written", on.get("codemode") == {"mode": "on"}, str(on.get("codemode")))
    check("codemode on: surface unchanged elsewhere",
          on["providers"] == zen["providers"] and on["context"] == zen["context"], str(on))

    empty = agent_config("opencode-go/deepseek-v4.1-flash", codemode="")
    check("codemode empty: treated as off", "codemode" not in empty, str(empty))

    expect_error("missing provider/model is refused", lambda: agent_config("deepseek-v4.1-flash"))
    expect_error("unknown codemode value is refused",
                 lambda: agent_config("opencode-go/x", codemode="always"))
    expect_error("unknown effort value is refused",
                 lambda: agent_config("opencode-go/x", effort="ultra"))

    # modelEffort arrived in v0.7.11; older pins strict-decode the config and
    # would reject the key, so run() drops it for them (bisect-friendly).
    check("effort: supported on the default pin", effort_supported(None) and effort_supported("v0.9.5"))
    check("effort: supported from v0.7.11", effort_supported("v0.7.11") and effort_supported("0.7.11"))
    check("effort: dropped on v0.7.10 and older",
          not effort_supported("v0.7.10") and not effort_supported("v0.3.2"))
    check("effort: unparsable version assumed current", effort_supported("nightly"))
    check("permission flags stay version-dispatched",
          permission_flags("v0.9.5", "yolo") == "--mode yolo "
          and permission_flags("v0.3.2", "yolo") == "--yolo ")

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
