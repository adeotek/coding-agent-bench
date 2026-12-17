#!/usr/bin/env python3
"""Codemode mechanism check for the 2026-12-17 comparison's moca arms.

Per the pre-registration: every moca-on session's systemPrompt must carry the
codemode tool description ("sandboxed reactor") and the transcript must contain
codemode tool calls; every moca-off session must carry the tool-list prompt and
no codemode calls. Prints per-job counts of prompt markers, tool calls and
session metadata (model, mocaVersion) so the report quotes audited numbers.
"""
from __future__ import annotations

import glob
import json
import sys
from collections import Counter
from pathlib import Path

MARK_ON = "sandboxed reactor"
MARK_OFF = "through tools."


def scan(job_dir: Path) -> dict:
    out = {
        "job": job_dir.name,
        "sessions": 0,
        "on_prompt": 0,
        "off_prompt": 0,
        "neither": 0,
        "both": 0,
        "trials_with_codemode_calls": 0,
        "trials_without_session": 0,
        "tool_calls": Counter(),
        "models": Counter(),
        "versions": Counter(),
        "bad_json_lines": 0,
    }
    trial_dirs = sorted(glob.glob(str(job_dir / "*")))
    for t in trial_dirs:
        p = Path(t) / "agent" / "moca-session.jsonl"
        if not p.is_file() or Path(t).name in ("agent", "artifacts", "verifier", "setup"):
            if Path(t).is_dir() and Path(t).name not in ("agent", "artifacts", "verifier", "setup"):
                out["trials_without_session"] += 1
            continue
        out["sessions"] += 1
        prompt = ""
        saw_codemode = False
        for line in p.open(errors="replace"):
            try:
                rec = json.loads(line)
            except Exception:
                out["bad_json_lines"] += 1
                continue
            if rec.get("type") == "session" and not prompt:
                s = rec.get("session") or {}
                prompt = s.get("systemPrompt") or ""
                out["models"][s.get("model") or "?"] += 1
                out["versions"][s.get("mocaVersion") or "?"] += 1
            elif rec.get("type") == "tool_use":
                name = ((rec.get("toolUse") or {}).get("call") or {}).get("name") or "?"
                out["tool_calls"][name] += 1
                if name == "codemode":
                    saw_codemode = True
        on = MARK_ON in prompt
        off = MARK_OFF in prompt
        out["on_prompt"] += int(on)
        out["off_prompt"] += int(off)
        out["both"] += int(on and off)
        out["neither"] += int(not on and not off)
        out["trials_with_codemode_calls"] += int(saw_codemode)
    return out


def main() -> int:
    for arg in sys.argv[1:]:
        s = scan(Path(arg))
        print(f"== {s['job']}")
        print(f"   sessions {s['sessions']} (no session file: {s['trials_without_session']}, bad json lines {s['bad_json_lines']})")
        print(f"   prompt markers: codemode/on {s['on_prompt']}, tool-list/off {s['off_prompt']}, both {s['both']}, neither {s['neither']}")
        print(f"   trials with >=1 codemode call: {s['trials_with_codemode_calls']}")
        print(f"   tool calls: {dict(s['tool_calls'])}")
        print(f"   models: {dict(s['models'])}, versions: {dict(s['versions'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
