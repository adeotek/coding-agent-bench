"""Harbor adapter for OpenCode v2 — https://github.com/anomalyco/opencode.

Harbor 0.24.0's built-in ``opencode`` agent targets OpenCode v1 and cannot
drive v2: the npm package was renamed (``opencode-ai`` → ``@opencode/cli``)
and the CLI surface moved (``--model`` is a ``run`` flag now — a global
``--model`` is rejected; ``--dangerously-skip-permissions`` was replaced by
``--auto``; headless runs need ``--standalone`` so ``run`` starts a private
server instead of attaching to the background service).

Web-tool policy (WEB_POLICY=disabled): Harbor 0.25.0 declares OpenCode's
``native_web_tools`` and its ``disable_web_search`` option writes
``permission: {"websearch": "deny", "webfetch": "deny"}`` into
``~/.config/opencode/opencode.json``. ``run()`` below calls the inherited
``_build_register_config_command()`` before launching the CLI, so the deny is
written on every run with no override needed.

This subclass overrides exactly ``install()`` and ``run()`` to close that
gap. Everything else is inherited from
``harbor.agents.installed.opencode.OpenCode`` and required no change —
verified against a real v2.0.30 run before the benchmark:

* the ``run --format=json`` event stream is unchanged in v2 (same
  ``step_start`` / ``tool_use`` / ``step_finish`` events; ``step_finish.part``
  still carries ``tokens``/``cost``), so trajectory conversion works as-is;
* provider/model/auth plumbing is unchanged in practice: the built-in
  ``opencode-go`` provider authenticates from the ``OPENCODE_API_KEY``
  environment variable, and the ``opencode.json`` the base class writes
  (provider ``models`` registration) is read by v2 and harmless.

Token accounting (the one deviation from upstream's metric backfill):
OpenCode v2.6.7 reports ``step_finish.part.tokens.output`` as the visible
reply only and ``tokens.reasoning`` separately, while moca, Pi and Hermes
count reasoning inside their completion totals (as the provider bills it).
``populate_context_post_run`` below therefore normalizes OpenCode's
``n_output_tokens`` to ``output + reasoning`` and records the split in the
trajectory's ``final_metrics.extra``; see ``wire_token_totals`` for the wire
invariant and the double-count guard.

Install deviations from upstream's command, both deliberate:

* package name ``@opencode/cli`` (upstream installs ``opencode-ai``), and
* an explicit ``postinstall.mjs`` invocation after ``npm i -g``: the
  platform binary is swapped in by the package's own postinstall, and
  npm ≥ 12 blocks install scripts unless they are allow-listed
  (``allowScripts``), so run it explicitly — it is idempotent.

The agent name stays ``opencode`` (same as upstream) so results remain
comparable across runs; the pinned version travels in ``kwargs.version``.
"""
from __future__ import annotations

import json
import logging
import shlex
from typing import Any

from harbor.agents.installed.base import (
    NonZeroAgentExitCodeError,
    with_prompt_template,
)
from harbor.agents.installed.node_install import nvm_node_install_snippet
from harbor.agents.installed.opencode import OpenCode as _UpstreamOpenCode
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext
from harbor.utils.trajectory_utils import format_trajectory_json

_PACKAGE = "@opencode/cli"

log = logging.getLogger(__name__)


def wire_token_totals(events: list[dict[str, Any]]) -> dict[str, int]:
    """Sum the ``step_finish`` token counters from a parsed opencode JSON stream.

    Wire invariant, verified against OpenCode v2.6.7 ``step_finish`` events::

        "tokens": {"input": 3665, "output": 105, "reasoning": 7,
                   "cache": {"read": 2560, "write": 0}}

    ``input`` is the uncached prompt delta; ``output`` counts the visible reply
    only; ``reasoning`` is reported separately and billed by the provider at
    the output rate. So billed completion = ``output + reasoning`` — the same
    convention moca, Pi and Hermes report in ``n_output_tokens`` — and prompt
    tokens = ``input + cache.read + cache.write`` (moca/Hermes include the
    cache write leg as well). ``steps`` is the number of ``step_finish`` events
    that carried a token block.
    """
    totals = {
        "steps": 0,
        "input": 0,
        "output": 0,
        "reasoning": 0,
        "cache_read": 0,
        "cache_write": 0,
    }
    for event in events:
        if not isinstance(event, dict) or event.get("type") != "step_finish":
            continue
        part = event.get("part")
        tokens = part.get("tokens") if isinstance(part, dict) else None
        if not isinstance(tokens, dict):
            continue
        cache = tokens.get("cache") if isinstance(tokens.get("cache"), dict) else {}
        totals["steps"] += 1
        totals["input"] += int(tokens.get("input") or 0)
        totals["output"] += int(tokens.get("output") or 0)
        totals["reasoning"] += int(tokens.get("reasoning") or 0)
        totals["cache_read"] += int(cache.get("read") or 0)
        totals["cache_write"] += int(cache.get("write") or 0)
    return totals


def billed_output_tokens(reported: int, wire: dict[str, int]) -> int:
    """Billed completion tokens: visible output + reasoning, never double-counted.

    ``reported`` is what upstream Harbor put in ``n_output_tokens`` (the sum of
    ``tokens.output`` on the pinned 0.25.0 adapter). If a future Harbor or
    OpenCode starts folding reasoning into the reported completion total, the
    reported figure already equals ``output + reasoning`` and adding reasoning
    again would double-count it — so leave that total alone. Any other
    unexpected shape falls back to the wire breakdown (visible + reasoning).
    """
    visible = int(wire.get("output") or 0)
    reasoning = int(wire.get("reasoning") or 0)
    if reasoning <= 0:
        return reported if reported > 0 else visible
    billed = visible + reasoning
    if reported == billed:
        return billed
    if reported and reported != visible:
        log.warning(
            "opencode output accounting changed shape (reported=%d, wire output=%d, reasoning=%d) — using the wire breakdown",
            reported, visible, reasoning,
        )
    return billed


class OpenCodeV2(_UpstreamOpenCode):
    """OpenCode v2 (``@opencode/cli``) driven through Harbor's OpenCode agent."""

    async def install(self, environment: BaseEnvironment) -> None:
        # `nodejs`/`npm` cover musl images, where nvm cannot be used;
        # `coreutils` provides the `stdbuf` that run() pipes through.
        await self.ensure_system_dependencies(
            environment, ("curl", "bash", "coreutils", "nodejs", "npm")
        )
        version_spec = f"@{self._version}" if self._version else "@latest"
        await self.exec_as_agent(
            environment,
            command=(
                "set -euo pipefail; "
                "if ldd --version 2>&1 | grep -qi musl || "
                "[ -f /etc/alpine-release ]; then "
                "node --version && npm --version; "
                f"else {nvm_node_install_snippet()}; fi && "
                f"npm i -g {_PACKAGE}{version_spec} && "
                # npm >= 12 blocks install scripts (allowScripts policy) and
                # the platform binary is swapped in by the package's own
                # postinstall — run it explicitly (idempotent).
                f'node "$(npm root -g)/{_PACKAGE}/postinstall.mjs" && '
                "opencode --version"
            ),
        )

    @with_prompt_template
    async def run(
        self,
        instruction: str,
        environment: BaseEnvironment,
        context: AgentContext,
    ) -> None:
        # Capture the rendered instruction so the trajectory can include the
        # user turn even when OpenCode's run stream omits it.
        self._instruction = instruction
        escaped_instruction = shlex.quote(instruction)

        if not self.model_name or "/" not in self.model_name:
            raise ValueError("Model name must be in the format provider/model_name")

        env = dict(self.model_connection.env)

        # Enable fake VCS for OpenCode
        env["OPENCODE_FAKE_VCS"] = "git"
        env["XDG_DATA_HOME"] = (
            self.environment_logs_dir / "opencode" / "xdg-data"
        ).as_posix()
        env["XDG_STATE_HOME"] = (
            self.environment_logs_dir / "opencode" / "xdg-state"
        ).as_posix()

        skills_command = self._build_register_skills_command()
        if skills_command:
            await self.exec_as_agent(environment, command=skills_command, env=env)

        mcp_command = self._build_register_config_command()
        if mcp_command:
            await self.exec_as_agent(environment, command=mcp_command, env=env)

        cli_flags = self.build_cli_flags()
        cli_flags_arg = (cli_flags + " ") if cli_flags else ""
        resume_flag = "--continue " if self._resume else ""

        await self.exec_as_agent(
            environment,
            # v2 command shape (verified on 2.0.30): `--model` is a run flag,
            # permissions go through `--auto` (v1's
            # `--dangerously-skip-permissions` is gone), and `--standalone`
            # starts a private server instead of the background service.
            # The --thinking flag means thinking blocks appear in the JSON.
            command=(
                "[ -f ~/.nvm/nvm.sh ] && . ~/.nvm/nvm.sh; "
                f"opencode run --standalone --format=json "
                f"{resume_flag}{cli_flags_arg}--thinking --auto "
                f"--model={self.model_name} -- {escaped_instruction} "
                f"2>&1 </dev/null | stdbuf -oL tee "
                f"{shlex.quote((self.environment_logs_dir / self._OUTPUT_FILENAME).as_posix())}"
            ),
            env=env,
        )

        if messages := self._error_messages():
            raise NonZeroAgentExitCodeError(
                "OpenCode emitted error event(s): " + "; ".join(messages[:3])
            )

    def populate_context_post_run(self, context: AgentContext) -> None:
        """Normalize OpenCode's token accounting to the bench's output contract.

        Upstream Harbor (0.25.0) writes ``n_output_tokens`` from
        ``tokens.output`` alone and stores reasoning only in per-step
        ``metrics.extra``; moca, Pi and Hermes report ``output`` inclusive of
        reasoning. Let upstream build the trajectory, then fold the wire
        reasoning tokens into ``n_output_tokens`` and the trajectory's
        ``final_metrics``, and record the split the way Pi/Hermes carry it
        (``extra.reasoning_tokens`` + the visible part). Prompt tokens are
        normalized to ``input + cache.read + cache.write`` (moca/Hermes
        convention) and a zero reported cost stays ``None`` so the report's
        standardized estimate from ``docs/model-pricing.json`` applies.
        """
        super().populate_context_post_run(context)
        wire = wire_token_totals(self._parse_stdout())
        if wire["steps"] == 0:
            return
        reported = int(context.n_output_tokens or 0)
        billed = billed_output_tokens(reported, wire)
        prompt = wire["input"] + wire["cache_read"] + wire["cache_write"]
        context.n_input_tokens = prompt
        context.n_cache_tokens = wire["cache_read"]
        context.n_output_tokens = billed
        if context.cost_usd is not None and context.cost_usd <= 0:
            context.cost_usd = None
        self._patch_trajectory_metrics(wire, prompt, billed)

    def _patch_trajectory_metrics(self, wire: dict[str, int], prompt: int, billed: int) -> None:
        """Write the normalized totals + reasoning breakdown into trajectory.json."""
        traj_path = self.logs_dir / "trajectory.json"
        if not traj_path.exists():
            return
        try:
            traj = json.loads(traj_path.read_text())
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(traj, dict):
            return
        metrics = traj.setdefault("final_metrics", {})
        if not isinstance(metrics, dict):
            return
        metrics["total_prompt_tokens"] = prompt
        metrics["total_completion_tokens"] = billed
        metrics["total_cached_tokens"] = wire["cache_read"]
        extra = dict(metrics.get("extra") or {})
        extra.update(
            {
                "reasoning_tokens": wire["reasoning"],
                "visible_output_tokens": wire["output"],
                "cache_write_tokens": wire["cache_write"],
            }
        )
        metrics["extra"] = extra
        try:
            traj_path.write_text(format_trajectory_json(traj))
        except OSError:
            log.warning("could not patch opencode trajectory final_metrics at %s", traj_path)
