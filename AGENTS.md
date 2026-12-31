# AGENTS.md — coding-agent-bench

A reproducible benchmark that runs four coding agents — **moca**, **OpenCode**, **Pi**, **Hermes Agent** — on identical [Terminal-Bench 2.0](https://www.tbench.ai/) tasks through [Harbor](https://github.com/harbor-framework/harbor), orchestrated by `make` targets. Two sized instruments drive the work: `core` (a frozen 14-cell moca release gate + History timeline) and `full` (the four-arm comparison; `all` is the 89-cell registry for screening/audits). Scores are Terminal-Bench-only — **the authored arm was dropped 2026-12-26** (see D13 below); the local Go/.NET cells under `tasks/authored/` stay as audit/regression material. Small surface: custom Harbor integrations + stdlib scripts. Python is stdlib-only; bash has no dependencies beyond docker/uv. The published artifact is the static site in `site/` (GitHub Pages), built from the job store by `scripts/build_site.py`.

## Ground truth (read before changing behavior)

- `README.md` — the user-facing walkthrough (setup, credentials, profiles, knobs, troubleshooting). Update it in the same commit as any user-visible change.
- **Harbor is external and version-pinned.** The installed package (`$(uv tool dir)/harbor/lib/python*/site-packages/harbor/`, version = `HARBOR_VERSION`) is the authoritative API reference for agent base classes, the JobConfig schema, and the CLI. Read the installed code (or `harbor run --help`, `harbor job schema`) — never guess an API from the web docs, which track `main`, not the pin.
- **Harbor is pinned to 0.25.0 and the pin is enforced.** `scripts/bench.sh run|dry-run` abort when
  the installed version differs (`HARBOR_ALLOW_VERSION_MISMATCH=1` is the deliberate override), and
  `make test` asserts that behaviour. Install with `./scripts/bench.sh setup --force`, which passes
  `--python $HARBOR_PYTHON`: a bare `uv tool install harbor` on a host with Python 3.15 resolves a
  3.15 tool env, fails to build `fastuuid`, and leaves **no harbor binary at all** — that is how
  0.25.0 landed mid-run on 2026-10-26. 0.25 also moved `ModelConnectionSpec` to
  `harbor.agents.agent_auth_resolution` and replaced `api_key_envs=` with
  `agent_provider_access=ProviderAccess(...)` + `api_key_destination_names`; `agents/moca.py`
  carries that shape.
- The agents under test are external too: pin releases (`MOCA_VERSION`, per-agent `kwargs.version`) — this repo never patches or forks an agent to make it look better.
- **moca's release line runs ahead of the last measured round.** v0.7.5–v0.9.9 are released; `MOCA_VERSION` is pinned to **v0.9.9** (latest — MIME `modalities.input` vision discovery, `context.reserveTokens` 32768 default, warm-cache amortization, live-image cap; the accepted gate baseline in `docs/moca-baseline.json` is **v0.9.9** — schema-3 core-v2 TB2 **71.4 %** (CI 54.8–86.9), 0 contaminated, k_min 6, seeded 2026-12-31 at k=6 (`cab-core-v0.9.9-core2-baseline-20261231-161553-1416038`, commit `9d53294`; the seed's gate vs the v0.9.8 baseline **FAILED** on anchor `overfull-hbox` 3/6 < 2/3 and was accepted with a documented override after the same-settings anchor diagnostic `cab-core-v0.9.9-core2-confirm-anchor-20261231-184355-1748712` scored 5/6 → combined 11/15; re-gate on itself PASS; tokens/solved 0.86×, est. $/solved 0.83× vs v0.9.8) — superseding the v0.9.8 seed (schema-3 core-v2 TB2 **77.4 %** (CI 64.3–88.1), 0 contaminated, seeded 2026-12-27 at k=6 (`cab-core-v0.9.8-core2-baseline-20261227-145443-1352817`, web toggle active; gate vs the v0.9.5 schema-3 baseline: WARN — Δ +4.8 pts, one `overfull-hbox` anchor slip, baseline-contamination WARN; re-gate on itself PASS)) — superseding the v0.9.5 seed (the core-v1 88.9 % / authored 100 % / overall 92.6 % era, retired with the authored arm by D13; its migrated schema-3 baseline read TB2 72.6 % with 3 contaminated trials); v0.9.3 was rejected by the gate on `pytorch-model-cli` 2/3 → 0/3; **v0.9.6 and v0.9.7 both FAILED their 2026-12-24 core-v1 gates** — v0.9.6: `dna-assembly` and `pytorch-model-cli` 2/3 → 0/3, TB2 80.6 %, overall 87.0 %; v0.9.7: `extract-elf` 3/3 → 1/3, TB2 86.1 %, overall 90.7 %). **v0.9.9's core-v2 gate (2026-12-31) returned WARN (0 FAIL / 1 WARN)**: `cab-core-v0.9.9-20261231-132522-1181925` (42 trials, k=3, commit `a78db7f`) read 29/42 = 69.0 %, all 6 anchors 3/3, and raised `CONFIRM_NEEDED` on signal `sanitize-git-repo` (4/6 → 0/3); the Stage-2 confirmation `cab-core-v0.9.9-core2-confirm-20261231-145135-1352465` (7 trials, 4/7) pooled that cell to 4/10 (one-sided Fisher p = 0.304 — not confirmed) → pooled score **71.9 %** vs the 77.4 % baseline (Δ −5.5 pts, CI −17.4…+7.1, McNemar p = 0.219), tokens/solved 1.09×, 0 contaminated trials; the v0.9.9 k=6 seed then superseded the v0.9.8 baseline (see the accepted-baseline bullet above). The **authored-v1 all-arm round** completed 2026-12-24 (`cab-authored-20261224-184408-94245`: 72/72 solved across moca v0.9.5, OpenCode 2.5.1, Pi 1.10.0, Hermes v1.0.7; 0 exceptions; no adaptive top-up selected), so every arm's overall score now includes its authored component. Pins were refreshed 2026-12-24 to moca v0.9.7, OpenCode 2.6.7, Pi 1.11.0 and Hermes v1.1.0; four-arm smoke `cab-smoke-20261224-205952-637773` returned reward 1.0, non-zero tokens and the expected versions for all four arms. The v0.9.2 era (2026-12-15): 0.9.2 added per-model `temperature` + `providers.<name>.defaultContextWindow` (per-provider context window). The v0.8.3 release-check round was never finished (its arm B hit the Go monthly usage limit: `cab-subset-20261121-031727-2823938`, 18/18 zero-token trials). The 2026-12-17 round concluded moca v0.9.2 at 81.3 % over 25 scoreable cells — no arm separated at k=3. The last release with a powered measurement is **v0.7.12** (2026-10-30), which raises the output ceiling on the retry after a truncated turn (`min(model limit, context.reserveTokens) × 2^attempt`, capped at the model's own limit — 16 384 by default while `deepseek-v4.1-flash` can emit 384 000) and allows up to three rescues per run, reset by any tool call, the v0.7.11 rescue having been too narrow: at k=10 on `regex-chess` the retry truncated again immediately in 8 of 10 trials. v0.7.11 (2026-10-28) was the narrower first cut — one retry at a reduced effort, no ceiling change — found by this bench's 21-cell screen (`regex-chess`, `adaptive-rejection-sampler` lost to 39k–61k-character thinking turns). The
  newest *measured* release is **v0.7.12**, and the measurement is a pre-registered k=10 on the cell it
  was built for: `regex-chess` **10/10** (`cab-subset-20261030-122349-959024`, $1.0703, 3 h 01 m) against
  **2/10** on both v0.7.10 and v0.7.11 (Fisher p = 0.0007), with truncations still occurring in 6/10 trials
  and **none** ending a run (11 rescues, 0 bound hits). The price is in the same row: 32 m and $0.107 per
  attempt against 5 m and $0.035. That supersedes the v0.7.11 reading — **18/23** on the 2026-10-28 sweep
  (`cab-subset-20261028-154055-3278028`), the same 18/23 as v0.7.10's sweep and 19/24 on 2026-10-26, one
  cell either way being this bench's own noise. The 23-cell sweep has NOT been re-run on v0.7.12, and the
  pre-registration (`archive/docs/prereg-2026-10-30-truncation.md`) is the template for how a release gets measured
  here: metrics fixed before the run, reward explicitly declared undecidable at n=10.

**Dropped — the authored arm (D13, 2026-12-26):** the authored Go/.NET arm is gone from the instrument: no `authored` profile, no authored component in any score, no authored section on the site, no authored slot in the release gate. Reason: both authored suites were saturated across all four arms (authored-v1 72/72 on the 2026-12-24 all-arm round; the seven authored-v2 cells 3/3 per arm after the screen-#2 verifier fixes) — a constant 100 % component that lifted the core-v2 headline (72.6 % → 80.8 %) and compressed every TB2 delta by N/(N+6) for zero discriminating power, while doubling the gate slot contract. What remains: the cells in `tasks/authored/` (five generic, the frozen six-cell authored-v1 list `docs/authored-v1.txt`, and the seven authored-v2 cells `docs/authored-v2.txt` — SHELVED/dropped, never frozen), all local audit/regression material via `LOCAL_TASKS` (`make local-audit`). Historical authored jobs are skipped by `build_site.py` (every local-dataset job is) and refused by `regress.py`; frozen records stay in `docs/` and are never hand-edited.

**Scoring/reliability Phase 1 (2026-12-25) + D13 (2026-12-26):** `docs/tb2-core-v2.txt` + `docs/prereg-core-v2.md` are FROZEN (14 cells = 6 anchors + 8 signals; replaces `extract-elf`, `mteb-retrieve` swapped for `torch-pipeline-parallelism`) and `core` renders that list; `scripts/regress.py` is the two-stage, **single-slot** gate (anchor immediate FAIL; signal `drop ≥ 2` at k=3 → `CONFIRM_NEEDED` exit 3 + exact `+7` command; pooled `core1+core2` Stage-2 Fisher p < 0.05 and Δ ≥ 25 pts; paired per-task token confirmation; contamination FAIL; schema-3 k=6 baseline seed; model/effort/web_policy refusals; `cab-authored-*` jobs refused). `WEB_POLICY=disabled` is the default render knob (OpenCode/Hermes native web tools off; moca v0.9.8+ gets `"web": {"enabled": false}` via `disable_web_search` — D14, 2026-12-27; Pi has none; older moca pins predate the key — residual). `docs/moca-baseline.json` is the **schema-3 core-v2 baseline (TB2-only), re-seeded 2026-12-31 at k=6 on moca v0.9.9** (`cab-core-v0.9.9-core2-baseline-20261231-161553-1416038`, commit `9d53294`): TB2 71.4 % (CI 54.8–86.9), 0 contaminated trials, 0 timeouts, k_min 6, tokens/solved 0.86× / est. $/solved 0.83× vs the v0.9.8 seed. Its gate vs the v0.9.8 baseline returned **FAIL** — anchor `overfull-hbox` 3/6 < 2/3 (baseline 5/6, 3 losses all the `test_input_file_matches` non-synonym edit) — plus two unconfirmed signal WARNs (`pytorch-model-cli` 4/6→1/6 p=0.121, `query-optimize` 3/6→1/6 p=0.273); accepted with a documented override after the same-settings anchor diagnostic `cab-core-v0.9.9-core2-confirm-anchor-20261231-184355-1748712` rescored the cell 5/6 (release combined 11/15); `--update-baseline` written, re-gate on itself PASS. The baseline therefore records `overfull-hbox` at 3/6 (50 % < the 80 % anchor bar — its future gate rule is drop-based). It supersedes the v0.9.8 seed (2026-12-27: TB2 77.4 %, CI 64.3–88.1, 0 contaminated, 1 timeout trial, k_min 6; gate vs the v0.9.5 migrated baseline: WARN — Δ +4.8 pts, `overfull-hbox` 6/6→5/6 anchor slip, baseline-contamination WARN; D14 web toggle active), which superseded the migrated v0.9.5 baseline (TB2 72.6 %, 3 contaminated moca trials — 2 passing on `torch-pipeline-parallelism`). The gate WARNs on a contaminated baseline and FAILs any contaminated candidate. The schema-1 (core-v1) and schema-2 (core-v2 + authored) baselines are refused.

The 12-task subset's **v0.7.10: 11/12** (2026-10-25, `…-014057-1313816`, and the hold-study repeat `…-100949-2263993`: 22/24 combined, identical cell pattern) is still the last subset round — it has not been re-run on v0.7.11 or v0.7.12. Every one of those rounds also moved the model or the step budget at least once, so they are baselines, not release credits. From v0.7.10 moca discovers each provider's model list at session start and validates the configured `model` against it (fail-open on discovery errors, but an unlisted id fails the session) — `make doctor` probes the same `/models` catalog for `ZEN_MODEL` and warns when the id is not listed; the hard stop is moca's own `Registry.Verify` at session start, not the preflight.

## Commands (verification ladder — cheapest first)

```bash
make help                    # list targets
make setup                   # uv tool install harbor==$HARBOR_VERSION + docker check
make test                    # harness unit tests: moca run line, report parsers, site builder, pin guard
make doctor                  # docker, harbor, adapter import, credential presence
make audit                   # oracle+nop over docs/tb2-all.txt: no tokens, batches + image cleanup
make sharded PROFILE=full SHARDS=5   # one set as 5 sequential jobs; resumable, prunes images between
make doctor ARGS=--probe     # + one live request per agent (cents; needs .env)
make site                    # rebuild site/ from results/jobs (no spend; runs after every bench.sh run)
make dry-run ARGS=smoke      # validate config + import path + kwargs + credentials — no pulls, no tokens
bash -n scripts/bench.sh && python3 -m py_compile scripts/render_config.py
PYTHONPATH=$PWD "$(uv tool dir)/harbor/bin/python" -c 'import agents.moca; print(agents.moca.Moca.name())'
make -n <target>             # show what a target would run, without running it
```

- Live steps — `probe`, `smoke`, `subset`, `core`, `full`, `release` — spend the user's API money and pull GB-sized images. Run them only when the user asks for a run; use `make dry-run` for everything else.
- Results land in `results/jobs/<job>/<trial>/`: `agent/` holds the agent logs (plus `moca-session.jsonl` for moca), and `result.json`'s `agent_result` carries tokens/cost. `make view` / `make net-view` browse them.

## Layout & contracts

- **`agents/moca.py`** — moca is not pre-integrated in Harbor (`BaseInstalledAgent`); passed as `import_path: agents.moca:Moca` (needs `PYTHONPATH` = repo root; `bench.sh` sets it). Contracts:
  - *install*: downloads `moca-<version>-linux-<arch>.tar.gz` + `checksums.txt` from the `adeotek/moca` GitHub release; sha256-verified. Keep the asset's original filename — `sha256sum -c` resolves names from *inside* the checksums file, not from the local path.
  - *run*: writes `~/.config/moca/config.jsonc` via the pure `agent_config()` — naming the model with the key as `env:OPENCODE_API_KEY` (indirection only — moca rejects literal keys; the name is also moca's own default for `opencode-go`, so the whole zen side of the bench reads one variable), `context.maxSteps` (kwarg `max_steps`, default 250, moca's own default is 40), `modelEffort` (kwarg `effort`, rendered from `ZEN_EFFORT`; `run()` drops it for pins below v0.7.11 — `effort_supported()` — because moca's strict config decode rejects a key the release predates); executes `moca --mode yolo -p <instruction>` — the mode comes from the `mode` kwarg, rendered from `MOCA_MODE` and defaulted to `yolo`, because v0.7.2 made `auto` moca's own default and the stance must be explicit in the job config (v0.4.0 replaced the `--yolo` flag with permission modes; `permission_flags()` picks the dialect from the pinned version, so v0.3.x pins still run — bisect-friendly); tees output to `$environment_logs_dir/moca.txt` and copies the session JSONL to `moca-session.jsonl` — with a **background mirror** (`run_command()`) refreshing that copy every 5 s while the run is in flight, because the final copy never executes when Harbor kills the agent phase (the 900 s timeout, a cancel) and the transcript is what carries the token/cost accounting.
  - *metrics*: `populate_context_post_run` sums `usage.{input,output,cacheRead,cacheWrite}` and `cost` from the session → `n_input_tokens` (incl. cache), `n_output_tokens`, `n_cache_tokens`, `cost_usd`. If moca's session schema changes, update this parser and re-verify `agent_result` in a smoke run.
  - *web policy*: moca v0.9.8 added the built-in `web` tool off switch — `"web": {"enabled": false}` in config.jsonc (`--no-web` also exists). `Moca` declares `capabilities.native_web_tools=True`, accepts Harbor's shared `disable_web_search=true`, and `agent_config(disable_web=True)` writes `web.enabled=false` (the renderer passes the shared option as for OpenCode/Hermes); `web_toggle_supported()` gates it on `v0.9.8+` (strict config decode), so pins below v0.9.8 warn and omit the key — that old pin remains the declared residual, guarded by `make contamination` + the gate's contamination FAIL. `test/moca_agent_config_test.py` pins it (D14, `docs/decision-2026-12-27-web-parity-complete.md`).
  - *exit 3*: `NonZeroAgentExitCodeError` = moca's step-budget wrap-up (or stuck loop) — incomplete, but score the verifier reward anyway; completed-enough work can still pass.
- **`agents/opencode_v2.py`** — OpenCode v2 needs a custom integration because Harbor 0.25.0's built-in `opencode` agent still drives v1 (installs `opencode-ai`; hardcodes `--dangerously-skip-permissions` and a global `--model`). The subclass overrides only `install()` (npm `@opencode/cli`, explicit idempotent `postinstall.mjs` run — npm ≥ 12 blocks install scripts by default), `run()` (`opencode run --standalone --format=json --thinking --auto --model=… --`), passing the version via `kwargs.version`, and `populate_context_post_run()` for **token accounting parity**: OpenCode v2.6.7's `step_finish.part.tokens` reports `output` (visible reply only) and `reasoning` separately, while moca/Pi/Hermes count reasoning inside `n_output_tokens`; the override sums the wire `step_finish` blocks (`wire_token_totals`) and sets `n_input_tokens = input + cache.read + cache.write` (moca/Hermes convention), `n_cache_tokens = cache.read`, `n_output_tokens = output + reasoning` (with a `billed_output_tokens` double-count guard if a future Harbor/OpenCode starts including reasoning upstream), patches `trajectory.json` `final_metrics` with the same totals plus `extra.{reasoning_tokens,visible_output_tokens,cache_write_tokens}`, and leaves a zero reported cost as `None` so `docs/model-pricing.json` estimates apply. Everything else — JSON-event trajectory parsing, config/skills registration, credential plumbing via `OPENCODE_API_KEY` — is inherited and was verified against a real v2.0.30 run (v2's `step_finish.token`/`cost` shape is unchanged; keep it that way or fix the inherited parser's assumptions in a subclass override). Web policy: Harbor 0.25.0 declares OpenCode's `native_web_tools` and its shared `disable_web_search` option makes the inherited `_build_register_config_command()` write `permission: {websearch: "deny", webfetch: "deny"}` into `opencode.json`; `run()` calls it before launching, so no override is needed (`test/opencode_web_policy_test.py` pins it). Token accounting is pinned by `test/opencode_accounting_test.py`; the wire invariant (output excludes reasoning) was verified against full-v3 `step_finish` JSON.
- **`agents/pi.py`** — parity subclass of Harbor's `pi` adapter. Harbor 0.25.0 drives Pi 1.11.0 with `reasoning_effort` (`--thinking`) and `max_turns` (a generated extension that also appends a budget sentence to the system prompt), but exposes no knob for Pi's built-in `grep`/`find`/`ls` tools (stock default is only `read,bash,edit,write`). `PiOptions.default_tools` writes `~/.pi/agent/settings.json` `{"defaultTools":[…]}` during install; the parity config passes the seven built-ins. No packages/extensions are installed (including no permission plugin) — Pi has no native web/browser tool, and a `PiOptions` validator refuses any `web*`/`browser*` name in `default_tools`. The agent name stays `pi`; version travels in `kwargs.version`.
- **`agents/hermes.py`** — Harbor 0.25.0's built-in `hermes` adapter cannot run a real
  release as shipped; the subclass fixes six things and inherits the rest:
  (1) `install()` runs `install.sh` with the default data root (`~/.hermes`) while `run()`
  exports `HERMES_HOME=/tmp/hermes`, and closes with `hermes version` — not a CLI subcommand
  (the CLI answers `hermes --version`; removed upstream), so setup failed with exit 2; the
  subclass installs with `--hermes-home /tmp/hermes` and checks `hermes --version`;
  (2) `_parse_model_name_for_connection()` splits the bench's `opencode-go/` alias that
  LiteLLM cannot resolve — the custom provider at `base_url` wants the bare model id (the
  gateway answered 400 to the full string), while `to_agent_info()` keeps the configured
  alias in `agent_info.model_info.name` like the other arms;
  (3) `populate_context_post_run()` reads the token totals from the session record — the
  v1.0.x–v1.1.0 export has no per-message `usage`, so upstream reported 0 tokens; `n_input_tokens`
  = input + cache_read + cache_write (moca's convention), `n_cache_tokens` = cache_read,
  and the trajectory `final_metrics` are patched to match;
  (4) `HermesOptions.reasoning_effort` declares the `reasoning_effort` capability (Harbor refuses
  the kwarg otherwise) and `_build_config_yaml` injects `agent.reasoning_effort` into
  `/tmp/hermes/config.yaml`; `max_turns` uses Harbor's existing option (`agent.max_turns`);
  (5) `capabilities.native_web_tools=True` + Harbor's shared `disable_web_search` option make
  `_build_config_yaml` inject `agent.disabled_toolsets: [web, browser]` (`with_web_tools_disabled`)
  — verified against `tools/toolsets.py`: the `web` toolset (web_search/web_extract) and `browser_*`
  tools are stripped from the `hermes-cli` bundle (41 → 35 tools);
  (6) **timeout token telemetry**: Harbor cancels the agent phase on `AgentTimeoutError` before
  upstream's post-exit `hermes sessions export` runs, so every timed-out Hermes trial used to report
  0 tokens. Our `run()` override wraps the chat command with `hermes_run_command` — a background
  mirror every 10 s running a **bare** `hermes sessions export` (a `--source` filter goes through
  `list_prune_candidates`, which requires `ended_at IS NOT NULL`, so it sees 0 rows while the session
  is open) plus a `state.db` (+ `-wal`) snapshot copied to `/logs/agent/hermes-state.db`, atomically
  `mv`-ed over `hermes-session.jsonl`, with the chat exit code preserved across the tee pipe. The
  final export writes to a temp file first so an empty result never wipes a mirror snapshot.
  `populate_context_post_run` narrows a multi-session mirror file to the trial's oneshot/cli record
  (`select_session_record`) before the ATIF conversion, and falls back to `sqlite_session_totals` on
  the state snapshot when the export produced no usable totals. `n_output_tokens` includes reasoning
  (session `output_tokens`); `n_input_tokens = input + cache_read + cache_write`. Pinned by
  `test/hermes_timeout_mirror_test.py` (mock hermes: killed run leaves a parseable record, exit code
  propagates, sqlite fallback reads the newest session).
  Inherited and verified by a real v1.1.0 smoke run: credential resolution (`base_url`,
  `model_api_key_name: OPENCODE_API_KEY` → `OPENAI_API_KEY`, `model_api_format:
  openai_chat_completions`), the run line (`hermes --yolo chat -q … -Q --provider custom:runtime`),
  session export and ATIF conversion. The agent name stays `hermes`
  (upstream's), so the site/report grouping is unchanged.
- **`scripts/render_config.py`** — single source of the effective JobConfig. Invariants: moca/OpenCode/Pi/Hermes share `ZEN_MODEL`; dataset pinned to `terminal-bench` `2.0`; profiles `smoke | subset | core | full | all | audit` (no `authored` profile since 2026-12-26 — local cells render via `LOCAL_TASKS`); custom agents via `import_path` (moca, opencode v2, pi, hermes — Pi is now the `agents/pi.py` parity subclass, no `name: pi`). **Parity contract** (approved 2026-12-21, `docs/plans/2026-12-21-agent-parity.md`, frozen in `docs/prereg-full-v2.md`): all four arms get `ZEN_EFFORT` (default `low`): moca `effort` → `modelEffort`, OpenCode `opencode_config.agent.build.{reasoningEffort,steps}`, Pi `reasoning_effort` + `max_turns` + `default_tools` (`read,bash,edit,write,grep,find,ls`), Hermes `reasoning_effort` + `max_turns`; `MOCA_MAX_STEPS` (default 250) is the shared cap where supported (moca tool-batch `maxSteps`, OpenCode iterations `steps`, Pi/Hermes model-turn caps — semantics differ, residual). No optional packages/plugins/MCP/skills; skills/MCP and native prompts/catalogs are declared residuals, never claimed as equalized. **Web policy v3** (2026-12-27): `WEB_POLICY` defaults to `disabled` — OpenCode and Hermes get Harbor's `disable_web_search` (permission denies / `agent.disabled_toolsets`), moca v0.9.8+ gets `disable_web_search` → `"web": {"enabled": false}` in config.jsonc (adapter `web_toggle_supported()`, pins < v0.9.8 warn/omit — residual), Pi has no native web tool (validator-guarded whitelist); `WEB_POLICY=default` is the recorded legacy escape hatch (`bench.sh` records it in the manifest knobs). The Hermes arm is the `agents/hermes.py` subclass of Harbor's built-in `hermes` adapter: because Harbor's Hermes adapter has no built-in `opencode-go` route it carries `base_url` (`HERMES_BASE_URL`, default `https://opencode.ai/zen/go/v1`), `model_api_key_name: OPENCODE_API_KEY` and `model_api_format: openai_chat_completions` — which makes the adapter write a custom provider profile (key injected as `OPENAI_API_KEY`, `api_mode: chat_completions`) and select `--provider custom:runtime`. `core`/`full` render frozen lists (`PROFILE_TASK_LISTS` → `docs/tb2-core-v2.txt` 14 cells = 6 anchors + 8 signals (FROZEN 2026-12-25), `docs/tb2-full-v3.txt` 28 cells = 22 full-v2 discriminators + 6 anchors (FROZEN 2026-12-27); change = new version file, never a hand edit; `docs/tb2-core-v1.txt` (12 cells), `docs/tb2-full-v1.txt` and `docs/tb2-full-v2.txt` (41 rendered → 39 scoreable) stay frozen for history/stock baseline); `all` keeps registry `terminal-bench@2.0` with no `task_names` (89). `TASK_NAMES=a,b` narrows a frozen-list profile to a subset of its own list (Stage-2 confirmation runs). `LOCAL_TASKS=<dir>` replaces the registry dataset with a local `path` (repairs, `tasks/authored/<cell>`, screens); `TASK_FILE` overrides the task list, and with a local dataset its names are validated against local `task.toml` files instead of `tb2-all.txt`. Defaults: `ZEN_MODEL=opencode-go/deepseek-v4.1-flash`, `ZEN_EFFORT=low`, `MOCA_VERSION=v0.9.9`, `MOCA_MAX_STEPS=250`, `MOCA_MODE=yolo`, `OPENCODE_VERSION=2.6.7`, `PI_VERSION=1.11.0`, `HERMES_VERSION=v1.1.0`, `HERMES_BASE_URL=https://opencode.ai/zen/go/v1`, `N_TASKS=20`, `N_CONCURRENT=2`, `N_ATTEMPTS=3` for `subset`/`core`/`full`/`all` and 1 for `smoke`/`audit` (a per-cell verdict needs ≥3 attempts; a comparison run forced to 1 prints a warning). Knobs are env vars — add README's table row when adding one; `bench.sh` records `ZEN_EFFORT` in the manifest knobs.
- **`scripts/bench.sh`** — orchestration layer: loads `.env`, assembles the `--ae` arguments, exports `PYTHONPATH`, renders, runs Harbor. `run` renders to a per-run config file (`results/effective-<profile>-<timestamp>-<pid>.json`, with the canonical `effective-<profile>.json` refreshed for inspection) and passes a matching unique `--job-name` (`cab-<profile>[-s<k>of<n>][-<JOB_LABEL>]-<timestamp>-<pid>`) — Harbor names job directories by second, so concurrent legs would otherwise collide; `dry-run`/`render` keep the canonical path. `JOB_LABEL` is the readable arm slug for single-agent comparison jobs (rendered into the manifest knobs too). After a run it regenerates the site (`scripts/build_site.py`, best-effort, never fatal, never commits). Keep `make` targets thin wrappers around it; logic belongs here.
- **`scripts/runlist.sh` + `docs/tb2-measurable.txt` / `docs/tb2-watch.txt`** — the run lists are
  **derived** from the audit job store (never hand-edited): measurable = oracle-green cells here,
  watch = the rest with their class. `render_config.py` drops watch-listed cells from non-audit
  profiles, by name and on stderr, unless `ALLOW_DEFECTIVE=1`; the `audit` profile is exempt
  because re-finding them is its job. A cell earns its way back only by its own oracle passing —
  `scripts/audit-watch.sh` re-audits the broken ones (zero tokens; host-limited ones are skipped
  by default because re-running them on the same host just reproduces the failure, `WATCH_ALL=1`
  forces it) and refreshes both lists.
- **`tasks/`** — the cells this bench owns: `repairs/` (upstream cells whose verifier was broken, fixed),
  `parked/` (a repair that could not be finished honestly), `authored/` (five older generic tasks plus the
  frozen six-cell `authored-v1` Go/.NET suite — `docs/authored-v1.txt`, `docs/prereg-authored-v1.md`,
  `docs/authored-tasks.json` — and the seven `authored-v2` cells, `docs/authored-v2.txt` /
  `docs/prereg-authored-v2.md`, SHELVED 2026-12-26). Run them with `LOCAL_TASKS=<dir>`; `render_config.py` turns that into a
  `dataset.path` instead of a registry name, keeps `task_names` filtering, accepts a single task dir as a
  one-task shorthand, and exempts the cells from the watch-list filter. **Local-only rule (D8; D11/D12
  and the authored arm were dropped by D13, 2026-12-26):** every local dataset — `repairs/`, all of
  `tasks/authored/` — is local-only audit/regression material: never mixed into a registry sweep, never
  shown on the site, never quoted as Terminal-Bench numbers, never a gate slot or a score component. A
  repair is done only when **oracle passes and nop fails** on the local copy (`make local-audit`, zero
  model tokens); the authored cells each passed `./scripts/audit-local.sh tasks/authored/<cell>` (oracle
  1.0 / nop 0.0) before commit. The
  defect, the evidence and the audit live in `docs/task-repairs.json` / `docs/authored-tasks.json`. A test
  may be strict, but it must test the task, not the reference solution's private choices, the verifier's
  own network access, or an artifact left by the agent's own smoke test.
- **`scripts/cell_stability.py`** — derives `docs/cell-stability.json` + `docs/tb2-ranking.txt` from the
  job store: per (cell, agent) k/n, Wilson interval and class (`passes`/`fails`/`flaky`/`insufficient`
  under 3 attempts), plus the cells that can actually rank agents (≥2 agents measured ≥3 times, rates
  ≥ 0.33 apart, `docs/task-side.json` cells excluded, **and jobs whose dataset is a local `path` skipped** —
  a repaired or authored cell must never enter the terminal-bench registry, even when its name also exists
  upstream; the skipped job names are recorded in `generated_from.local_jobs_skipped`), Harbor's
  `nop`/`oracle` calibration columns
  excluded, only each agent's newest release folded — a rate mixing v0.7.10–v0.7.12 answers nothing).
  Never hand-edit either file; regenerate.
- **`scripts/probe-auth.sh`** — local credential probes with scratch state dirs. Secrets travel only via inherited environment (never argv), are never printed, and each probe mirrors the container's credential flow (not its binary versions). `make doctor` also runs `scripts/model_capabilities.py` (non-fatal): reads the provider `/models` payload and reports each arm's vision capability against the pinned moca release (`MOCA_VERSION`) — moca ≥ v0.9.9 reads `image/*` MIME `modalities.input` entries as vision (`isImageModality`), while a pre-v0.9.9 pin matched only the literal `"image"` token and read `SupportsVision=false` (the mismatch that inflated moca's tokens on the four image-bearing full-v3 cells); pinned by `test/model_capabilities_test.py`.
- **`scripts/bench_report.py`** — re-derives every table in the two reports from `results/jobs/`
  (`matrix` prints `k/n rate (95% Wilson interval)` and **refuses** a job whose cells were attempted once
  — exit 2, `--allow-n1` for forensics; a letter from a single draw is how four cell-level claims in this
  repo's history got written). (`runs | summary <job> | matrix <job>… | steps <job>… | credit <job>… | export <job>… | report <job>… | compare <job>… | diff <job> <task> | json <job>…`). `steps` reads the agent transcript rather than `result.json` — moca's `moca-session.jsonl` (one record per assistant turn, own `usage`) and the other agents' ATIF `trajectory.json` (one `source: agent` step per turn) — and reports turns, tool calls, tokens/turn and proximity to the step cap; its moca token total must equal `result.json`'s `n_input_tokens` (verified: 8.54 M on `…100949-2263993`). `trial_rows()` attaches `reasoning_tokens` (from `trajectory.json` `final_metrics.extra` or the per-step `extra` sum, cached per trial), and `steps` flags legacy rows where `n_output_tokens < reasoning_tokens` (pre-fix OpenCode accounting excludes reasoning) — those output ratios are not apples-to-apples. The job store is ground truth; the report prose is not. Reading `verifier_result.reward` instead of `verifier_result.rewards.reward` yields `None` for every trial — the script exists partly to keep that mistake out of the reports.
- **`scripts/compare_arms.py` + `make arms`** — the multi-arm comparison tool (built for the 2026-12-17
  round): paired correctness / speed / token tables from `results/jobs/` — arm score = mean of
  per-cell pass rates with a task-bootstrap 95 % CI (2000 resamples, seed `20261217`); **verdict v2**
  (`full-v3`, `docs/prereg-full-v3.md`): the primary paired test is `permutation_p()` (sign-flip
  permutation on per-cell rate differences, 20,000 draws), exact McNemar on majority flips stays as
  `mcnemar_p()` (secondary diagnostic) and `hierarchical_ci()` (tasks then attempts) is a sensitivity
  check; token and median-time ratios sum(B)/sum(A) — plus four SVG charts.
  Args are `label=job` pairs; a label may **pool** jobs (`label=job1+job2`, e.g. an arm plus a top-up job
  for cells left under-measured by no-verdict failures). No-verdict trials leave the denominators;
  `AgentTimeoutError` trials stay in the denominator as 0.0 (the verifier still runs). It owns the one
  shared **`verdict()`** rule (`DELTA_EQUIVALENCE = 5 pts`; better/worse = CI excludes 0 **and** the
  paired sign-flip permutation p < 0.10, on par = CI inside ±δ, else undetermined — McNemar kept as a
  secondary diagnostic) imported by `build_site.py`, and the
  scores are **TB2-only** (the authored arm was dropped 2026-12-26; the D11 union is gone and a
  local-dataset job is refused as a benchmark arm). Arm stats
  also carry the reliability/failure-burn fields (`fresh_input_tokens`,
  `tokens_on_failed_trials`, `mixed_cells`, `consistent_cells`, `maybe_cells`, `flake_ratio`) and the
  telemetry audit (`zero_token_scored_trials`, `zero_token_timeouts` — scored trials with 0 tokens,
  `AgentTimeoutError` the common cause — and `reasoning_underreported_trials` where legacy
  `n_output_tokens < reasoning_tokens`): the tokens table has a `telemetry audit` column, the
  standardized `docs/model-pricing.json` rate-card footnote, and a `Telemetry warning` paragraph
  (also printed to stderr) so a lower-bound or non-comparable arm is never read as a saving.
  `test/compare_arms_test.py` pins the
  math in `make test`.
- **`scripts/regress.py` + `make regress`** — the moca **two-stage release gate** (thresholds fixed in
  `docs/prereg-core-v2.md`, baseline `docs/moca-baseline.json` **schema 3**, TB2-only, seeded at k ≥ 6 per
  core cell). A release is **one core slot** from the same repo commit/version/model/effort/web_policy —
  one `cab-core-*` job, or a `+`-pooled set whose union of tasks is the baseline list (e.g. base +
  Stage-2 confirmation). `cab-authored-*` jobs are refused (the authored arm was dropped 2026-12-26);
  the schema-1 and schema-2 baselines are refused with a re-seed hint. Roles come from the frozen list
  (`<task> anchor|signal`, stored in the baseline). Exit **1** on FAIL (anchor rate < 2/3 where baseline
  ≥ 80 % or a ≥ 2-attempt drop vs `floor(k × baseline rate)`; Stage-2 signal drop confirmed by one-sided
  Fisher p < 0.05 **and** ≥ 25 pts, or 0/10 where baseline ≥ 50 %; new exception class > 10 % of scored
  trials; timeout rate > baseline + 10 pts; score drop CI upper ≤ 0 with McNemar p < 0.10;
  `tokens/solved > 1.25×` **and** paired per-task median token ratio CI lower > 1.10×; p90 agent time
  > 1.5×; any contaminated candidate trial; unfinished job), **3** on CONFIRM_NEEDED (a signal cell
  drop ≥ 2 at k < 6; the gate prints the exact `TASK_NAMES=<flagged> N_ATTEMPTS=7 … bench.sh run core`
  command + pooled re-gate line), **0** on PASS/WARN (one-attempt anchor slip; confirmed-sample
  signal drop that fails Fisher; tokens/solved or median-time 1.10–1.25×, unconfirmed tokens/solved
  > 1.25×, fresh tokens/solved or est `$/solved` > 1.25×, contaminated baseline, small score dip),
  and **2** on refusals (wrong slots / authored job, baseline schema ≠ 3, model/effort/web_policy
  mismatch vs baseline or across pooled jobs, task-list sha/tasks mismatch, different repo commits,
  missing baseline, or a `--update-baseline` seed whose core cells are < k=6 / whose annotated core-list
  roles do not match the job). `--update-baseline` is explicit (seed/accept a release, same PR as the
  entry), `--json` for scripts; the baseline stores the TB2 score, cells, roles, medians,
  fresh/est-cost diagnostics, timeout/contamination counts; `test/regress_test.py` pins every threshold
  and refusal.
- **`scripts/topup_cells.py`** — adaptive second leg of a `full` round: reads one or
  more finished base jobs (unfinished exits 2; pass all pooled shards/arms so every arm's rate is
  read from the pool), selects scoreable cells where some arm is mixed (0 < rate < 1), two arms sit
  on opposite sides of 0.5, or a trial had no verdict (task-side cells excluded); `--max-cells N`
  (full-v3 priority budget) caps the list — no-verdict cells are always kept, the rest ranked by
  spread + Σ p(1−p). Writes
  `results/topup-<job>.txt` (or `--out`) and prints the per-arm run command (`N_ATTEMPTS=target_k−base_k`,
  e.g. 7; `--shards N` prints `sharded_run.sh` for a list too large for one job) plus the pooled
  compare token (`arm=<base jobs>+<topup>`). Profile is detected from the job names (`full` only —
  authored/screen jobs are refused); refuses others or a mixed profile.
- **`scripts/screen_cells.py`** — derives screen candidates from one or more screen jobs:
  `--label=<arm>=<job>` (repeatable, `+` pools), markdown table with category (`docs/tb2-meta.json`),
  per-arm rates, spread, in-27 flag and candidate flag = (some rate inside `--band`, default 0.2–0.8, OR
  spread ≥ 1/3) and never a watch-list (`docs/tb2-watch.txt`) or task-side (`docs/task-side.json`) cell.
  Screen command is `TASK_FILE=docs/tb2-screen-candidates.txt AGENTS=moca,opencode ./scripts/sharded_run.sh
  `subset 4` — run 2026-12-20 (moca v0.9.5 + opencode 2.5.1, 306 trials, run rc=0); `docs/screen-2026-12-20.md` records 14 candidates ≥ 8 gate → `docs/tb2-full-v2.txt` frozen (41 rendered / 39 scoreable) and `docs/prereg-full-v2.md` holds the frozen task list and parity arm configuration; the base round completed 2026-12-22 (16 jobs, 492 trials, all base-round verdicts undetermined) and the adaptive top-up ran 2026-12-22/24 on the 22 selected cells in `docs/topup-full-v2.txt` (16 jobs, 616 trials, 2 Pi no-verdict, driver rc=0) — final pooled full-v2 outcome (22 cells at k=10, 17 at k=3): all six pairwise correctness verdicts undetermined (moca 76.2 %, OpenCode 81.0 %, Pi 75.0 %, Hermes 74.6 %; write-up `docs/bench-2026-12-22-full-v2.md`). Screen jobs
- **Dated rounds (`docs/bench-2026-*.md` + `docs/prereg-2026-*.md`)** — a round wider than the fixed
  comparison (a new knob, a new model) gets its own pre-registered document and its own dated write-up,
  regenerated from the job store — the 2026-12-17 five-arm round write-up in `docs/` (27 cells; its
  ollama arm is archived and outside the site) and
  `docs/bench-2026-12-22-full-v2.md` (the four-arm parity link on 41 rendered / 39 scoreable cells,
  base leg + adaptive top-up complete; final pooled outcome 2026-12-24) and
  `docs/bench-2026-12-29-full-v3.md` (the full-v3 four-arm round on 28 cells — interleaved base
  leg 336 trials + priority top-up on 12 cells 336 trials, 672 raw trials, 0 contaminated; final
  pooled moca 64.4 %, OpenCode 68.5 %, Pi 63.7 %, Hermes 63.8 %, all six pairwise correctness
  verdicts undetermined; 11 no-verdict trials — 9 Pi npm-registry install failures + 2 verifier
  timeouts). The earlier round's SVGs are in `archive/docs/charts/`.
- **`docs/tb2-subset-24.txt`** — the comparison set for post-screening rounds: the fixed 12 (byte-identical
  prefix, so `grep -v '^#' … | head -12` reproduces the old set) plus 12 cells chosen from the screening
  sweep because moca fails them or only passes them by grinding. Expected moca score ~18–20/24; the
  12-task set is saturated and cannot show a release improving anything.
- **`scripts/build_site.py` + `site/` + `.github/workflows/pages.yml`** — the report artifact. `make site`
  (and every `bench.sh run`) rewrites `site/` from `results/jobs/`: five index pages — `index.html`
  (summary: latest release of each agent; arm table with the TB2-only score; **bench score** = 100
  points divided into correctness 50 (50 × score) + speed 25 (25 × fastest median ÷ arm
  median) + token efficiency 25 (25 × leanest tokens/solved ÷ arm tokens/solved) with a stacked chart and a
  per-category correctness split from `docs/tb2-meta.json`; verdict chips from the shared `verdict()` rule;
  pairwise-vs-baseline table; solve-rate/tokens charts),
  `overall.html` (all comparison runs pooled per agent, same tables/scoring),
  `history.html` (moca **release timeline, instrument-aware**: one chart + one table per core
  instrument (`core-v2`, `core-v1`, …; one row per version — score + CI, tokens/solved,
  median/p90, run link), `core-v1`/`core-v2` never pooled, `-confirm` subset jobs skipped),
  `runs.html` and `runs/<job>.html`
  (per-run summary, per-task table, charts; notes for core and smoke kinds). Job kinds come from the
  job-name profile: `comparison` (`subset`/`full`), `core`, `smoke`, `other`; `core` never appears as a
  comparison arm on the summary, only on the release timeline and run pages. Scores are **TB2-only** —
  the authored arm was dropped 2026-12-26: no authored section, no components column, no authored run
  pages (a local-dataset job is never shown). Rules the builder enforces:
  task-side cells excluded; no-verdict trials leave the denominator; ollama-model jobs, every
  local-dataset job, and oracle/nop audits are never shown; Hermes is named as "not yet measured" until
  its first comparison run; output is deterministic (no wall-clock stamp). `site/` is
  committed and deployed to GitHub Pages on push to `main`; never hand-edit it. Site v2 (`full-v3`): when the
  baseline correctness verdict is `undetermined` the 100-point composite is greyed with a
  `correctness undetermined` badge and a correctness-verdict column + secondary-axis chips carry the
  reading; a reliability strip (no-verdict, exceptions, mixed cells, contaminated trials,
  **missing telemetry** — zero-token timeout/scored trials and legacy `output < reasoning` rows, with a
  `Telemetry:` note beside the strip and on `runs/<job>.html`) sits beside
  the score table; pairwise table prints perm p primary with McNemar secondary and the hierarchical CI.
  `test/build_site_test.py`
  pins the TB2-only rule (one attempt flip moves the score by 1/(3·N); a local job never enters a page
  or score), the greyed-composite + reliability strip + telemetry notice, History rows and the verdict chips.
- **Frozen instruments & records (`docs/`)** — `docs/tb2-core-v1.txt` (12 cells: 5 anchors + 7 signal,
  frozen 2026-12-19 — history), `docs/tb2-core-v2.txt` (FROZEN 2026-12-25: 14 cells = 6 anchors
  [fix-git, mailman, overfull-hbox, multi-source-data-merger, password-recovery, custom-memory-heap-crash]
  + 8 signals; roles parsed and frozen by `regress.py`; replaces extract-elf, `mteb-retrieve` swapped
  for `torch-pipeline-parallelism`), `docs/tb2-full-v1.txt`
  (byte-identical to the 27-cell comparison set; stock baseline), `docs/tb2-full-v2.txt` (full-v1 + 14
  screened candidates, 41 rendered → 39 scoreable, frozen history), `docs/tb2-full-v3.txt` (28
  cells = 22 full-v2 discriminators + 6 anchors, FROZEN 2026-12-27), `docs/authored-v1.txt` (6 Go/.NET cells, frozen
  2026-12-19, history), `docs/authored-v2.txt` (SHELVED 2026-12-26: 6 v1 anchors + 7 hardened cells,
  never frozen), `docs/prereg-core-v1.md` / `docs/prereg-core-v2.md` / `docs/prereg-full-v1.md` / `docs/prereg-full-v2.md` / `docs/prereg-full-v3.md` / `docs/prereg-authored-v1.md` / `docs/prereg-authored-v2.md`
  (frozen before first paid trials; the composite arrangement, top-up rule, δ=5 pts and gate thresholds
  live there; full-v2's parity arm configuration was frozen 2026-12-21 and the plan is
  `docs/plans/2026-12-21-agent-parity.md`), `docs/screen-2026-12-20.md` (the generated screen report),
  `docs/authored-tasks.json` (provenance: failure class only, no repository/package names; audit
  job ids, oracle/nop rewards, base-image digest; lists marked authored-v2 SHELVED), `docs/moca-baseline.json`
  (the accepted moca release baseline for `regress.py`, seeded only with `--update-baseline` on acceptance;
  **schema 3, TB2-only**, migrated 2026-12-26 from the schema-2 seed's k=6 core job on moca v0.9.5 —
  TB2 72.6 %, 3 contaminated moca trials recorded),
  `docs/tb2-screen-candidates.txt` (51 measurable cells outside the 27 set; screen input),
  `docs/decision-2026-12-26-drop-authored-arm.md` (D13: authored arm dropped) and
  `docs/decision-2026-12-27-web-parity-complete.md` (D14: moca v0.9.8 `web.enabled` switch wired
  — web parity complete). Change a list
  = new version file, never a hand edit.
- **`archive/`** — superseded docs, scripts and notes (`archive/README.md`): the Claude Code-era
  tracking reports (`archive/docs/moca-bench-report.md`, `agents-bench-report.md`), the 2026-10/11
  round write-ups and pre-registrations, the screen lists, `determinism.md`, `task-defects.md`,
  `host-limits.json` and the one-off probes (`archive/scripts/`). Keep it out of current references —
  it is history, not tooling. Archived jobs live in the gitignored `results/archive/jobs/`;
  `bench_report.py load_job` falls back there so `make runlist`/`audit` still resolve them.
- **`scripts/audit.sh` + `render_config.py audit` profile** — Harbor's `oracle` (must pass) and
  `nop` (must fail) over `docs/tb2-all.txt`. `audit.sh` batches the run and `docker rmi`s each
  batch's images except the 24-task comparison set's, because 89 images do not fit in this
  host's free space. `bench_report.py audit` classifies: healthy / broken-task (oracle fails) /
  vacuous (nop passes) / both-broken / no-verdict / unknown. **`no-verdict` is never folded into
  a side** — an infrastructure failure is not a task-quality verdict. A task-side entry in
  `docs/task-side.json` should cite an audit row or a transcript.
- **Sharding (`SHARD=k/n`, `scripts/sharded_run.sh`)** — a job may be one slice of a set,
  because 89 images ≈ 145 GB uncompressed and Harbor holds every image for a job's
  lifetime. Contracts: the slice is a contiguous ceil-sized block (disjoint, ordered,
  union = parent list); the manifest records `shard.parent_task_list_sha256`, and
  `comparable()` compares *that* rather than the slice's own fingerprint; a stitched
  `report`/`compare` prints its coverage (`71/89, 18 uncovered`) and warns when shards
  come from different parents. **A partial set must never read as a whole one.** `SHARD`
  requires an explicit list — slicing `n_tasks` would guess what Harbor picks.
  `INTERLEAVE_ARMS=1` (full-v3) runs each shard across every arm before the next shard,
  rotating the arm order per shard (`AGENTS` list, default four arms; each arm job gets
  `JOB_LABEL=<label>-<arm>`) and pruning between jobs — removes the multi-day arm-order
  confound; without it a shard is one job for the whole `AGENTS` set. Pinned in
  `test/bench_shards_test.py`.
- **`scripts/manifest.py`** — `bench.sh run` calls `start` before launching Harbor and `finish`
  after it, so every job directory carries `manifest.json`: harbor version + interpreter, repo
  commit/branch/dirty, dataset + task-list fingerprint, agents with model ids and versions, the
  knob values set in the launching shell, trial counts read back from `result.json`, and image
  digests (best-effort — pruned images are `null`, never an error). `compare` calls
  `comparable()` and **warns** when two jobs differ in toolchain, knobs or task list, and when a
  job predates manifests. Jobs from before 2026-10-26 have no manifest; the warning is the
  honest record of that.
- **`docs/task-notes.json`** — cells with a non-defect note (ambiguous prompt, known noise); a
  curation aid for the next frozen list, never scored from — only `docs/task-side.json` excludes a
  cell from scores.
- **`docs/task-side.json`** — the registry of cells with a *demonstrated* verifier defect (not
  "hard", not "flaky"). `report`/`export` exclude them from scores and print them under
  "Excluded", because the history must stay comparable; `--include-task-side` puts them back.
  Adding an entry requires reading the verifier **and** the transcripts, and citing both in the
  `evidence` field.
- **Partial credit** — `credit` parses `verifier/ctrf.json` (`results.summary`, `results.tests`)
  and scores passed/total excluding `skipped`. Secondary metric only: a task is solved or not,
  and it resolves ~3.4× finer than binary on this set (82 tests vs 24 cells).
- **`Makefile`** — thin wrappers; each target documented with a `## ` comment (that feeds `make help`).
  `make local-audit` runs the oracle/nop audit of `tasks/` through `scripts/audit-local.sh` (zero tokens);
  `make release` runs the core-v2 release-gate job; `make regress ARGS="<core-job>"` invokes
  `scripts/regress.py` (no `authored` target since 2026-12-26).
- **`results/`** — gitignored output; `results/jobs` holds the current round only. `results/archive/`
  holds the old rounds, slimmed: audit jobs and repair/authored local audits in full, the
  `configure-git-webserver` trials cited by `docs/task-repairs.json` in full, every other old job as
  `result.json` + `verifier/ctrf.json` only (the big agent transcripts and DBs were deleted; the
  ollama arms and old smokes dropped). `results/audit/` is the active audit marker store
  (`make runlist` reads it; `scripts/audit.sh` resumes against it and resolves job dirs in `results/jobs`
  then `results/archive/jobs`). Treat transcripts and logs as potentially sensitive; never commit.

## Credentials (how each agent receives its key)

| Agent | In-container variable | Delivery |
|---|---|---|
| moca | `OPENCODE_API_KEY` (config references it via `env:`; also moca's own default for `opencode-go`) | `.env` → `--ae` (by `bench.sh`) |
| OpenCode, Pi | `OPENCODE_API_KEY` | `.env` → `--ae` (by `bench.sh`) |
| Hermes | `OPENAI_API_KEY` inside the container (custom provider profile `key_env`) | Harbor resolves `model_api_key_name: OPENCODE_API_KEY` from the process env and injects it as `OPENAI_API_KEY` |

Harbor's provider registry does not know the `opencode-go` provider, which is exactly why `bench.sh` passes the keys explicitly with `--ae`. Stored job configs mask env values (`oc_s****ifJ`) but keep a prefix/suffix — review `results/jobs/<job>/` before `harbor upload`.

## Editing rules

- **`main` is PR-only.** Never commit or push to `main` directly — cut a branch, push it, open a pull request (GitHub does not enforce this on this repo; the rule is a convention, so it has to be remembered). Don't merge the PR without the user's explicit approval.
- Keep the comparison fair, or make the change visible: same model for all four agents, same task set, same Docker sandbox, permissive modes everywhere (`moca --mode yolo`, OpenCode `--auto`, Hermes `--yolo`). Any changed pin or knob goes in the commit message and README.
- Non-interactive shells: pass `-y` to `harbor run` — a confirmation prompt otherwise hangs the job.
- Ports: `harbor view` `--port` takes a single port or a range (default `8080-8089`, first free wins); a single occupied port fails with "No available port found". `make net-view` binds `0.0.0.0` — **the viewer is unauthenticated** and has state-changing endpoints gated only by browser-origin checks: keep it LAN-only, open the firewall deliberately.
- Docker disk: Terminal-Bench images are GB-sized pulls; `make doctor` reports free space, `make prune` reclaims.
- Version drift: OpenCode/Pi/Hermes install their latest by default; pin with `"kwargs": {"version": "<v>"}` in `render_config.py` when a comparison must be reproducible (Hermes' version is a `NousResearch/hermes-agent` tag, installed via `--branch`).
- This repo is public: no personal hostnames, IPs, or infra paths in tracked files; no secrets ever (`.env` is gitignored — scan before pushing if in doubt).
