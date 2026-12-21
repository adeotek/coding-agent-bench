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
from agents.moca import agent_config  # noqa: E402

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

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
