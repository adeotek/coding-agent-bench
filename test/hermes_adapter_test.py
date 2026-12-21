#!/usr/bin/env python3
"""Unit tests for the Hermes adapter's pure helpers (no container, no spend).

Run under the Harbor tool interpreter (needs harbor imports):

  PYTHONPATH=. "$(uv tool dir)/harbor/bin/python" test/hermes_adapter_test.py
"""
from __future__ import annotations

import json

import agents.hermes as h

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def main() -> int:
    # unknown provider prefix (opencode-go) splits for the custom provider
    check(
        "opencode-go/ alias splits to the bare model id",
        h.Hermes._parse_model_name_for_connection("opencode-go/deepseek-v4.1-flash")
        == ("opencode-go", "deepseek-v4.1-flash"),
    )
    check(
        "known provider prefixes are left to upstream",
        h.Hermes._parse_model_name_for_connection("openai/gpt-5.4") == ("openai", "gpt-5.4"),
    )

    # v1.0.x session export record: totals on the session, input excludes cache
    record = {
        "id": "local-abc",
        "input_tokens": 10339,
        "output_tokens": 83,
        "cache_read_tokens": 10752,
        "cache_write_tokens": 4,
        "reasoning_tokens": 2,
        "api_call_count": 2,
        "estimated_cost_usd": 0.0,
        "actual_cost_usd": None,
    }
    totals = h.session_totals(json.dumps(record) + "\n")
    check("session totals parse from the session record", totals is not None)
    if totals:
        check("prompt tokens include cache read + write",
              totals["prompt"] == 10339 + 10752 + 4, str(totals))
        check("completion tokens", totals["completion"] == 83, str(totals))
        check("cache tokens are the cache reads", totals["cache_read"] == 10752, str(totals))
        check("zero/unpriced cost stays None", totals["cost"] is None, str(totals))
        check("session id", totals["id"] == "local-abc", str(totals))

    # per-message usage (the old shape) is not a session record
    check(
        "message-only records are ignored",
        h.session_totals(json.dumps({"role": "assistant", "usage": {"prompt_tokens": 1}}) + "\n") is None,
    )

    # parity: agent.reasoning_effort is added to Harbor's generated config
    import yaml
    from harbor.agents.installed.hermes import Hermes as UpstreamHermes

    base = h.with_reasoning_effort(
        UpstreamHermes._build_config_yaml("deepseek-v4.1-flash", 250), None
    )
    parsed_base = yaml.safe_load(base)
    check("hermes config keeps agent.max_turns", parsed_base["agent"]["max_turns"] == 250, str(parsed_base))
    check("hermes config omits reasoning_effort by default",
          "reasoning_effort" not in parsed_base["agent"], str(parsed_base))
    pinned = yaml.safe_load(h.with_reasoning_effort(base, "low"))
    check("hermes config pins agent.reasoning_effort",
          pinned["agent"]["reasoning_effort"] == "low" and pinned["agent"]["max_turns"] == 250,
          str(pinned))
    off = yaml.safe_load(h.with_reasoning_effort(base, "off"))
    check("shared 'off' maps to Hermes's 'none' (disabled), not a silent default",
          off["agent"]["reasoning_effort"] == "none", str(off))
    check("effort value is normalized", 
          yaml.safe_load(h.with_reasoning_effort(base, " Low "))["agent"]["reasoning_effort"] == "low")
    options = h.HermesOptions(reasoning_effort="low", max_turns=250)
    check("HermesOptions accepts the parity kwargs",
          options.reasoning_effort == "low" and options.max_turns == 250, str(options))
    # the subclass override (as run() calls it) adds the effort to YAML
    inst = h.Hermes.__new__(h.Hermes)
    inst.options = options
    pinned_inst = yaml.safe_load(inst._build_config_yaml("deepseek-v4.1-flash", 250))
    check("Hermes._build_config_yaml override pins effort",
          pinned_inst["agent"]["reasoning_effort"] == "low"
          and pinned_inst["agent"]["max_turns"] == 250, str(pinned_inst))
    # a real cost is carried
    totals = h.session_totals(json.dumps({**record, "actual_cost_usd": 0.25}) + "\n")
    check("actual cost is used when present", totals is not None and totals["cost"] == 0.25, str(totals))

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
