#!/usr/bin/env python3
"""Contract test for Hermes timeout telemetry (no container, no spend).

Harbor cancels the agent phase on ``AgentTimeoutError`` before upstream's
post-exit ``hermes sessions export`` runs, so a timed-out Hermes trial used
to report 0 tokens. The adapter's run line now wraps ``hermes chat`` with a
background mirror that refreshes ``hermes-session.jsonl`` (bare export, since
``--source`` filters to ended sessions only) and a ``state.db`` snapshot, and
``populate_context_post_run`` reads that snapshot — narrowing a multi-session
export to the trial's own oneshot record, or falling back to sqlite.

Run under the Harbor tool interpreter (needs harbor imports):

  PYTHONPATH=. "$(uv tool dir)/harbor/bin/python" test/hermes_timeout_mirror_test.py
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import agents.hermes as h
from harbor.models.agent.context import AgentContext

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def make_mock_bin(tmp: Path, *, exit_code: int = 0, ticks: int = 40) -> Path:
    """A mock `hermes` that simulates a live chat session plus session export."""
    home = tmp / "home"
    bin_dir = tmp / "bin"
    if bin_dir.exists():
        shutil.rmtree(bin_dir)
    home.mkdir(parents=True, exist_ok=True)
    bin_dir.mkdir()
    mock = bin_dir / "hermes"
    mock.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "sessions" ] && [ "$2" = "export" ]; then\n'
        '  [ -f "$HOME/live_session.jsonl" ] || exit 1\n'
        '  cat "$HOME/live_session.jsonl" > "$3"\n'
        "  exit 0\n"
        "fi\n"
        "i=0\n"
        f"while [ $i -lt {ticks} ]; do\n"
        "  i=$((i+1))\n"
        '  printf \'{"id":"s1","source":"oneshot","started_at":1,"input_tokens":%s,'
        '"output_tokens":10,"cache_read_tokens":0,"cache_write_tokens":0,'
        '"reasoning_tokens":2,"api_call_count":1,"messages":[]}\\n\' "$i" '
        '> "$HOME/live_session.jsonl"\n'
        '  echo "turn $i"\n'
        "  sleep 0.5\n"
        "done\n"
        f"exit {exit_code}\n"
    )
    mock.chmod(0o755)
    return bin_dir


def run_shell(cmd: str, tmp: Path, *, timeout_s: float | None) -> int:
    env = dict(os.environ, HOME=str(tmp / "home"), PATH=f"{tmp / 'bin'}:" + os.environ["PATH"])
    full = "set -o pipefail; " + cmd
    if timeout_s is None:
        return subprocess.run(["bash", "-c", full], env=env).returncode
    proc = subprocess.Popen(
        ["bash", "-c", full], env=env, start_new_session=True,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    time.sleep(timeout_s)
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
    return proc.returncode if proc.returncode is not None else -1


def parse_session_file(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text().splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def make_sqlite_fixture(path: Path) -> None:
    conn = sqlite3.connect(str(path))
    conn.execute(
        "CREATE TABLE sessions ("
        "id TEXT, source TEXT, started_at REAL, last_activity_at REAL, "
        "input_tokens INTEGER, output_tokens INTEGER, cache_read_tokens INTEGER, "
        "cache_write_tokens INTEGER, reasoning_tokens INTEGER, api_call_count INTEGER, "
        "actual_cost_usd REAL, estimated_cost_usd REAL, parent_session_id TEXT)"
    )
    conn.executemany(
        "INSERT INTO sessions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            ("old", "cli", 1.0, 1.0, 1, 1, 0, 0, 0, 1, 0.0, 0.0, None),
            ("sub", "tool", 5.0, 500.0, 999, 999, 0, 0, 0, 1, 0.0, 0.0, "main"),
            ("main", "oneshot", 2.0, 10.0, 100, 20, 50, 5, 4, 3, 0.0, 0.0, None),
        ],
    )
    conn.commit()
    conn.close()


def main() -> int:
    # --- 1. generated shell command shape -----------------------------------
    cmd = h.hermes_run_command(
        'export PATH="$HOME/.local/bin:$PATH" && hermes --yolo chat -q "$HERMES_INSTRUCTION" -Q --model m',
        "/logs/agent/hermes.txt",
        "/logs/agent/hermes-session.jsonl",
    )
    check("mirror runs every 10s by default", "sleep 10" in cmd)
    check("mirror uses a bare export (no --source: filtered exports skip open sessions)",
          "hermes sessions export" in cmd and "--source" not in cmd, cmd)
    check("mirror replaces the session file atomically with mv -f",
          "mv -f" in cmd and "hermes-session.jsonl" in cmd)
    check("mirror snapshots state.db and its -wal beside the session file",
          "hermes-state.db" in cmd and 'for suffix in \'\' \'-wal\'' in cmd, cmd)
    check("mirror loop is backgrounded and killed on exit",
          "hermes_mirror_pid=$!" in cmd and 'kill "$hermes_mirror_pid"' in cmd)
    check("exit code is preserved across the tee pipe",
          "echo $? >/tmp/hermes.exit" in cmd and "exit $code" in cmd)
    check("chat output is teed to the agent log",
          "stdbuf -oL tee /logs/agent/hermes.txt" in cmd)

    # --- 2. killed run: mirror leaves a parseable session + state snapshot ---
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        make_mock_bin(tmp)
        logs = tmp / "logs"
        logs.mkdir()
        (tmp / "home" / "state.db").write_text("db-v1")
        (tmp / "home" / "state.db-wal").write_text("wal-v1")
        state_copy = logs / "hermes-state.db"
        cmd = h.hermes_run_command(
            'export PATH="$HOME/.local/bin:$PATH" && hermes --yolo chat -q x',
            str(logs / "hermes.txt"),
            str(logs / "hermes-session.jsonl"),
            interval_sec=1,
            mirror_tmp=str(tmp / "mirror.tmp"),
            state_db=str(tmp / "home" / "state.db"),
            state_copy=str(state_copy),
        )
        run_shell(cmd, tmp, timeout_s=3.5)
        sessions = parse_session_file(logs / "hermes-session.jsonl")
        check("killed run: mirror left a session record",
              len(sessions) == 1 and sessions[0].get("input_tokens", 0) > 0, str(sessions))
        check("killed run: agent log was teed", (logs / "hermes.txt").exists()
              and "turn" in (logs / "hermes.txt").read_text())
        check("killed run: state.db snapshot copied",
              state_copy.exists() and state_copy.read_text() == "db-v1")
        check("killed run: state.db-wal snapshot copied",
              (logs / "hermes-state.db-wal").exists())

    # --- 3. clean exit: exit code propagates across the tee pipe -------------
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        make_mock_bin(tmp, exit_code=7, ticks=4)
        logs = tmp / "logs"
        logs.mkdir()
        cmd = h.hermes_run_command(
            'export PATH="$HOME/.local/bin:$PATH" && hermes --yolo chat -q x',
            str(logs / "hermes.txt"),
            str(logs / "hermes-session.jsonl"),
            interval_sec=1,
            mirror_tmp=str(tmp / "mirror.tmp"),
            state_db=str(tmp / "home" / "state.db"),
            state_copy=str(logs / "hermes-state.db"),
        )
        rc = run_shell(cmd, tmp, timeout_s=None)
        check("non-zero chat exit propagates (7)", rc == 7, str(rc))

    # --- 4. multi-session export narrowing -----------------------------------
    sub = {"id": "sub", "source": "tool", "parent_session_id": "main", "started_at": 20,
           "input_tokens": 999, "output_tokens": 999, "cache_read_tokens": 0,
           "cache_write_tokens": 0, "reasoning_tokens": 0, "api_call_count": 1}
    main_rec = {"id": "main", "source": "oneshot", "started_at": 10,
                "input_tokens": 100, "output_tokens": 20, "cache_read_tokens": 50,
                "cache_write_tokens": 5, "reasoning_tokens": 4, "api_call_count": 3,
                "actual_cost_usd": 0.25}
    legacy_cli = {"id": "legacy", "source": "cli", "started_at": 5, "input_tokens": 7,
                  "output_tokens": 3}
    text = "\n".join(json.dumps(r) for r in (sub, main_rec, legacy_cli)) + "\n"
    totals = h.session_totals(text)
    check("multi-session export picks the oneshot main record, not the newer subagent",
          totals is not None and totals["id"] == "main", str(totals))
    check("main record totals exclude cache reads from the raw input count",
          totals is not None and totals["prompt"] == 100 + 50 + 5
          and totals["completion"] == 20 and totals["cache_read"] == 50
          and totals["reasoning"] == 4 and totals["api_calls"] == 3,
          str(totals))
    check("actual cost is carried", totals is not None and totals["cost"] == 0.25, str(totals))

    cli_only = h.session_totals(json.dumps(legacy_cli) + "\n")
    check("legacy cli source is accepted when no oneshot record exists",
          cli_only is not None and cli_only["id"] == "legacy", str(cli_only))
    tool_only = h.session_totals(json.dumps(sub) + "\n")
    check("a tool-only file falls back to the record carrying token totals",
          tool_only is not None and tool_only["id"] == "sub", str(tool_only))
    check("message-only records are still ignored",
          h.session_totals(json.dumps({"role": "assistant", "usage": {"prompt_tokens": 1}}) + "\n") is None)
    tie = h.select_session_record(
        json.dumps({**main_rec, "id": "first"}, separators=(",", ":")) + "\n"
        + json.dumps({**main_rec, "id": "second"}, separators=(",", ":")) + "\n"
    )
    check("equal started_at keeps file order (MRU-first)", tie is not None and '"first"' in tie, str(tie))

    # --- 5. sqlite fallback reader -------------------------------------------
    with tempfile.TemporaryDirectory() as td:
        db = Path(td) / "hermes-state.db"
        make_sqlite_fixture(db)
        db_totals = h.sqlite_session_totals(db)
        check("sqlite fallback reads the newest oneshot session row",
              db_totals is not None and db_totals["id"] == "main"
              and db_totals["prompt"] == 155 and db_totals["completion"] == 20
              and db_totals["cache_read"] == 50 and db_totals["reasoning"] == 4
              and db_totals["api_calls"] == 3, str(db_totals))
        empty = Path(td) / "empty.db"
        sqlite3.connect(str(empty)).close()
        check("sqlite fallback returns None for a schema-less snapshot",
              h.sqlite_session_totals(empty) is None)
        check("sqlite fallback returns None for a missing file",
              h.sqlite_session_totals(Path(td) / "nope.db") is None)

    # --- 6. populate_context_post_run on a timeout mirror snapshot -----------
    with tempfile.TemporaryDirectory() as td:
        logs = Path(td)
        mirrored = dict(main_rec)
        mirrored["messages"] = [
            {"role": "user", "content": "go"},
            {"role": "assistant", "content": "working"},
        ]
        (logs / "hermes-session.jsonl").write_text(
            json.dumps(sub) + "\n" + json.dumps(mirrored) + "\n"
        )
        agent = h.Hermes(logs_dir=logs, model_name="opencode-go/deepseek-v4.1-flash",
                         version="v1.1.0")
        ctx = AgentContext()
        agent.populate_context_post_run(ctx)
        check("mirrored timeout trial reports non-zero input tokens",
              ctx.n_input_tokens == 155, str(ctx.n_input_tokens))
        check("mirrored timeout trial reports completion tokens",
              ctx.n_output_tokens == 20, str(ctx.n_output_tokens))
        check("mirrored timeout trial reports cache tokens",
              ctx.n_cache_tokens == 50, str(ctx.n_cache_tokens))
        check("mirrored timeout trial reports the reported cost", ctx.cost_usd == 0.25,
              str(ctx.cost_usd))
        remaining = [l for l in (logs / "hermes-session.jsonl").read_text().splitlines() if l.strip()]
        check("multi-session snapshot is narrowed to one record before ATIF",
              len(remaining) == 1 and json.loads(remaining[0])["id"] == "main", str(remaining))
        traj = json.loads((logs / "trajectory.json").read_text())
        fm = traj.get("final_metrics") or {}
        check("trajectory final_metrics match the mirrored totals",
              fm.get("total_prompt_tokens") == 155
              and fm.get("total_completion_tokens") == 20
              and fm.get("total_cached_tokens") == 50, str(fm))
        extra = fm.get("extra") or {}
        check("trajectory extra keeps reasoning/cache_write/api_calls",
              extra.get("reasoning_tokens") == 4 and extra.get("cache_write_tokens") == 5
              and extra.get("api_calls") == 3, str(extra))

    # --- 7. populate_context_post_run sqlite fallback (no export at all) -----
    with tempfile.TemporaryDirectory() as td:
        logs = Path(td)
        make_sqlite_fixture(logs / "hermes-state.db")
        agent = h.Hermes(logs_dir=logs, model_name="opencode-go/deepseek-v4.1-flash",
                         version="v1.1.0")
        ctx = AgentContext()
        agent.populate_context_post_run(ctx)
        check("sqlite fallback populates context when the export is missing",
              ctx.n_input_tokens == 155 and ctx.n_output_tokens == 20
              and ctx.n_cache_tokens == 50, f"{ctx.n_input_tokens}/{ctx.n_output_tokens}")

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
