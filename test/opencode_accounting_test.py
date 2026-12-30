#!/usr/bin/env python3
"""Contract test for OpenCode v2 output/reasoning token accounting (no container, no spend).

OpenCode v2.6.7's ``step_finish`` event reports ``tokens.output`` (visible
reply only) and ``tokens.reasoning`` separately, while moca, Pi and Hermes
count reasoning inside their completion totals. The adapter must fold
reasoning into ``n_output_tokens`` and ``trajectory.json`` ``final_metrics``
(keeping the split in ``extra``) without double-counting if Harbor later
starts counting it upstream.

Run under the Harbor tool interpreter (needs harbor imports):

  PYTHONPATH=. "$(uv tool dir)/harbor/bin/python" test/opencode_accounting_test.py
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import agents.opencode_v2 as oc
from harbor.models.agent.context import AgentContext

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def step_start(ts: int) -> dict:
    return {"type": "step_start", "timestamp": ts, "sessionID": "ses_test",
            "part": {"id": f"prt_{ts}", "sessionID": "ses_test", "type": "step-start"}}


def step_finish(ts: int, *, inp: int, out: int, reasoning: int, read: int, write: int,
                cost: float = 0) -> dict:
    return {
        "type": "step_finish",
        "timestamp": ts,
        "sessionID": "ses_test",
        "part": {
            "id": f"prt_fin_{ts}",
            "sessionID": "ses_test",
            "type": "step-finish",
            "reason": "tool-calls",
            "cost": cost,
            "tokens": {
                "input": inp,
                "output": out,
                "reasoning": reasoning,
                "cache": {"read": read, "write": write},
            },
        },
    }


def make_agent(logs_dir: Path) -> oc.OpenCodeV2:
    return oc.OpenCodeV2(
        logs_dir=logs_dir,
        model_name="opencode-go/deepseek-v4.1-flash",
        version="2.6.7",
    )


def write_events(logs_dir: Path, events: list[dict]) -> None:
    (logs_dir / "opencode.txt").write_text("\n".join(json.dumps(e) for e in events) + "\n")


def main() -> int:
    events = [
        {"type": "user", "timestamp": 1798417479000, "sessionID": "ses_test",
         "part": {"text": "go"}},
        step_start(1798417479473),
        {"type": "reasoning", "timestamp": 1798417479860, "sessionID": "ses_test",
         "part": {"type": "reasoning", "text": "Let me inspect the data."}},
        step_finish(1798417480011, inp=3665, out=105, reasoning=7, read=2560, write=0),
        step_start(1798417480763),
        {"type": "text", "timestamp": 1798417480800, "sessionID": "ses_test",
         "part": {"type": "text", "text": "done"}},
        step_finish(1798417481325, inp=619, out=60, reasoning=8, read=6144, write=12),
    ]

    with tempfile.TemporaryDirectory() as td:
        logs = Path(td)
        write_events(logs, events)
        agent = make_agent(logs)
        context = AgentContext()
        agent.populate_context_post_run(context)

        check("input tokens = input + cache.read + cache.write (moca/Hermes convention)",
              context.n_input_tokens == 3665 + 619 + 2560 + 6144 + 12,
              str(context.n_input_tokens))
        check("output tokens = visible output + reasoning",
              context.n_output_tokens == (105 + 7) + (60 + 8),
              str(context.n_output_tokens))
        check("cache tokens = cache.read", context.n_cache_tokens == 2560 + 6144,
              str(context.n_cache_tokens))
        check("a zero reported cost stays None (standardized estimate applies)",
              context.cost_usd is None, str(context.cost_usd))

        traj_path = logs / "trajectory.json"
        check("trajectory.json was written", traj_path.exists())
        traj = json.loads(traj_path.read_text()) if traj_path.exists() else {}
        fm = traj.get("final_metrics") or {}
        check("trajectory total_completion_tokens matches context",
              fm.get("total_completion_tokens") == context.n_output_tokens, str(fm))
        check("trajectory total_prompt_tokens matches context",
              fm.get("total_prompt_tokens") == context.n_input_tokens, str(fm))
        check("trajectory total_cached_tokens matches context",
              fm.get("total_cached_tokens") == context.n_cache_tokens, str(fm))
        extra = fm.get("extra") or {}
        check("trajectory extra.reasoning_tokens = wire reasoning sum",
              extra.get("reasoning_tokens") == 15, str(extra))
        check("trajectory extra.visible_output_tokens = wire visible output sum",
              extra.get("visible_output_tokens") == 165, str(extra))
        check("trajectory extra.cache_write_tokens = wire cache.write sum",
              extra.get("cache_write_tokens") == 12, str(extra))
        check("the trajectory keeps per-step reasoning metrics from upstream",
              any(((s.get("metrics") or {}).get("extra") or {}).get("reasoning_tokens") == 7
                  for s in traj.get("steps") or []),
              str([s.get("metrics") for s in traj.get("steps") or []]))

    # Pure helper: wire totals only count step_finish token blocks
    wire = oc.wire_token_totals(events + [{"type": "text", "part": {"tokens": {"input": 1}}}])
    check("wire_token_totals ignores non-step_finish events and counts steps",
          wire == {"steps": 2, "input": 4284, "output": 165, "reasoning": 15,
                   "cache_read": 8704, "cache_write": 12}, str(wire))

    # Double-count guard: if a future Harbor already reports output+reasoning,
    # leave the reported total alone; a plain visible-only total gets reasoning added.
    check("billed_output_tokens folds reasoning into visible output",
          oc.billed_output_tokens(165, {"output": 165, "reasoning": 15}) == 180)
    check("billed_output_tokens does not double-count when reported already includes reasoning",
          oc.billed_output_tokens(180, {"output": 165, "reasoning": 15}) == 180)
    check("billed_output_tokens with zero reasoning leaves the reported total alone",
          oc.billed_output_tokens(165, {"output": 165, "reasoning": 0}) == 165)
    check("billed_output_tokens falls back to the wire output when reported is 0",
          oc.billed_output_tokens(0, {"output": 165, "reasoning": 15}) == 180)

    # A real (non-zero) cost from the provider is preserved
    with tempfile.TemporaryDirectory() as td:
        logs = Path(td)
        write_events(logs, [
            step_start(1),
            step_finish(2, inp=10, out=5, reasoning=3, read=20, write=0, cost=0.0025),
        ])
        context = AgentContext()
        make_agent(logs).populate_context_post_run(context)
        check("a positive reported cost is kept", context.cost_usd == 0.0025,
              str(context.cost_usd))
        traj = json.loads((logs / "trajectory.json").read_text())
        check("trajectory keeps the positive total_cost_usd",
              (traj.get("final_metrics") or {}).get("total_cost_usd") == 0.0025,
              str(traj.get("final_metrics")))

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
