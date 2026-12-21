# Plan — agent parity contract for the full-v2 comparison (2026-12-21)

Status: **approved** (user chose the recommended options: no extra skills, web/MCP outside
the parity claim, shared effort + 250 cap where supported). Task list is frozen in
`docs/tb2-full-v2.txt`; the configuration is pre-registered in `docs/prereg-full-v2.md`.
No paid trial has run.

## Goal

Make the four arms (`moca` baseline, OpenCode, Pi, Hermes Agent) run the full-v2 comparison
under one explicit contract, so a result is not a contest of defaults: same model, same
reasoning effort, same permissive mode, every configurable step/turn cap pinned to 250,
all built-in code tools exposed, no optional packages/plugins/MCP/codemode/skills provisioned.
Everything that is native product behaviour and cannot be equalized without rewriting agents
is listed as a residual, never silently counted as parity. Stock `full-v1` results stay as the
frozen out-of-the-box baseline; they are not replaced.

## Contract (implemented in `scripts/render_config.py`)

| axis | all four arms |
|---|---|
| model | `ZEN_MODEL` default `opencode-go/deepseek-v4.1-flash` |
| reasoning effort | `ZEN_EFFORT` default `low`: moca `modelEffort`, OpenCode `agent.build.reasoningEffort`, Pi `--thinking`, Hermes `agent.reasoning_effort` |
| permissions | full access, no prompts: moca `--mode yolo`, OpenCode `--auto`, Pi OS permissions (no approval extension), Hermes `--yolo` |
| step / turn cap | `MOCA_MAX_STEPS` default `250` for every arm that exposes one: moca `context.maxSteps`, OpenCode `agent.build.steps`, Pi `max_turns`, Hermes `agent.max_turns` |
| built-in code tools | moca 8 frozen (incl. `web`/lazy `mcp`); OpenCode defaults observed; Pi `defaultTools` = `read,bash,edit,write,grep,find,ls`; Hermes defaults observed |
| provisioned add-ons | none: no packages/plugins/extensions, no MCP servers, no skills/AGENTS pack; codemode off everywhere |
| skills / web / MCP | **outside the parity claim** (native catalogs/extras are residual) |

Exact mechanism per arm:

- moca: `agents/moca.py` `agent_config()` writes `modelEffort` when `effort` is set; `MocaOptions.effort`.
- OpenCode: `agents/opencode_v2.py` inherits `opencode_config`; renderer passes
  `{"agent":{"build":{"reasoningEffort":"low","steps":250}}}` (deep-merged into `opencode.json`).
- Pi: new `agents/pi.py` subclass of Harbor's Pi adapter; `PiOptions.default_tools`; install writes
  `~/.pi/agent/settings.json` `{"defaultTools":[...]}`; Harbor's `reasoning_effort`/`max_turns`
  drive `--thinking low` and its max-turns extension.
- Hermes: `agents/hermes.py` extends `HermesOptions` with `reasoning_effort`, declares the
  `reasoning_effort` capability, and overrides `_build_config_yaml` to add
  `agent.reasoning_effort`; `max_turns` is Harbor's existing option.

## Declared residuals (not equalized; must be listed with results)

- System prompts differ (moca's working-style prompt, OpenCode/Pi minimal prompts, Hermes prompt
  with its runtime block); prompt/loop/compaction implementations are the products.
- Native skill catalogs: moca ships 6 built-in skills + seeds `rtk`/`graphify` when their CLIs
  exist; Hermes lists its bundled skill catalog; OpenCode and Pi get none provisioned.
- `web`/`mcp`: moca has built-in `web` + lazy `mcp`; OpenCode/Hermes have native web tools; Pi
  has no built-in web and no MCP server is configured on any arm.
- Cap units differ: moca counts tool-batch steps, OpenCode counts agentic iterations and
  forces a text-only response at the cap, Pi counts completed model turns via a generated
  extension that also appends a budget sentence to the system prompt, Hermes caps tool-calling
  iterations. All configurable caps are set to 250, but they are not semantically identical.
- Native extras differ (e.g. Hermes memory/delegation, OpenCode subagent/LSP paths); nothing
  optional is added. `@gotgenes/pi-permission-system` is **not** installed (permissions are
  normalized by permissive execution, not by a Pi plugin).

## Verification

- `test/bench_moca_knobs_test.py` pins the rendered kwargs for all four arms and knob propagation.
- `test/moca_agent_config_test.py` pins `modelEffort`; `test/pi_adapter_test.py` pins Pi settings;
  `test/hermes_adapter_test.py` pins `agent.reasoning_effort` injection.
- `make test` (whole suite) and `make dry-run ARGS=full` — dry-run validates Harbor options,
  import paths and credentials without pulling or spending (492 trials = 41 cells × 3 × 4).
- Runtime audit remains mandatory before a paid run: inspect each arm's effective tool list,
  effort, cap and skills surface in a first trial; no paid full-v2 run without explicit approval.

## Out of scope

- No retries of stock `full-v1` jobs and no edits to frozen `full-v1` results.
- No changes to the task lists after this freeze (new version file only).
- No paid full-v2 launch; that needs a separate spend approval.
