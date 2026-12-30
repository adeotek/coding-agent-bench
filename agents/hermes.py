"""Harbor adapter for Hermes Agent — https://github.com/NousResearch/hermes-agent.

Harbor 0.25.0 ships a built-in ``hermes`` agent that installs the pinned
release with upstream's ``install.sh --skip-setup --branch <tag>`` and drives
it with ``hermes --yolo chat -q ... -Q --model ... --provider custom:runtime``.

Its install command does not survive real releases as shipped:

* it ends with ``hermes version``, which is not a CLI subcommand (the CLI
  answers ``hermes --version``; the ``version`` subcommand was removed
  upstream), so the installer succeeds and the trailing check exits non-zero;
* it runs ``install.sh`` with the default data root (``~/.hermes``) and then
  exports ``HERMES_HOME=/tmp/hermes`` for the agent phase. A CLI invocation
  under the second data root has no committed dependency environment and the
  launcher exits with "no dependency environment is committed for this
  install; run `hermes pm repair`" — the reason the install check fails even
  with the right flag.

This subclass fixes the install path (``install()`` / ``get_version_command()``):
it installs with ``--hermes-home /tmp/hermes`` (the data root ``run()``
already uses) and closes with ``hermes --version``. For the parity contract it
also adds ``HermesOptions.reasoning_effort``, declares the capability and
injects ``agent.reasoning_effort`` into the generated config YAML. Everything
else is inherited from ``harbor.agents.installed.hermes.Hermes`` and required no
change — verified against a real v1.1.0 smoke run:

* credential resolution: the custom provider profile at ``base_url``
  (``https://opencode.ai/zen/go/v1``) with ``api_mode: chat_completions`` and
  the key injected as ``OPENAI_API_KEY`` (``model_api_key_name:
  OPENCODE_API_KEY`` → ``OPENAI_API_KEY``);
* the config writer, toolset and memory settings;
* the run line, session export, ATIF conversion and token metrics
  (``populate_context_post_run``).

The agent name stays ``hermes`` (same as upstream) so results remain
comparable across runs; the pinned version travels in ``kwargs.version``.
"""
from __future__ import annotations

import json
import logging
import shlex
import sqlite3
from pathlib import Path
from typing import override

import yaml
from pydantic import Field

from harbor.agents.capabilities import AgentCapabilities
from harbor.agents.installed.base import with_prompt_template
from harbor.agents.installed.hermes import Hermes as _UpstreamHermes
from harbor.agents.installed.hermes import HermesOptions as _UpstreamHermesOptions
from harbor.agents.installed.hermes import _NATIVE_PROVIDERS, _hermes_provider
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext
from harbor.models.trial.result import AgentInfo, ModelInfo

# One data root for install, version check and run (upstream's run() already
# points HERMES_HOME here; the stock install left it at ~/.hermes instead).
_HERMES_HOME = "/tmp/hermes"
_SESSION_FILENAME = "hermes-session.jsonl"
_STATE_DB_FILENAME = "hermes-state.db"
_OUTPUT_FILENAME = "hermes.txt"
# Background mirror cadence. Harbor kills the agent phase on AgentTimeoutError
# and the post-exit export never runs there, so a timeout trial keeps the newest
# snapshot taken within this interval.
_MIRROR_INTERVAL_SEC = 10
_MIRROR_TMP = "/tmp/hermes-mirror.jsonl"
_FINAL_TMP = "/tmp/hermes-final.jsonl"

log = logging.getLogger(__name__)


class HermesOptions(_UpstreamHermesOptions):
    """Harbor Hermes options plus the parity reasoning-effort pin."""

    reasoning_effort: str | None = Field(
        default=None,
        description="agent.reasoning_effort written into config.yaml; None leaves Hermes's default.",
    )


# moca/Pi spell "thinking disabled" as `off`; Hermes's vocabulary has no
# `off` and would silently fall back to its default (medium), so translate.
_EFFORT_ALIASES = {"off": "none"}

# Hermes's built-in web tools live in these toolsets (tools/toolsets.py:
# `web` = web_search + web_extract, `search` is the web_search-only alias,
# `browser` = browser_* including browser_exec). `agent.disabled_toolsets` is
# the config.yaml hard-suppression applied last in
# tools/toolsets.py::_select_tool_names, so listing them strips the tools even
# inside the `hermes-cli` composite bundle (verified: 41 → 35 tools, zero
# web/browser tools left).
WEB_TOOLSETS = ("web", "browser")


def with_web_tools_disabled(config_yaml: str, disabled: bool) -> str:
    """Add the web toolsets to ``agent.disabled_toolsets`` when ``disabled``."""
    if not disabled:
        return config_yaml
    data = yaml.safe_load(config_yaml)
    if not isinstance(data, dict):
        raise ValueError("Hermes config YAML did not parse to a mapping")
    agent = data.get("agent")
    if not isinstance(agent, dict):
        agent = {}
        data["agent"] = agent
    existing = agent.get("disabled_toolsets")
    if isinstance(existing, str):
        names = [part.strip() for part in existing.split(",") if part.strip()]
    elif isinstance(existing, list):
        names = [str(item) for item in existing]
    else:
        names = []
    for toolset in WEB_TOOLSETS:
        if toolset not in names:
            names.append(toolset)
    agent["disabled_toolsets"] = names
    return yaml.safe_dump(data, sort_keys=False)


def with_reasoning_effort(config_yaml: str, reasoning_effort: str | None) -> str:
    """Add ``agent.reasoning_effort`` to the generated Hermes config YAML."""
    if not reasoning_effort:
        return config_yaml
    value = reasoning_effort.strip().lower()
    value = _EFFORT_ALIASES.get(value, value)
    data = yaml.safe_load(config_yaml)
    if not isinstance(data, dict):
        raise ValueError("Hermes config YAML did not parse to a mapping")
    agent = data.get("agent")
    if not isinstance(agent, dict):
        agent = {}
        data["agent"] = agent
    agent["reasoning_effort"] = value
    return yaml.safe_dump(data, sort_keys=False)


def _record_is_main_session(rec: dict) -> bool:
    """A top-level chat session: oneshot (current) or cli (legacy), not a subagent."""
    return rec.get("source") in ("oneshot", "cli") and not rec.get("parent_session_id")


def select_session_record(jsonl_text: str) -> str | None:
    """Return the one session record worth reading from a Hermes export.

    ``hermes sessions export`` writes one JSON object per session, MRU-first.
    The timeout mirror runs a bare export (the only form that includes an
    in-progress session — filtered exports go through ``list_prune_candidates``
    which requires ``ended_at IS NOT NULL``), so the file also carries any
    subagent sessions (``source: tool``) in the container. Keep the newest
    top-level oneshot (or legacy ``cli``) record; fall back to the first
    record with token totals, then to the first record.
    """
    records: list[dict] = []
    for line in jsonl_text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict):
            records.append(rec)
    if not records:
        return None
    candidates = [r for r in records if _record_is_main_session(r)]
    if not candidates:
        candidates = [r for r in records if "input_tokens" in r]
    if not candidates:
        candidates = records

    def sort_key(item: tuple[int, dict]) -> tuple[float, int]:
        idx, rec = item
        started = rec.get("started_at")
        try:
            started_f = float(started) if started is not None else 0.0
        except (TypeError, ValueError):
            started_f = 0.0
        # Newest started_at wins; ties keep file order (MRU-first → lower index).
        return (started_f, -idx)

    _, best = max(enumerate(candidates), key=sort_key)
    return json.dumps(best)


def _totals_from_record(rec: dict) -> dict | None:
    """Token totals from a Hermes v1.0.x/v1.1.x session record."""
    if not isinstance(rec, dict) or "input_tokens" not in rec:
        return None
    inp = int(rec.get("input_tokens") or 0)
    cache_read = int(rec.get("cache_read_tokens") or 0)
    cache_write = int(rec.get("cache_write_tokens") or 0)
    cost = rec.get("actual_cost_usd")
    if not isinstance(cost, (int, float)) or cost <= 0:
        cost = rec.get("estimated_cost_usd")
    return {
        "id": rec.get("id"),
        "prompt": inp + cache_read + cache_write,
        "completion": int(rec.get("output_tokens") or 0),
        "cache_read": cache_read,
        "cache_write": cache_write,
        "reasoning": int(rec.get("reasoning_tokens") or 0),
        "api_calls": int(rec.get("api_call_count") or 0),
        "cost": cost if isinstance(cost, (int, float)) and cost > 0 else None,
    }


def session_totals(jsonl_text: str) -> dict | None:
    """Token totals from a Hermes v1.0.x session export record.

    The export writes one JSON object per session; totals sit on the session
    record, not on each message (the per-message ``usage`` shape upstream's
    ATIF conversion reads is not written by v1.0.x). Hermes' ``input_tokens``
    excludes cache reads — prompt tokens are input + cache_read + cache_write,
    the same convention moca uses (``n_input_tokens`` incl. cache).
    A multi-session snapshot (timeout mirror) is narrowed to the trial's own
    oneshot session record first.
    """
    line = select_session_record(jsonl_text)
    if line is None:
        return None
    try:
        rec = json.loads(line)
    except json.JSONDecodeError:
        return None
    return _totals_from_record(rec)


_SQLITE_TOTAL_COLUMNS = (
    "id",
    "source",
    "started_at",
    "last_activity_at",
    "input_tokens",
    "output_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "reasoning_tokens",
    "api_call_count",
    "actual_cost_usd",
    "estimated_cost_usd",
    "parent_session_id",
)


def sqlite_session_totals(db_path: Path) -> dict | None:
    """Token totals from a Hermes ``state.db`` snapshot (timeout fallback).

    The run-line mirror also snapshots ``/tmp/hermes/state.db`` beside the
    JSONL export; if a cancelled trial left no parseable export, read the
    newest top-level oneshot/cli session row directly with stdlib sqlite3.
    A torn or schema-unknown snapshot returns None (never raises) — the
    caller keeps the trial's existing zero-token behaviour rather than losing
    the run.
    """
    if not db_path.exists():
        return None
    try:
        conn = sqlite3.connect(str(db_path), timeout=5)
    except sqlite3.Error:
        return None
    try:
        cols = {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}
        if not cols or "input_tokens" not in cols or "output_tokens" not in cols:
            return None
        want = [c for c in _SQLITE_TOTAL_COLUMNS if c in cols]
        if "last_activity_at" in cols and "started_at" in cols:
            order = "COALESCE(last_activity_at, started_at)"
        elif "last_activity_at" in cols:
            order = "last_activity_at"
        elif "started_at" in cols:
            order = "started_at"
        else:
            order = "rowid"
        clauses = []
        if "source" in cols:
            clauses.append("COALESCE(source, '') IN ('oneshot', 'cli')")
        if "parent_session_id" in cols:
            clauses.append("(parent_session_id IS NULL OR parent_session_id = '')")
        rows = []
        if clauses:
            rows = conn.execute(
                f"SELECT {', '.join(want)} FROM sessions "
                f"WHERE {' AND '.join(clauses)} ORDER BY {order} DESC LIMIT 1"
            ).fetchall()
        if not rows:
            rows = conn.execute(
                f"SELECT {', '.join(want)} FROM sessions ORDER BY {order} DESC LIMIT 1"
            ).fetchall()
        if not rows:
            return None
        rec = dict(zip(want, rows[0]))
    except sqlite3.Error:
        return None
    finally:
        conn.close()
    return _totals_from_record(rec)


def hermes_run_command(
    chat_command: str,
    log_path: str,
    session_path: str,
    *,
    interval_sec: int = _MIRROR_INTERVAL_SEC,
    mirror_tmp: str = _MIRROR_TMP,
    state_db: str = f"{_HERMES_HOME}/state.db",
    state_copy: str | None = None,
) -> str:
    """The shell line Harbor executes for one Hermes run.

    Two jobs beyond launching ``hermes chat``:

    * **Session mirror** — while the chat runs, a background loop exports the
      live session every ``interval_sec`` to a temp file and atomically moves
      it over ``hermes-session.jsonl`` (plus a ``state.db`` snapshot beside it
      as the fallback). Harbor cancels the agent phase on
      ``AgentTimeoutError`` before upstream's post-exit export ever runs, so
      without this mirror every Hermes timeout trial reported 0 tokens. The
      loop is killed when the chat ends; the Python wrapper's final export
      still overwrites the file with the exact final record on a clean exit.

      The export has NO ``--source`` filter on purpose: in Hermes v1.1.0
      ``--source`` routes through ``list_prune_candidates``, whose query
      requires ``ended_at IS NOT NULL`` — a filtered export sees 0 rows while
      the session is still open. The bare export includes the in-progress row
      MRU-first; ``select_session_record`` narrows it host-side before the
      ATIF conversion.
    * **Exit code across the tee pipe** — a subshell writes the chat exit code
      to a temp file (portable, no shell-dependent ``PIPESTATUS``) and the
      line exits with it, so a non-zero Hermes exit still fails the phase the
      way Harbor's ``pipefail`` did.
    """
    if state_copy is None:
        parent = session_path.rsplit("/", 1)[0] if "/" in session_path else ""
        state_copy = (parent + "/" if parent else "") + _STATE_DB_FILENAME
    q_log = shlex.quote(log_path)
    q_session = shlex.quote(session_path)
    q_tmp = shlex.quote(mirror_tmp)
    q_state_src = shlex.quote(state_db)
    q_state_dst = shlex.quote(state_copy)
    mirror = (
        "( while :; do "
        f"sleep {int(interval_sec)}; "
        f"rm -f {q_tmp}; "
        f"if hermes sessions export {q_tmp} >/dev/null 2>&1; then "
        f"[ -s {q_tmp} ] && mv -f {q_tmp} {q_session}; "
        "fi; "
        "for suffix in '' '-wal'; do "
        f"src={q_state_src}; dst={q_state_dst}; "
        '[ -f "${src}${suffix}" ] && cp -f "${src}${suffix}" "${dst}${suffix}.tmp" && '
        'mv -f "${dst}${suffix}.tmp" "${dst}${suffix}"; '
        "done; "
        "done ) 2>/dev/null & "
        "hermes_mirror_pid=$!; "
    )
    body = (
        "rm -f /tmp/hermes.exit; "
        f"( {chat_command} 2>&1; echo $? >/tmp/hermes.exit ) "
        f"| stdbuf -oL tee {q_log}; "
        "code=$(cat /tmp/hermes.exit 2>/dev/null || echo 1); "
        'kill "$hermes_mirror_pid" 2>/dev/null; '
        "exit $code"
    )
    return 'export PATH="$HOME/.local/bin:$PATH"; ' + mirror + body


class Hermes(_UpstreamHermes):
    """Hermes Agent driven through Harbor's Hermes agent, install path fixed."""

    # Upstream's Hermes adapter has no reasoning-effort knob; our subclass
    # writes agent.reasoning_effort into config.yaml, so declare the capability
    # (Harbor's parse_options refuses reasoning_effort unless advertised).
    capabilities = AgentCapabilities(
        base_url=True,
        atif=True,
        resume=True,
        skills=True,
        mcp_servers=True,
        reasoning_effort=True,
        # Hermes ships native web_search/web_extract/browser_* tools; declaring
        # it lets Harbor's shared disable_web_search option drive the config
        # write below instead of logging "no native web tools to disable".
        native_web_tools=True,
    )
    options_model = HermesOptions
    options: HermesOptions

    def _build_config_yaml(self, model: str, max_turns: int | None = None, *, connection=None) -> str:
        """Delegate to Harbor's config builder, then pin effort and web policy."""
        config_yaml = super()._build_config_yaml(model, max_turns, connection=connection)
        config_yaml = with_reasoning_effort(config_yaml, getattr(self.options, "reasoning_effort", None))
        return with_web_tools_disabled(
            config_yaml, bool(getattr(self.options, "disable_web_search", False))
        )

    @staticmethod
    @override
    def _parse_model_name_for_connection(
        model_name: str, *, skip_model_parsing: bool = False
    ) -> tuple[str | None, str]:
        """Split the bench's unknown provider prefix (``opencode-go/…``).

        Harbor's parser only splits providers LiteLLM knows, so
        ``opencode-go/deepseek-v4.1-flash`` passed the whole string as the
        model id and the gateway answered 400 "Model … isn't included in
        OpenCode Go". Hermes' custom provider at ``base_url`` wants the bare
        model id, and the run line uses ``--provider custom:runtime`` anyway.
        """
        provider, model = _UpstreamHermes._parse_model_name_for_connection(
            model_name, skip_model_parsing=skip_model_parsing
        )
        if provider is None and not skip_model_parsing and "/" in model_name:
            head, tail = model_name.split("/", 1)
            if head and tail:
                return head, tail
        return provider, model

    def to_agent_info(self) -> AgentInfo:
        """Record the configured model alias (same string as the other arms),
        not the parsed bare model id."""
        info = super().to_agent_info()
        if self.model_name:
            info = info.model_copy(update={"model_info": ModelInfo(name=self.model_name)})
        return info

    async def install(self, environment: BaseEnvironment) -> None:
        await self.ensure_system_dependencies(
            environment, ("curl", "git", "ripgrep", "xz")
        )
        branch_flag = f" --branch {self._version}" if self._version else ""
        await self.exec_as_agent(
            environment,
            command=(
                "set -euo pipefail; "
                f"export HERMES_HOME={_HERMES_HOME}; mkdir -p {_HERMES_HOME} && "
                "curl -fsSL https://raw.githubusercontent.com/NousResearch/hermes-agent/main/scripts/install.sh "
                f"| bash -s -- --skip-setup --hermes-home {_HERMES_HOME}{branch_flag} && "
                'export PATH="$HOME/.local/bin:$PATH" && '
                f'mkdir -p "{_HERMES_HOME}/sessions" "{_HERMES_HOME}/skills" "{_HERMES_HOME}/memories" && '
                "hermes --version"
            ),
        )

    def get_version_command(self) -> str | None:
        return (
            f'export PATH="$HOME/.local/bin:$PATH" HERMES_HOME={_HERMES_HOME}; hermes --version'
        )

    def populate_context_post_run(self, context: AgentContext) -> None:
        """Backfill token totals from the session record.

        Upstream's conversion only reads per-message ``usage`` fields, which
        the v1.0.x export does not carry — every trial reported 0 tokens. Let
        upstream build the ATIF trajectory, then set the metrics from the
        session totals and patch the trajectory's final_metrics with the same
        numbers (``bench_report.py steps`` reads them from there).

        A timeout leaves the run-line mirror's snapshot in
        ``hermes-session.jsonl``: a bare export can hold several sessions
        (subagents, latest tool session first), so narrow it to the trial's
        oneshot/cli record before the ATIF conversion. When the export mirror
        produced nothing usable, read the ``hermes-state.db`` snapshot the
        mirror copied beside it instead.
        """
        previous = self._reported_session_metrics
        session_path = self.logs_dir / _SESSION_FILENAME
        normalized_text: str | None = None
        if session_path.exists():
            try:
                raw_text = session_path.read_text()
            except OSError:
                raw_text = ""
            normalized_text = select_session_record(raw_text)
            non_empty = [line for line in raw_text.splitlines() if line.strip()]
            if normalized_text is not None and len(non_empty) > 1:
                try:
                    session_path.write_text(normalized_text + "\n")
                except OSError:
                    log.warning("could not narrow %s to one session record", session_path)
        super().populate_context_post_run(context)
        totals = session_totals(normalized_text) if normalized_text else None
        if totals is None or (totals["prompt"] == 0 and totals["completion"] == 0):
            fallback = sqlite_session_totals(self.logs_dir / _STATE_DB_FILENAME)
            if fallback is not None and (
                totals is None or fallback["prompt"] + fallback["completion"] > 0
            ):
                totals = fallback
        if totals is None:
            return
        prompt, completion = totals["prompt"], totals["completion"]
        native_id = totals.get("id")
        if (
            self._last_run_was_resume
            and previous is not None
            and (native_id is None or previous[0] is None or native_id == previous[0])
            and prompt >= previous[1]
            and completion >= previous[2]
        ):
            context.n_input_tokens = prompt - previous[1]
            context.n_output_tokens = completion - previous[2]
        else:
            context.n_input_tokens = prompt
            context.n_output_tokens = completion
        context.n_cache_tokens = totals["cache_read"]
        context.cost_usd = totals["cost"]
        self._reported_session_metrics = (native_id, prompt, completion)

        traj_path = self.logs_dir / "trajectory.json"
        if traj_path.exists():
            try:
                traj = json.loads(traj_path.read_text())
                metrics = traj.setdefault("final_metrics", {})
                metrics.update(
                    {
                        "total_prompt_tokens": prompt,
                        "total_completion_tokens": completion,
                        "total_cached_tokens": totals["cache_read"],
                    }
                )
                if totals["cost"] is not None:
                    metrics["total_cost_usd"] = totals["cost"]
                extra = dict(metrics.get("extra") or {})
                extra.update(
                    {
                        "cache_write_tokens": totals["cache_write"],
                        "reasoning_tokens": totals["reasoning"],
                        "api_calls": totals["api_calls"],
                    }
                )
                metrics["extra"] = extra
                traj_path.write_text(json.dumps(traj, indent=2))
            except (OSError, json.JSONDecodeError, AttributeError):
                pass

    @with_prompt_template
    async def run(
        self, instruction: str, environment: BaseEnvironment, context: AgentContext
    ) -> None:
        """Run Hermes with a live session mirror so timeouts keep token telemetry.

        Same run line as Harbor 0.25.0's built-in ``Hermes.run()``, wrapped by
        ``hermes_run_command``: a background loop refreshes the session export
        (and a ``state.db`` snapshot) while ``hermes chat`` is in flight, since
        Harbor cancels the agent phase on ``AgentTimeoutError`` before the
        post-exit export below ever runs. The final export writes to a temp
        file first so an empty result never wipes a mirror snapshot.
        """
        self._last_run_was_resume = self._resume

        if not self.model_name:
            raise ValueError("Model name must be in the format provider/model_name")
        provider, model = self._parse_model_name(self.model_name)

        access = self.model_connection
        client = _hermes_provider(provider, self._model_api_format)
        env: dict[str, str] = {
            **access.env,
            "HERMES_HOME": _HERMES_HOME,
            "TERMINAL_ENV": "local",
        }
        provider = client
        native = _NATIVE_PROVIDERS.get(provider)
        key_names = native[1] if native else ["OPENROUTER_API_KEY"]
        if access.api_key is None:
            raise ValueError(
                f"No API key found for inference provider '{provider}'; supply --api-key-name or {' or '.join(key_names)}"
            )
        hermes_provider_flag = native[0] if native else "openrouter"
        cli_model = model
        config_yaml = self._build_config_yaml(
            cli_model,
            self.options.max_turns,
            connection=access if self._model_api_format is not None else None,
        )
        if self._model_api_format is not None and access.execution_base_url is not None:
            hermes_provider_flag = "custom:runtime"

        # Pass instruction via env var (safe from shell escaping issues)
        env["HERMES_INSTRUCTION"] = instruction

        # Write config.yaml
        await self.exec_as_agent(
            environment,
            command=(
                f"mkdir -p {_HERMES_HOME} && "
                f"cat > {_HERMES_HOME}/config.yaml << 'EOF'\n{config_yaml}EOF"
            ),
            env=env,
            timeout_sec=10,
        )

        # Append MCP server config
        mcp_command = self._build_register_mcp_servers_command()
        if mcp_command:
            await self.exec_as_agent(
                environment, command=mcp_command, env=env, timeout_sec=10
            )

        # Copy skills
        skills_command = self._build_register_skills_command()
        if skills_command:
            await self.exec_as_agent(
                environment, command=skills_command, env=env, timeout_sec=10
            )

        # Build hermes CLI command with flags.
        # hermes uses argparse subcommands; "chat" is the agent loop.
        # --yolo bypasses interactive tool-approval prompts.
        cli_parts = [
            'export PATH="$HOME/.local/bin:$PATH"',
            "hermes --yolo chat",
        ]
        if self._resume:
            native_session_id = getattr(self, "_native_session_id", None)
            if native_session_id is None and self._version_was_pinned:
                raise RuntimeError(
                    "Cannot resume the pinned Hermes version because the previous "
                    "run did not export a native session ID."
                )
            cli_parts.extend(["--resume", shlex.quote(native_session_id or "latest")])
        cli_parts.extend(
            [
                '-q "$HERMES_INSTRUCTION"',
                "-Q",
                f"--model {shlex.quote(cli_model)}",
            ]
        )
        if hermes_provider_flag:
            cli_parts.append(f"--provider {shlex.quote(hermes_provider_flag)}")
        if (
            client == "anthropic"
            and access.execution_base_url
            and not self._model_api_format
        ):
            cli_parts.append(f"--base-url {shlex.quote(access.execution_base_url)}")
        if self.options.toolsets:
            cli_parts.append(f"--toolsets {shlex.quote(str(self.options.toolsets))}")

        log_path = (self.environment_logs_dir / _OUTPUT_FILENAME).as_posix()
        session_path = (self.environment_logs_dir / _SESSION_FILENAME).as_posix()
        state_copy = (self.environment_logs_dir / _STATE_DB_FILENAME).as_posix()
        run_cmd = hermes_run_command(
            f"{cli_parts[0]} && {' '.join(cli_parts[1:])}",
            log_path,
            session_path,
            state_copy=state_copy,
        )

        try:
            await self.exec_as_agent(environment, command=run_cmd, env=env)
        finally:
            try:
                export_result = await self.exec_as_agent(
                    environment,
                    command=(
                        'export PATH="$HOME/.local/bin:$PATH" && '
                        f"rm -f {shlex.quote(_FINAL_TMP)}; "
                        # hermes stores `chat -q` runs under source "oneshot" since
                        # 2026-09 (older releases: "cli"); the wrong filter writes an
                        # empty file and drops the ATIF trajectory and token counts.
                        # Either filter keeps subagent sessions (source "tool") out.
                        f"hermes sessions export {shlex.quote(_FINAL_TMP)} --source oneshot 2>/dev/null || true; "
                        f"[ -s {shlex.quote(_FINAL_TMP)} ] || hermes sessions export {shlex.quote(_FINAL_TMP)} --source cli 2>/dev/null || true; "
                        # Only replace the mirror snapshot when the final export is non-empty.
                        f"if [ -s {shlex.quote(_FINAL_TMP)} ]; then "
                        f"mv -f {shlex.quote(_FINAL_TMP)} {shlex.quote(session_path)} && "
                        f"head -n 1 {shlex.quote(session_path)}; fi"
                    ),
                    env={"HERMES_HOME": _HERMES_HOME},
                    timeout_sec=30,
                )
                native_session_id = self._extract_native_session_id(
                    export_result.stdout
                )
                if native_session_id:
                    self._native_session_id = native_session_id
            except Exception:
                pass
