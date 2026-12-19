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

This subclass overrides exactly ``install()`` and ``get_version_command()``:
it installs with ``--hermes-home /tmp/hermes`` (the data root ``run()``
already uses) and closes with ``hermes --version``. Everything else is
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

from typing import override

from harbor.agents.installed.hermes import Hermes as _UpstreamHermes
from harbor.environments.base import BaseEnvironment
from harbor.models.trial.result import AgentInfo, ModelInfo

# One data root for install, version check and run (upstream's run() already
# points HERMES_HOME here; the stock install left it at ~/.hermes instead).
_HERMES_HOME = "/tmp/hermes"


class Hermes(_UpstreamHermes):
    """Hermes Agent driven through Harbor's Hermes agent, install path fixed."""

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
