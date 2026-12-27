# Decision — web-policy parity complete: moca v0.9.8 `web` toggle wired (D14, 2026-12-27)

**Status:** accepted 2026-12-27. Completes the web-policy item decided 2026-12-25 ("disable
`web` search/fetch on all arms in `core-v2` / `full-v3`") and retires the last declared parity
residual of the four-arm contract. Frozen instruments (`tb2-core-v1/v2`, `tb2-full-v1/v2`,
`authored-v1/v2`), the schema-3 baseline and all historical results stay untouched.

## Context

`WEB_POLICY=disabled` (the default for rendered jobs) turned off native web tools for OpenCode,
Hermes and Pi, but **moca v0.9.7 had no config key or CLI flag** for its built-in `web` tool
(fetch + search unconditional in `tools.Builtins()`, strict config decode). `MocaOptions` refused
Harbor's shared `disable_web_search=true` rather than faking parity, the renderer warned, and the
residual was guarded by detection (`make contamination` + the gate's contamination FAIL) —
the source of the 48 benchmark-solution fetch contaminations measured before the policy, and of
the 3 contaminated moca trials in the v0.9.5 core-v2 baseline seed (2 passing on
`torch-pipeline-parallelism`, inflating that cell to 4/6).

moca **v0.9.8** ships the switch: `"web": {"enabled": false}` in `config.jsonc`, plus `--no-web`
on root / `execute` / `acp`. Off means the tool is left out of the session registry, the search
key is never resolved and `webTool.Run` fails closed.

## Change

- `MOCA_VERSION` default pin → **v0.9.8** (renderer, adapter default, README/AGENTS/.env.example).
- `agents/moca.py`: `Moca.capabilities = AgentCapabilities(native_web_tools=True)`; the
  `disable_web_search` rejection validator is gone; `agent_config(disable_web=True)` writes
  `"web": {"enabled": false}`; `web_toggle_supported()` (`>= v0.9.8`, strict config decode)
  gates the key — a pinned release below v0.9.8 logs a warning and omits it (that old pin stays
  the declared residual, policed by `make contamination` + the gate FAIL).
- `scripts/render_config.py`: passes Harbor's shared `disable_web_search=true` to the moca arm
  under `WEB_POLICY=disabled` (as for OpenCode/Hermes) and warns only when the pinned moca
  predates v0.9.8.
- Tests: `test/moca_agent_config_test.py` (options accept the flag, config writes the key,
  version gate boundaries, capability declared), `test/bench_moca_knobs_test.py` (moca kwargs
  carry the flag; v0.9.8 pin warns nothing, v0.9.7 pin warns), `test/bench_instruments_test.py`
  (core render carries no moca residual warning).
- Docs: README web-policy paragraph + knob rows, AGENTS web-policy bullet + defaults.

## Effect

Every rendered job on the current pin runs web-disabled on **all four arms** — the parity
contract no longer has a web residual. The contamination audit and the gate's contamination FAIL
stay as the detective guard (defense in depth, not the only line). Next step: the clean k=6
core-v2 baseline re-seed on moca v0.9.8 (approved, paid) to retire the contaminated v0.9.5
schema-3 baseline.

## Out of scope

Container egress blocking for benchmark-solution domains (still not added; detection stays the
guard). Old moca pins (< v0.9.8) remain web-enabled and stay documented as the residual.

## Outcome (2026-12-27)

Seed job `cab-core-v0.9.8-core2-baseline-20261227-145443-1352817` (commit `64f8095`, 84 trials at
k=6, web toggle active): **65/84 = 77.4 %** (95 % CI 64.3–88.1), **0/84 contamination**, 1
`AgentTimeoutError`; tokens/solved 545 k (0.83× base), est. $0.0211/solved. Gate vs the v0.9.5
schema-3 baseline: WARN — Δ +4.8 pts (CI −1.2…+11.9, McNemar p=0.50), `overfull-hbox`
one-attempt anchor slip 6/6→5/6, baseline-contamination WARN. Accepted: `--update-baseline` →
`docs/moca-baseline.json` is now schema-3 on moca v0.9.8 (`contaminated_trials: 0`, k_min 6);
re-gate on itself PASS. Site rebuilt (52 run pages; history gains the v0.9.8 core-v2 row).
