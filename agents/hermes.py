"""Harbor adapter for Hermes Agent — https://github.com/NousResearch/hermes-agent.

Harbor 0.25.0 ships a built-in ``hermes`` agent that installs the pinned
release with upstream's ``install.sh --skip-setup --branch <tag>`` and drives
it with ``hermes --yolo chat -q ... -Q --model ... --provider custom:runtime``.

One line of the upstream install command is stale against every real release:
it ends with ``hermes version``, which is not a CLI subcommand — the CLI
answers ``hermes --version`` (``version`` exists only as the in-session slash
command). The installer itself succeeds, then the trailing check exits 2, so
every trial fails during setup before the agent runs.

This subclass overrides exactly ``install()`` (same commands, ``hermes
--version``) and ``get_version_command()`` (same). Everything else is
inherited from ``harbor.agents.installed.hermes.Hermes`` and required no
change — verified against a real v1.0.7 smoke run:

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

from harbor.agents.installed.hermes import Hermes as _UpstreamHermes
from harbor.environments.base import BaseEnvironment


class Hermes(_UpstreamHermes):
    """Hermes Agent driven through Harbor's Hermes agent, install line fixed."""

    async def install(self, environment: BaseEnvironment) -> None:
        # Same steps as Harbor 0.25.0's Hermes.install(), with the closing
        # version check spelled as `hermes --version` (the CLI flag that
        # exists on the pinned release; `hermes version` is not a command).
        await self.ensure_system_dependencies(
            environment, ("curl", "git", "ripgrep", "xz")
        )
        branch_flag = f" --branch {self._version}" if self._version else ""
        await self.exec_as_agent(
            environment,
            command=(
                "set -euo pipefail; "
                f"curl -fsSL https://raw.githubusercontent.com/NousResearch/hermes-agent/main/scripts/install.sh | bash -s -- --skip-setup{branch_flag} && "
                'export PATH="$HOME/.local/bin:$PATH" && '
                'export HERMES_HOME="${HERMES_HOME:-/tmp/hermes}" && '
                'mkdir -p "$HERMES_HOME" "$HERMES_HOME/sessions" "$HERMES_HOME/skills" "$HERMES_HOME/memories" && '
                "hermes --version"
            ),
        )

    def get_version_command(self) -> str | None:
        return 'export PATH="$HOME/.local/bin:$PATH"; hermes --version'
