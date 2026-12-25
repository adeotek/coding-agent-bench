#!/usr/bin/env python3
"""Render the effective Harbor JobConfig for a benchmark profile.

Profiles
--------
smoke   the hello-world task, all agents (pipeline + auth check)
subset  terminal-bench@2.0, first N_TASKS tasks (legacy comparison)
core    the frozen core-v2 list — docs/tb2-core-v2.txt (14 cells × 3 attempts)
full    the frozen full-v2 list — docs/tb2-full-v2.txt (41 rendered cells × 3 attempts)
all     terminal-bench@2.0, all 89 tasks (screening / audits)
authored  the frozen authored-v1 Go/.NET suite — tasks/authored, docs/authored-v1.txt
          (6 cells × 3 attempts, local-only: never terminal-bench numbers)
audit   Harbor's oracle/nop pair over TASK_FILE

Web policy: WEB_POLICY=disabled (the default) turns off the arms' native web
search/fetch tools where the agent exposes a switch — OpenCode and Hermes get
Harbor's shared `disable_web_search` option, Pi has no native web tool at all;
moca v0.9.7 has no config/CLI switch (its `web` tool is unconditional), so it
stays a declared residual guarded by `make contamination` + the regress gate.
WEB_POLICY=default leaves the arms untouched (for reproducing legacy runs).
`TASK_NAMES=a,b` narrows a frozen list profile to a subset (Stage-2 confirmation
runs); every requested name must be in the profile's own list.

Configuration is read from environment variables with defaults (see
.env.example); results/effective-<profile>.json is written and its path is
printed to stdout. Diagnostics go to stderr so callers can capture the path.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# The shared reasoning-effort vocabulary of the parity contract (moca's
# modelEffort list; Pi's --thinking takes the same seven). Hermes has no
# `off` — its adapter translates it — and OpenCode passes the value through.
ZEN_EFFORTS = ("off", "minimal", "low", "medium", "high", "xhigh", "max")
WEB_POLICIES = ("disabled", "default")


def env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def env_int(name: str, default: int) -> int:
    raw = env(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        sys.exit(f"render_config: {name}={raw!r} is not an integer")


def agents(profile: str) -> list[dict]:
    # The audit profile is Harbor's own oracle/nop pair: no model, no key, no tokens.
    # oracle must solve every task as specified; nop must fail every verifier.
    if profile == "audit":
        return [{"name": "oracle"}, {"name": "nop"}]
    zen = env("ZEN_MODEL", "opencode-go/deepseek-v4.1-flash")
    # Parity contract (docs/prereg-full-v2.md): all four arms share the model,
    # reasoning effort and the 250 step/turn cap where their adapter exposes
    # one; no optional packages/plugins/MCP/skills are provisioned.
    zen_effort = env("ZEN_EFFORT", "low").strip().lower()
    if zen_effort not in ZEN_EFFORTS:
        # Fail at render time, not inside 492 trials: an unlisted value would
        # pass the moca kwargs (plain str) and blow up at session start.
        sys.exit(
            f"render_config: ZEN_EFFORT={zen_effort!r} must be one of {', '.join(ZEN_EFFORTS)}"
        )
    max_steps = env_int("MOCA_MAX_STEPS", 250)
    web_policy = env("WEB_POLICY", "disabled").strip().lower()
    if web_policy not in WEB_POLICIES:
        sys.exit(
            f"render_config: WEB_POLICY={web_policy!r} must be one of {', '.join(WEB_POLICIES)}"
        )
    disable_web = web_policy == "disabled"
    pi_default_tools = ["read", "bash", "edit", "write", "grep", "find", "ls"]
    # moca's `web` tool (fetch + search) is one of its eight unconditional
    # built-ins: v0.9.7 has no config key or flag to turn it off and the config
    # decode is strict, so nothing is passed here — the MocaOptions validator
    # refuses `disable_web_search=true` rather than pretending. Residual is
    # recorded in the manifest knobs and policed by the contamination audit.
    moca_kwargs: dict = {
        "version": env("MOCA_VERSION", "v0.9.7"),
        "max_steps": max_steps,
        "effort": zen_effort,
        # Rendered, not inherited: v0.7.2 changed moca's default
        # permission mode to `auto`, so the protocol's yolo stance
        # has to be visible in the recorded job config.
        "mode": env("MOCA_MODE", "yolo"),
    }
    opencode_kwargs: dict = {
        "version": env("OPENCODE_VERSION", "2.6.7"),
        # OpenCode's build agent: pin the same effort and step cap
        # via its config overlay (Harbor deep-merges it into
        # opencode.json). `steps` is OpenCode's agentic-iteration cap.
        "opencode_config": {
            "agent": {
                "build": {
                    "reasoningEffort": zen_effort,
                    "steps": max_steps,
                }
            }
        },
    }
    if disable_web:
        # Harbor's shared option: OpenCode declares native_web_tools and its
        # config writer emits permission.{websearch,webfetch}: "deny".
        opencode_kwargs["disable_web_search"] = True
    pi_kwargs: dict = {
        "version": env("PI_VERSION", "1.11.0"),
        "reasoning_effort": zen_effort,
        "max_turns": max_steps,
        "default_tools": pi_default_tools,
    }
    hermes_kwargs: dict = {
        "version": env("HERMES_VERSION", "v1.1.0"),
        "reasoning_effort": zen_effort,
        "max_turns": max_steps,
    }
    if disable_web:
        # agents/hermes.py turns this into agent.disabled_toolsets: [web, browser]
        # in config.yaml (the toolsets carrying web_search/web_extract/browser_*).
        hermes_kwargs["disable_web_search"] = True
    entries: list[tuple[str, dict]] = [
        (
            "moca",
            {
                "import_path": "agents.moca:Moca",
                "model_name": zen,
                "kwargs": moca_kwargs,
            },
        ),
        (
            "opencode",
            {
                # OpenCode v2 renamed the npm package (opencode-ai →
                # @opencode/cli) and moved --model onto `run` — Harbor 0.24.0's
                # built-in opencode agent only drives v1. The subclass fixes
                # install + the run command and inherits everything else.
                "import_path": "agents.opencode_v2:OpenCodeV2",
                "model_name": zen,
                "kwargs": opencode_kwargs,
            },
        ),
        (
            "pi",
            {
                # Subclass of Harbor's Pi adapter: adds defaultTools (Pi ships
                # grep/find/ls built-in but off by default) plus the parity
                # reasoning effort and turn cap. No packages/extensions, and no
                # native web tool exists to disable (the PiOptions validator
                # rejects a web/browser name in default_tools).
                "import_path": "agents.pi:Pi",
                "model_name": zen,
                "kwargs": pi_kwargs,
            },
        ),
        (
            "hermes",
            {
                # Harbor 0.25.0 ships the Hermes adapter; it installs
                # NousResearch/hermes-agent at the pinned tag. Two deviations:
                # (1) the subclass fixes the install command's closing
                # `hermes version` check, which is not a CLI subcommand on any
                # release (the CLI answers `hermes --version`) and failed every
                # setup with exit 2; (2) Hermes has no built-in route for the
                # `opencode-go` provider, so it is pointed at the gateway
                # explicitly: base_url + an explicit API format makes the
                # adapter write a custom provider profile (api_mode
                # chat_completions, key read from OPENCODE_API_KEY and
                # injected as OPENAI_API_KEY). Hermes detects the opencode.ai
                # host and sends the x-opencode-session header the go tier
                # requires.
                "import_path": "agents.hermes:Hermes",
                "model_name": zen,
                "base_url": env("HERMES_BASE_URL", "https://opencode.ai/zen/go/v1"),
                "model_api_key_name": "OPENCODE_API_KEY",
                "model_api_format": "openai_chat_completions",
                "kwargs": hermes_kwargs,
            },
        ),
    ]
    selected = env("AGENTS")
    if selected:
        wanted = [s.strip() for s in selected.split(",") if s.strip()]
        unknown = [w for w in wanted if w not in {k for k, _ in entries}]
        if unknown:
            sys.exit(f"render_config: unknown AGENTS entries: {', '.join(unknown)}")
        entries = [(k, v) for k, v in entries if k in wanted]
    if disable_web and any(k == "moca" for k, _ in entries):
        print(
            "render_config: WEB_POLICY=disabled: moca has no config/CLI switch for its built-in "
            "`web` tool (fetch/search is always registered) — the moca arm keeps live web access; "
            "OpenCode/Hermes native web tools are denied, Pi ships none. Residual is audited by "
            "`make contamination` and fails regress.py.",
            file=sys.stderr,
        )
    return [v for _, v in entries]


def parse_shard(raw: str | None) -> tuple[int, int] | None:
    if raw in (None, ""):
        return None
    m = re.fullmatch(r"(\d+)/(\d+)", raw.strip())
    if not m:
        sys.exit(f"render_config: SHARD={raw!r} must look like k/n (1-based, k <= n)")
    k, n = int(m.group(1)), int(m.group(2))
    if n < 1 or not 1 <= k <= n:
        sys.exit(f"render_config: SHARD={raw!r}: need n >= 1 and 1 <= k <= n")
    return k, n


def shard_slice(names: list[str], shard: tuple[int, int]) -> list[str]:
    """Contiguous ceil-sized blocks, so the shards are disjoint and their union
    is the input list — the property the report uses to stitch a run back
    together. Contiguous rather than round-robin so a shard stays a *slice* of
    the ordered list (docs/tb2-all.txt puts the cheap cells first)."""
    k, n = shard
    size = -(-len(names) // n)
    start = (k - 1) * size
    return names[start : start + size]

# A comparison profile buys three attempts per cell by default. Why: a cell's
# verdict at one attempt is a single draw from that cell's own rate, and the
# measured swing on unchanged binaries is 4-6 cells per 23-cell sweep — with 10
# of 24 (cell, agent) pairs still split at three attempts (docs/cell-stability.json).
# An audit runs the oracle/nop pair, which have no sampling variance worth
# repeating; a smoke is a wiring check. Both stay at one.
DEFAULT_ATTEMPTS = {"smoke": 1, "audit": 1, "subset": 3, "core": 3, "full": 3, "all": 3, "authored": 3}

# The frozen instruments (docs/prereg-core-v2.md, docs/prereg-full-v2.md;
# full-v1 stays the frozen stock baseline; core-v1 stays frozen for history).
# A change to either list means a new version file, never a hand edit.
PROFILE_TASK_LISTS = {"core": "docs/tb2-core-v2.txt", "full": "docs/tb2-full-v2.txt"}

# The authored-v1 Go/.NET suite (docs/prereg-authored-v1.md): a local tasks
# dataset, run as its own `authored` jobs — never merged into a TB2 job (D12),
# included in the overall score at equal weight per cell (D11).
AUTHORED_DIR = "tasks/authored"
AUTHORED_TASK_LIST = "docs/authored-v1.txt"


def build(profile: str) -> dict:
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    cfg: dict = {
        "job_name": f"cab-{profile}-{stamp}",
        "jobs_dir": env("JOBS_DIR", "results/jobs"),
        "n_attempts": env_int("N_ATTEMPTS", DEFAULT_ATTEMPTS[profile]),
        "n_concurrent_trials": env_int("N_CONCURRENT", 2),
        "environment": {"type": "docker"},
        "agents": agents(profile),
    }
    if profile == "smoke":
        cfg["tasks"] = [{"name": "hello-world/hello-world"}]
        return cfg
    if profile not in ("smoke", "audit") and cfg["n_attempts"] < 2:
        print(
            "render_config: N_ATTEMPTS=1 — every per-cell result in this job is a single draw.\n"
            "  `bench_report.py matrix` will refuse it and `summary` marks it; a cell verdict\n"
            "  needs k>=3 (measured: 10 of 24 pairs split at k=3, docs/cell-stability.json).",
            file=sys.stderr,
        )
    dataset: dict = {
        "name": env("TB_DATASET", "terminal-bench"),
        "version": env("TB_VERSION", "2.0"),
    }
    # LOCAL_TASKS points the dataset at a directory of task dirs on disk instead of the remote
    # registry — that is how a repaired cell (tasks/<name>/, verifier fixed, deviation recorded in
    # docs/task-repairs.json) gets run. Results from these cells are LOCAL-ONLY: they are not the
    # upstream task and must never be quoted as a terminal-bench number.
    local_tasks = env("LOCAL_TASKS")
    if local_tasks:
        local_path = Path(local_tasks)
        if not local_path.is_absolute():
            local_path = REPO / local_path
        if not local_path.is_dir():
            sys.exit(f"render_config: LOCAL_TASKS={local_tasks} is not a directory")
        # A single task dir is a convenience: point at the task, get a one-task dataset.
        single = None
        if (local_path / "task.toml").is_file():
            single = local_path.name
            local_path = local_path.parent
        found = sorted(p.name for p in local_path.iterdir() if (p / "task.toml").is_file())
        if not found:
            sys.exit(f"render_config: LOCAL_TASKS={local_tasks} holds no task dirs (no */task.toml)")
        dataset = {"path": str(local_path)}
        if single:
            dataset["task_names"] = [single]
        print(
            f"render_config: LOCAL dataset {local_path} -> {len(found)} task(s): {', '.join(found)}; "
            "these cells are repaired or authored copies, not terminal-bench tasks",
            file=sys.stderr,
        )
    # The authored-v1 profile is a LOCAL dataset by default (same shape as
    # LOCAL_TASKS=tasks/authored); LOCAL_TASKS, when set, still overrides it.
    if profile == "authored" and not local_tasks:
        authored_dir = REPO / AUTHORED_DIR
        if not authored_dir.is_dir():
            sys.exit(f"render_config: missing authored suite directory {AUTHORED_DIR}")
        dataset = {"path": str(authored_dir)}
        print(
            f"render_config: authored profile -> LOCAL dataset {authored_dir} (authored-v1 Go/.NET cells; "
            "local-only, never terminal-bench numbers)",
            file=sys.stderr,
        )
    task_file = env("TASK_FILE")
    if task_file:
        path = Path(task_file)
        if not path.is_absolute():
            path = REPO / path
        if not path.is_file():
            sys.exit(f"render_config: TASK_FILE={task_file} does not exist")
        names = [
            line.split()[0]
            for line in path.read_text().splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        if not names:
            sys.exit(f"render_config: TASK_FILE={task_file} lists no tasks")
        dataset["task_names"] = drop_defective(names, profile)
    elif profile in PROFILE_TASK_LISTS:
        dataset["task_names"] = filter_task_names(
            drop_defective(read_task_list(PROFILE_TASK_LISTS[profile]), profile), profile
        )
    elif profile == "authored" and not local_tasks:
        dataset["task_names"] = filter_task_names(
            drop_defective(read_authored_list(AUTHORED_TASK_LIST), profile), profile
        )
    elif profile == "subset":
        names = env("TASK_NAMES")
        if names:
            dataset["task_names"] = drop_defective([s.strip() for s in names.split(",") if s.strip()], profile)
        else:
            dataset["n_tasks"] = env_int("N_TASKS", 20)
    # A shard is a slice of an explicit list; slicing an n_tasks dataset would
    # mean guessing which tasks Harbor picks, so refuse rather than pretend.
    shard = parse_shard(env("SHARD"))
    if shard:
        if "task_names" not in dataset:
            sys.exit("render_config: SHARD needs an explicit task list (TASK_FILE or TASK_NAMES)")
        full = dataset["task_names"]
        sliced = shard_slice(full, shard)
        if not sliced:
            sys.exit(f"render_config: SHARD={shard[0]}/{shard[1]} selects no tasks from {len(full)}")
        dataset["task_names"] = sliced
        print(
            f"render_config: shard {shard[0]}/{shard[1]} -> {len(sliced)} of {len(full)} tasks",
            file=sys.stderr,
        )
    cfg["datasets"] = [dataset]
    return cfg


WATCH_LIST = "docs/tb2-watch.txt"


def defective_cells() -> dict[str, str]:
    """Cells the audit says cannot produce an agent signal (docs/tb2-watch.txt).

    Derived from oracle/nop verdicts, not maintained by hand. Missing file = no
    opinion (a fresh clone before the first audit), never a silent allow-list.
    """
    path = REPO / WATCH_LIST
    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        out[parts[0]] = parts[1] if len(parts) > 1 else "not-healthy"
    return out


def read_task_list(rel: str) -> list[str]:
    """Read a frozen task-list file (first token per non-comment line) and check
    every name against docs/tb2-all.txt. A typo or a removed task fails here,
    before a job config is written and long before any money is spent."""
    path = REPO / rel
    if not path.is_file():
        sys.exit(f"render_config: missing task list {rel}")
    names = [
        line.split()[0]
        for line in path.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if not names:
        sys.exit(f"render_config: task list {rel} is empty")
    known = {
        line.split()[0]
        for line in (REPO / "docs" / "tb2-all.txt").read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    unknown = [n for n in names if n not in known]
    if unknown:
        sys.exit(f"render_config: {rel} has task(s) not in tb2-all.txt: {', '.join(unknown)}")
    return names


def drop_defective(names: list[str], profile: str) -> list[str]:
    """Keep agent money off cells whose own reference solution fails.

    A broken cell cannot yield a pass-or-fail signal: a loss is the task's fault and
    a win is noise. Scoring one fabricates a regression, so they are dropped — loudly,
    and by name, so it is visible in the run log and in the rendered config. The audit
    profile is exempt: finding these cells is its whole job.
    """
    if profile == "audit" or os.environ.get("ALLOW_DEFECTIVE") == "1" or os.environ.get("LOCAL_TASKS"):
        return names
    bad = {n: defective_cells()[n] for n in names if n in defective_cells()}
    if not bad:
        return names
    kept = [n for n in names if n not in bad]
    detail = ", ".join(f"{n} ({c})" for n, c in sorted(bad.items()))
    print(f"render_config: dropping {len(bad)} non-measurable cell(s): {detail}", file=sys.stderr)
    print(
        f"render_config: they are on {WATCH_LIST} (archive/docs/task-defects.md explains each) and cannot "
        "produce an agent signal; ALLOW_DEFECTIVE=1 keeps them anyway",
        file=sys.stderr,
    )
    if not kept:
        sys.exit("render_config: every requested cell is non-measurable — nothing to run")
    return kept


def read_authored_list(rel: str) -> list[str]:
    """Read a frozen authored-suite list and check every name exists as a local task dir."""
    path = REPO / rel
    if not path.is_file():
        sys.exit(f"render_config: missing task list {rel}")
    names = [
        line.split()[0]
        for line in path.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if not names:
        sys.exit(f"render_config: task list {rel} is empty")
    missing = [n for n in names if not (REPO / AUTHORED_DIR / n / "task.toml").is_file()]
    if missing:
        sys.exit(f"render_config: {rel} has task(s) missing from {AUTHORED_DIR}: {', '.join(missing)}")
    return names


def filter_task_names(names: list[str], profile: str) -> list[str]:
    """``TASK_NAMES=a,b`` narrows a frozen list to a subset — the Stage-2
    confirmation run only re-measures the flagged cells. Only names from the
    profile's own frozen list are accepted, and the list order is kept."""
    raw = env("TASK_NAMES")
    if not raw:
        return names
    wanted = [s.strip() for s in raw.split(",") if s.strip()]
    if not wanted:
        sys.exit("render_config: TASK_NAMES lists no tasks")
    unknown = [w for w in wanted if w not in names]
    if unknown:
        sys.exit(
            f"render_config: TASK_NAMES has task(s) not in the {profile} frozen list: "
            f"{', '.join(unknown)}"
        )
    chosen = [n for n in names if n in set(wanted)]
    print(
        f"render_config: TASK_NAMES narrows the {profile} list to {len(chosen)} of {len(names)} cell(s)",
        file=sys.stderr,
    )
    return chosen


def main() -> None:
    argv = sys.argv[1:]
    out_arg = None
    if "-o" in argv:
        i = argv.index("-o")
        if i + 1 >= len(argv):
            sys.exit("render_config: -o needs a path")
        out_arg = argv[i + 1]
        del argv[i : i + 2]
    profile = argv[0] if argv else "subset"
    if profile not in ("smoke", "subset", "core", "full", "all", "audit", "authored"):
        sys.exit(f"render_config: unknown profile {profile!r} (smoke|subset|core|full|all|audit|authored)")
    cfg = build(profile)
    out = Path(out_arg) if out_arg else REPO / "results" / f"effective-{profile}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(cfg, indent=2) + "\n")
    print(out)


if __name__ == "__main__":
    main()
