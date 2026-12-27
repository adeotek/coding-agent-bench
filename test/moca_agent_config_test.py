#!/usr/bin/env python3
"""Contract tests for agents.moca.agent_config — the generated config.jsonc.

The config the adapter writes is what actually reaches moca, so its shape is a
contract, not an implementation detail:

  * the API key is an `env:` reference, never a literal;
  * only the contract keys reach the generated config;
  * bad knobs fail loudly instead of producing a config moca rejects at start.

Run it with the Harbor tool environment (the adapter imports harbor):

    PYTHONPATH=$PWD "$(uv tool dir)/harbor/bin/python" test/moca_agent_config_test.py
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from agents.moca import (Moca, MocaOptions, agent_config, effort_supported,  # noqa: E402
                         permission_flags, web_toggle_supported)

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
    zen = agent_config("opencode-go/deepseek-v4.1-flash", max_steps=250)
    check("zen: model recorded", zen["model"] == "opencode-go/deepseek-v4.1-flash", str(zen))
    check("zen: key is an env reference",
          zen["providers"] == {"opencode-go": {"apiKey": "env:OPENCODE_API_KEY"}}, str(zen["providers"]))
    check("zen: maxSteps written", zen["context"] == {"maxSteps": 250}, str(zen.get("context")))
    check("zen: only contract keys written",
          set(zen) == {"model", "providers", "context"}, str(zen))
    check("zen: empty effort writes no modelEffort", "modelEffort" not in zen, str(zen))

    low = agent_config("opencode-go/deepseek-v4.1-flash", effort="low")
    check("effort: modelEffort written", low.get("modelEffort") == "low", str(low))
    check("effort: does not disturb maxSteps",
          low.get("context") == {"maxSteps": 250}, str(low.get("context")))

    expect_error("missing provider/model is refused", lambda: agent_config("deepseek-v4.1-flash"))
    expect_error("unknown effort value is refused",
                 lambda: agent_config("opencode-go/x", effort="ultra"))

    # v0.9.8 added the web toggle (`web.enabled=false`), so Harbor's shared
    # disable_web_search option is accepted and agent_config writes the key.
    check("options accept the supported knobs",
          MocaOptions(version="v0.9.8", max_steps=250, mode="yolo", effort="low").effort == "low")
    check("options default disable_web_search to False", MocaOptions().disable_web_search is False)
    check("options accept disable_web_search=true",
          MocaOptions(disable_web_search=True).disable_web_search is True)
    web_cfg = agent_config("opencode-go/deepseek-v4.1-flash", disable_web=True)
    check("web: disable_web writes web.enabled=false", web_cfg.get("web") == {"enabled": False}, str(web_cfg))
    check("web: default leaves the web key out", "web" not in agent_config("opencode-go/x"), "web key present")
    check("web: only the web key is added",
          set(web_cfg) == {"model", "providers", "context", "web"}
          and web_cfg.get("context") == {"maxSteps": 250}, str(web_cfg))
    check("capability: native_web_tools declared (Harbor drives the toggle)",
          Moca.capabilities.native_web_tools is True)

    # modelEffort arrived in v0.7.11; older pins strict-decode the config and
    # would reject the key, so run() drops it for them (bisect-friendly).
    check("effort: supported on the default pin", effort_supported(None) and effort_supported("v0.9.8"))
    check("effort: supported from v0.7.11", effort_supported("v0.7.11") and effort_supported("0.7.11"))
    check("effort: dropped on v0.7.10 and older",
          not effort_supported("v0.7.10") and not effort_supported("v0.3.2"))
    check("effort: unparsable version assumed current", effort_supported("nightly"))
    check("permission flags stay version-dispatched",
          permission_flags("v0.9.8", "yolo") == "--mode yolo "
          and permission_flags("v0.3.2", "yolo") == "--yolo ")
    # web.enabled arrived in v0.9.8; older pins strict-decode the config and
    # have no switch, so run() drops the key for them (bisect-friendly).
    check("web toggle: supported from v0.9.8",
          web_toggle_supported("v0.9.8") and web_toggle_supported("0.9.8") and web_toggle_supported(None))
    check("web toggle: dropped on v0.9.7 and older",
          not web_toggle_supported("v0.9.7") and not web_toggle_supported("v0.3.2"))
    check("web toggle: unparsable version assumed current", web_toggle_supported("nightly"))

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
