"""Harbor adapter for Pi — parity settings Harbor's Pi options do not expose.

Harbor 0.25.0 drives a real Pi 1.11.0 release through ``name: pi`` for
``version``, ``reasoning_effort`` (``--thinking``) and ``max_turns``. The
parity contract also needs Pi's built-in `grep`/`find`/`ls` tools enabled
(Pi's stock default is only `read`, `bash`, `edit`, `write`) and no optional
packages. Pi reads that from ``<agent-dir>/settings.json``; the base adapter
has no knob for it, so this subclass adds ``default_tools`` and writes the
settings file after install. Harbor's base adapter uses Pi's default agent dir
(``~/.pi/agent``) unless it enables an isolated ``PI_CODING_AGENT_DIR`` for a
custom endpoint or MCP servers; writing both locations keeps the parity
settings effective in either mode.
"""
from __future__ import annotations

import json
import shlex
from typing import override

from pydantic import Field, field_validator

from harbor.agents.installed.pi import _REMOTE_PI_CONFIG_DIR
from harbor.agents.installed.pi import Pi as _UpstreamPi
from harbor.agents.installed.pi import PiOptions as _UpstreamPiOptions
from harbor.environments.base import BaseEnvironment


# Pi's bench profile is seven file/terminal built-ins (default_tools) and no
# npm package or extension — it ships no web search/fetch or browser tool, so a
# web-disabled rollout is structurally satisfied here. Guard the whitelist so
# no web-capable tool name can slip in and quietly break the parity claim.
_WEB_TOOL_PREFIXES = ("web", "browser")


def web_capable_tools(tools: list[str]) -> list[str]:
    """Names in *tools* that look like web search/fetch or browser tools."""
    return [t for t in tools if t.lower().startswith(_WEB_TOOL_PREFIXES)]


class PiOptions(_UpstreamPiOptions):
    """Harbor Pi options plus the parity default-tool selection."""

    default_tools: list[str] | None = Field(
        default=None,
        description="Pi settings.json defaultTools list; None keeps Pi's stock defaults.",
    )

    @field_validator("default_tools")
    @classmethod
    def _reject_web_tools(cls, value: list[str] | None) -> list[str] | None:
        if value:
            bad = web_capable_tools(value)
            if bad:
                raise ValueError(
                    f"pi has no native web tools in the bench profile and default_tools "
                    f"must not enable one: {', '.join(bad)}"
                )
        return value


def settings_dict(default_tools: list[str]) -> dict:
    """The user settings file Pi loads at ``<agent-dir>/settings.json``."""
    return {"defaultTools": list(default_tools)}


def settings_command(default_tools: list[str], isolated_dir: str | None = None) -> str:
    """Shell command writing the settings file where Pi reads it.

    Harbor 0.25.0's Pi adapter leaves the agent dir at ``~/.pi/agent`` for a
    plain run but switches to an isolated ``PI_CODING_AGENT_DIR`` when it
    builds a custom endpoint or MCP config; write both so the parity tools
    are never silently dropped.
    """
    payload = json.dumps(settings_dict(default_tools), separators=(",", ":"))
    quoted = shlex.quote(payload)
    isolated = shlex.quote(isolated_dir or _REMOTE_PI_CONFIG_DIR.as_posix())
    return (
        f'mkdir -p "$HOME/.pi/agent" {isolated} && '
        f"printf '%s' {quoted} > \"$HOME/.pi/agent/settings.json\" && "
        f"printf '%s' {quoted} > {isolated}/settings.json"
    )


class Pi(_UpstreamPi):
    """Pi driven through Harbor's Pi agent, with optional defaultTools settings."""

    options_model = PiOptions
    options: PiOptions

    @override
    async def install(self, environment: BaseEnvironment) -> None:
        await super().install(environment)
        if self.options.default_tools:
            await self.exec_as_agent(
                environment,
                command=settings_command(self.options.default_tools),
            )
