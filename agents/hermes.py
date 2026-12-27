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
from typing import override

import yaml
from pydantic import Field

from harbor.agents.capabilities import AgentCapabilities
from harbor.agents.installed.hermes import Hermes as _UpstreamHermes
from harbor.agents.installed.hermes import HermesOptions as _UpstreamHermesOptions
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext
from harbor.models.trial.result import AgentInfo, ModelInfo

# One data root for install, version check and run (upstream's run() already
# points HERMES_HOME here; the stock install left it at ~/.hermes instead).
_HERMES_HOME = "/tmp/hermes"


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


def session_totals(jsonl_text: str) -> dict | None:
    """Token totals from a Hermes v1.0.x session export record.

    The export writes one JSON object per session; totals sit on the session
    record, not on each message (the per-message ``usage`` shape upstream's
    ATIF conversion reads is not written by v1.0.x). Hermes' ``input_tokens``
    excludes cache reads — prompt tokens are input + cache_read + cache_write,
    the same convention moca uses (``n_input_tokens`` incl. cache).
    """
    for line in jsonl_text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(rec, dict) or "input_tokens" not in rec:
            continue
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
    return None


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
        """
        previous = self._reported_session_metrics
        super().populate_context_post_run(context)
        session_path = self.logs_dir / "hermes-session.jsonl"
        if not session_path.exists():
            return
        try:
            totals = session_totals(session_path.read_text())
        except OSError:
            return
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
