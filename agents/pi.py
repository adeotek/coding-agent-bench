"""Harbor adapter for Pi — parity settings Harbor's Pi options do not expose.

Harbor 0.25.0 drives a real Pi 1.10.0 release through ``name: pi`` for
``version``, ``reasoning_effort`` (``--thinking``) and ``max_turns``. The
parity contract also needs Pi's built-in `grep`/`find`/`ls` tools enabled
(Pi's stock default is only `read`, `bash`, `edit`, `write`) and no optional
packages. Pi reads that from ``<agent-dir>/settings.json``; the base adapter
has no knob for it, so this subclass adds ``default_tools`` and writes the
user settings file after install. With no custom base URL / MCP servers,
``run()`` uses Pi's default agent dir (``~/.pi/agent``), so the file applies;
this is the configuration the bench uses. If an isolated
``PI_CODING_AGENT_DIR`` is ever set by the base adapter, this settings file
would not be read — fail loudly rather than silently losing parity.
"""
from __future__ import annotations

import json
import shlex
from typing import override

from pydantic import Field

from harbor.agents.installed.pi import Pi as _UpstreamPi
from harbor.agents.installed.pi import PiOptions as _UpstreamPiOptions
from harbor.environments.base import BaseEnvironment


class PiOptions(_UpstreamPiOptions):
    """Harbor Pi options plus the parity default-tool selection."""

    default_tools: list[str] | None = Field(
        default=None,
        description="Pi settings.json defaultTools list; None keeps Pi's stock defaults.",
    )


def settings_dict(default_tools: list[str]) -> dict:
    """The user settings file Pi loads at ``<agent-dir>/settings.json``."""
    return {"defaultTools": list(default_tools)}


def settings_command(default_tools: list[str]) -> str:
    """Shell command writing the settings file in the agent's home dir."""
    payload = json.dumps(settings_dict(default_tools), separators=(",", ":"))
    return (
        'mkdir -p "$HOME/.pi/agent" && '
        f"printf '%s' {shlex.quote(payload)} > \"$HOME/.pi/agent/settings.json\""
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
