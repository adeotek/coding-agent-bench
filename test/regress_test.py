#!/usr/bin/env python3
"""Contract tests for scripts/regress.py — the two-stage moca core-v2 gate (no spend).

Synthetic finished core/authored jobs pin every threshold and refusal in
docs/prereg-core-v2.md: schema-2 k=6 baseline seeding (single or pooled),
anchor/authored immediate FAIL vs one-attempt WARN, signal Stage-1
CONFIRM_NEEDED (exit 3) with the exact +7 command, pooled Stage-2 Fisher FAIL /
not-confirmed WARN, paired per-task token confirmation, fresh-token / cost
WARNs, contamination FAIL, timeout / exception rules, and the exit-2 refusals
(schema, model/effort/web_policy, list, roles, min-k seed).
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("regress", REPO / "scripts" / "regress.py")
assert spec and spec.loader
rg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rg)

FAILS: list[str] = []
MODEL = "opencode-go/deepseek-v4.1-flash"
VERSION = "v0.9.8"

# Synthetic core list: 4 cells (2 anchors + 2 signals); authored: 2 cells.
CORE_TASKS = ["fix-git", "mailman", "pytorch-model-cli", "dna-assembly"]
ROLES = {"fix-git": "anchor", "mailman": "anchor",
         "pytorch-model-cli": "signal", "dna-assembly": "signal"}
AUTH_TASKS = ["goos-suffix-trap", "lockfile-single-writer"]


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def core_list_file(root: Path, roles: dict[str, str] | None = None) -> Path:
    path = root / "core-list.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    roles = roles if roles is not None else ROLES
    path.write_text("# synthetic core list for tests\n"
                    + "".join(f"{t} {r}\n" for t, r in roles.items()))
    return path


def make_job(root: Path, name: str, trials: dict[str, list[float | None]], *, authored: bool,
             version: str = VERSION, model: str = MODEL, effort: str = "low",
             web_policy: str = "disabled", in_tok: int = 1000, out_tok: int = 100,
             cache_tok: int | None = None, seconds: float = 60.0, repo_commit: str = "abc123",
             finished: bool = True, exceptions: dict[tuple[str, int], str] | None = None,
             contaminated: set[tuple[str, int]] | None = None,
             knobs: bool = True) -> Path:
    job = root / name
    job.mkdir(parents=True)
    cache = in_tok // 2 if cache_tok is None else cache_tok
    for task, rewards in trials.items():
        for n, reward in enumerate(rewards):
            d = job / f"{task}__{n:04d}"
            d.mkdir(parents=True)
            exc = (exceptions or {}).get((task, n))
            end_seconds = seconds + n * 0.1
            (d / "result.json").write_text(json.dumps({
                "task_name": task,
                "trial_name": d.name,
                "agent_info": {"name": "moca", "version": version, "model_info": {"name": model}},
                "agent_result": {"n_input_tokens": in_tok, "n_cache_tokens": cache,
                                 "n_output_tokens": out_tok, "cost_usd": 0.001},
                "verifier_result": {"rewards": {"reward": reward}},
                "exception_info": ({"exception_type": exc} if exc else
                                   (None if reward is not None else {"exception_type": "VerifierError"})),
                "started_at": "2026-12-25T00:00:00+00:00",
                "finished_at": "2026-12-25T00:01:00+00:00",
                "agent_execution": {"started_at": "2026-12-25T00:00:00+00:00",
                                    "finished_at": f"2026-12-25T00:{int(end_seconds // 60):02d}:{int(end_seconds % 60):02d}+00:00"},
            }))
            if contaminated and (task, n) in contaminated:
                (d / "agent").mkdir()
                (d / "agent" / "moca-session.jsonl").write_text(
                    "{\"type\":\"tool\",\"url\":\"https://raw.githubusercontent.com/"
                    "harbor-framework/terminal-bench/main/tasks/x/solution/solve.sh\"}\n")
    tasks = list(trials)
    k = max((len(v) for v in trials.values()), default=0)
    dataset = ({"path": "tasks/authored", "task_names": tasks} if authored
               else {"name": "terminal-bench", "version": "2.0", "task_names": tasks})
    kwargs = {"version": version, "max_steps": 250, "mode": "yolo"}
    if effort is not None:
        kwargs["effort"] = effort
    (job / "config.json").write_text(json.dumps({
        "job_name": name,
        "n_attempts": k,
        "agents": [{"import_path": "agents.moca:Moca", "model_name": model, "kwargs": kwargs}],
        "datasets": [dataset],
    }))
    manifest: dict = {
        "job_name": name,
        "started_at": "2026-12-25T00:00:00+00:00",
        "harbor": {"version": "0.25.0"},
        "repo": {"commit": repo_commit},
        "dataset": {"name": None if authored else "terminal-bench",
                    "version": None if authored else "2.0",
                    "n_tasks": len(tasks),
                    "task_list_sha256": rg.sha256_json(sorted(tasks))},
    }
    if knobs:
        manifest["knobs"] = {}
        if effort is not None:
            manifest["knobs"]["ZEN_EFFORT"] = effort
        if web_policy is not None:
            manifest["knobs"]["WEB_POLICY"] = web_policy
        manifest["knobs"]["ZEN_MODEL"] = model
    if finished:
        manifest["finished_at"] = "2026-12-25T01:00:00+00:00"
    (job / "manifest.json").write_text(json.dumps(manifest))
    return job


def baseline_trials() -> tuple[dict[str, list[float | None]], dict[str, list[float | None]]]:
    """k=6 core baseline: anchors + dna 6/6, pytorch 4/6 (67 %); authored 3/3."""
    core = {
        "fix-git": [1.0] * 6,
        "mailman": [1.0] * 6,
        "pytorch-model-cli": [1.0, 1.0, 1.0, 1.0, 0.0, 0.0],
        "dna-assembly": [1.0] * 6,
    }
    auth = {t: [1.0] * 3 for t in AUTH_TASKS}
    return core, auth


def cand_pass_trials() -> tuple[dict[str, list[float | None]], dict[str, list[float | None]]]:
    """k=3 candidate matching the baseline's pass rates exactly (2/3 and 3/3)."""
    core = {
        "fix-git": [1.0] * 3,
        "mailman": [1.0] * 3,
        "pytorch-model-cli": [1.0, 1.0, 0.0],
        "dna-assembly": [1.0] * 3,
    }
    auth = {t: [1.0] * 3 for t in AUTH_TASKS}
    return core, auth


class Workspace:
    """One temp store with a seeded baseline and helper to run gates."""

    def __init__(self, seed_core_kw=None, seed_auth_kw=None):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.roles = core_list_file(self.root)
        base_core, base_auth = baseline_trials()
        self.base_core_dir = make_job(self.root, "cab-core-base-20261225-000001-1", base_core,
                                      authored=False, **(seed_core_kw or {}))
        self.base_auth_dir = make_job(self.root, "cab-authored-base-20261225-000002-2", base_auth,
                                      authored=True, **(seed_auth_kw or {}))
        self.baseline = self.root / "moca-baseline.json"
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = rg.main([str(self.base_core_dir), str(self.base_auth_dir),
                          "--baseline", str(self.baseline), "--core-list", str(self.roles),
                          "--update-baseline"])
        self.seed_rc = rc
        self.seed_out, self.seed_err = out.getvalue(), err.getvalue()

    def close(self) -> None:
        self._td.cleanup()

    def gate(self, core_trials, auth_trials, *, core_spec: str | None = None,
             core_label: str = "cand-20261225-000003-3", auth_label: str | None = None,
             core_kw=None, auth_kw=None, json_out: bool = True,
             baseline: Path | None = None) -> dict:
        auth_label = auth_label or f"auth-{core_label}"
        cand_core = make_job(self.root, f"cab-core-{core_label}", core_trials, authored=False,
                             **(core_kw or {}))
        cand_auth = make_job(self.root, f"cab-authored-{auth_label}", auth_trials, authored=True,
                             **(auth_kw or {}))
        args = [core_spec or str(cand_core), str(cand_auth),
                "--baseline", str(baseline or self.baseline), "--core-list", str(self.roles)]
        if json_out:
            args.append("--json")
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = rg.main(args)
        except SystemExit as e:
            rc = e.code if isinstance(e.code, int) else 1
        parsed = None
        if out.getvalue().strip().startswith("{"):
            parsed = json.loads(out.getvalue())
        return {"rc": rc, "json": parsed, "stdout": out.getvalue(), "stderr": err.getvalue(),
                "cand_core_dir": cand_core, "cand_auth_dir": cand_auth}


def main() -> int:
    # --- deep helpers ---------------------------------------------------------
    check("fisher: 4/6 vs 1/10 is p < 0.05", rg.fisher_exact_one_sided(4, 6, 1, 10) < 0.05,
          str(rg.fisher_exact_one_sided(4, 6, 1, 10)))
    check("fisher: 4/6 vs 4/10 is not significant", rg.fisher_exact_one_sided(4, 6, 4, 10) > 0.10,
          str(rg.fisher_exact_one_sided(4, 6, 4, 10)))
    check("fisher: identical rates are not a significant drop",
          rg.fisher_exact_one_sided(3, 6, 3, 6) > 0.5, str(rg.fisher_exact_one_sided(3, 6, 3, 6)))
    check("roles parse from the real core-v2 list: 6 anchors + 8 signals",
          (lambda r: len(r) == 14 and sum(1 for v in r.values() if v == "anchor") == 6
           and sum(1 for v in r.values() if v == "signal") == 8)(rg.read_roles(REPO / "docs" / "tb2-core-v2.txt")))

    # --- baseline shape & seeding rules --------------------------------------
    ws = Workspace()
    check("seed: k=6 baseline writes rc 0", ws.seed_rc == 0, ws.seed_err)
    base = json.loads(ws.baseline.read_text())
    check("seed: schema 2 with instrument + policy identity",
          base.get("schema") == 2 and base.get("instrument") == "core-v2"
          and base.get("model") == MODEL and base.get("effort") == "low"
          and base.get("web_policy") == "disabled", str({k: base.get(k) for k in ("schema", "instrument", "model", "effort", "web_policy")}))
    check("seed: roles + tasks stored on the tb2 block",
          base["tb2"].get("roles") == ROLES and base["tb2"].get("tasks") == sorted(CORE_TASKS)
          and base["tb2"].get("k_min") == 6 and base["tb2"].get("k_max") == 6,
          str({k: base["tb2"].get(k) for k in ("roles", "tasks", "k_min", "k_max")}))
    cell = base["tb2"]["cells"]["pytorch-model-cli"]
    check("seed: baseline cell stores solved/attempts/rate + medians/cost",
          cell["solved"] == 4 and cell["attempts"] == 6 and abs(cell["rate"] - 4 / 6) < 1e-9
          and cell["median_tokens_per_trial"] == 1100 and cell["fresh_tokens"] == 6 * 500
          and cell["est_cost_usd"] is not None and cell["contaminated"] == 0, str(cell))
    check("seed: authored block has no roles and its list sha",
          "roles" not in base["authored"]
          and base["authored"]["list_sha"] == rg.sha256_json(sorted(AUTH_TASKS)), str(base["authored"].keys()))
    check("seed: instrument stores fresh/est-cost diagnostics",
          base["tb2"]["fresh_tokens_per_solved"] is not None
          and base["tb2"]["est_cost_per_solved"] is not None
          and base["tb2"]["timeout_rate"] == 0.0, str({k: base["tb2"].get(k) for k in ("fresh_tokens_per_solved", "est_cost_per_solved", "timeout_rate")}))
    check("seed: overall score in the baseline",
          abs(base["overall"]["score"] - ((1 + 1 + 4 / 6 + 1 + 2) / 6)) < 1e-9, str(base["overall"]))

    # k=3 seed refused
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        roles = core_list_file(root)
        core3, auth3 = cand_pass_trials()
        c = make_job(root, "cab-core-small-20261225-000001-1", core3, authored=False)
        a = make_job(root, "cab-authored-small-20261225-000002-2", auth3, authored=True)
        err = io.StringIO()
        code = None
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                rg.main([str(c), str(a), "--baseline", str(root / "b.json"),
                         "--core-list", str(roles), "--update-baseline"])
        except SystemExit as e:
            code = e.code
        check("seed: k=3 core is refused", code == 2 and "needs k >= 6" in err.getvalue(),
              f"{code} {err.getvalue()}")

        # pooled two k=3 core jobs seed a k=6 baseline
        c2 = make_job(root, "cab-core-small2-20261225-000003-3", core3, authored=False)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = rg.main([f"{c}+{c2}", str(a), "--baseline", str(root / "pooled.json"),
                          "--core-list", str(roles), "--update-baseline"])
        pooled = json.loads((root / "pooled.json").read_text()) if (root / "pooled.json").is_file() else {}
        check("seed: pooled core1+core2 (k=6) is accepted",
              rc == 0 and pooled.get("tb2", {}).get("k_min") == 6 and len(pooled.get("core_jobs", [])) == 2,
              f"{rc} {err.getvalue()}")

        # no effort / web_policy recorded → refusal (both pooled members lack it)
        c_noeff = make_job(root, "cab-core-noeff-20261225-000004-4", core3, authored=False, effort=None, knobs=True)
        c_noeff2 = make_job(root, "cab-core-noeff2-20261225-000005-5", core3, authored=False, effort=None, knobs=True)
        a_noeff = make_job(root, "cab-authored-noeff-20261225-000006-6", auth3, authored=True, effort=None, knobs=True)
        err2 = io.StringIO()
        code2 = None
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err2):
                rg.main([f"{c_noeff}+{c_noeff2}", str(a_noeff), "--baseline", str(root / "noeff.json"),
                         "--core-list", str(roles), "--update-baseline"])
        except SystemExit as e:
            code2 = e.code
        check("seed: missing effort is refused", code2 == 2 and "do not record effort" in err2.getvalue(),
              f"{code2} {err2.getvalue()}")

        # roles mismatch (element list) → refusal
        extra = core_list_file(root / "roles-mismatch", {**ROLES, "overfull-hbox": "anchor"})
        err3 = io.StringIO()
        code3 = None
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err3):
                rg.main([f"{c}+{c2}", str(a), "--baseline", str(root / "badroles.json"),
                         "--core-list", str(extra), "--update-baseline"])
        except SystemExit as e:
            code3 = e.code
        check("seed: core list with unrendered cells is refused",
              code3 == 2 and "does not match the job's tasks" in err3.getvalue(),
              f"{code3} {err3.getvalue()}")

    # --- PASS / anchor / authored rules --------------------------------------
    core, auth = cand_pass_trials()
    res = ws.gate(core, auth)
    check("pass: exit 0 + PASS status", res["rc"] == 0 and res["json"] and res["json"]["status"] == "PASS",
          f"{res['rc']} {res['stdout'][:400]} {res['stderr'][:200]}")
    check("pass: message is the core-v2 line",
          res["json"] and res["json"]["message"] == "no regression detected at core-v2 resolution (~20 pts)")
    check("pass: policy + instrument echoed",
          res["json"]["instrument"] == "core-v2" and res["json"]["policy"]
          == {"model": MODEL, "effort": "low", "web_policy": "disabled"}, str(res["json"].get("policy")))
    check("pass: metrics carry the three scopes + token/cost diagnostics",
          res["json"] and set(res["json"]["metrics"]) == {"tb2", "authored", "overall"}
          and res["json"]["metrics"]["overall"]["delta"] == 0.0
          and res["json"]["metrics"]["tb2"]["paired_token_ratio"]["ratio"] == 1.0
          and res["json"]["metrics"]["tb2"]["tokens_per_solved"]["ratio"] == 1.0
          and res["json"]["metrics"]["tb2"]["contaminated"]["candidate"] == 0,
          str(res["json"]["metrics"])[:500])
    # text output path (json_out=False)
    core, auth = cand_pass_trials()
    res_txt = ws.gate(core, auth, core_label="txt-20261225-000003-3", json_out=False)
    check("pass: text output prints the core-v2 gate line",
          res_txt["rc"] == 0 and "moca core-v2 regression gate" in res_txt["stdout"]
          and "REGRESSION GATE: PASS" in res_txt["stdout"]
          and "fresh input tokens/solved" in res_txt["stdout"], res_txt["stdout"][:400])

    core, auth = cand_pass_trials()
    core["fix-git"] = [1.0, 0.0, 0.0]
    res = ws.gate(core, auth, core_label="anchor-fail-000003-3")
    check("anchor < 2/3 → FAIL", res["rc"] == 1 and res["json"]["status"] == "FAIL"
          and any(c["level"] == "FAIL" and "anchor fix-git" in c["message"] for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"][:300]))

    core, auth = cand_pass_trials()
    core["mailman"] = [1.0, 1.0, 0.0]
    res = ws.gate(core, auth, core_label="anchor-slip-000003-3")
    check("anchor one-attempt slip → WARN (exit 0)",
          res["rc"] == 0 and res["json"]["status"] == "WARN"
          and any(c["level"] == "WARN" and "one-attempt slip" in c["message"]
                  and "mailman" in c["message"] for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"][:300]))

    core, auth = cand_pass_trials()
    auth["goos-suffix-trap"] = [1.0, 0.0, 0.0]
    res = ws.gate(core, auth, core_label="auth-drop-000003-3")
    check("authored drop >= 2 → FAIL",
          res["rc"] == 1 and any(c["level"] == "FAIL" and c["scope"] == "authored"
                                 and "goos-suffix-trap" in c["message"] for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"][:300]))

    core, auth = cand_pass_trials()
    auth["goos-suffix-trap"] = [1.0, 1.0, 0.0]
    res = ws.gate(core, auth, core_label="auth-slip-000003-3")
    check("authored one-attempt slip → WARN",
          res["rc"] == 0 and res["json"]["status"] == "WARN"
          and any(c["level"] == "WARN" and "one-attempt slip" in c["message"]
                  and c["scope"] == "authored" for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"][:300]))

    # --- signal Stage 1 → CONFIRM_NEEDED (exit 3) ----------------------------
    core, auth = cand_pass_trials()
    core["pytorch-model-cli"] = [0.0, 0.0, 0.0]   # baseline 4/6 → expected 2, drop 2
    res = ws.gate(core, auth, core_label="signal-drop-000003-3")
    conf = (res["json"] or {}).get("confirm") or {}
    check("signal drop at k=3 → CONFIRM_NEEDED (exit 3), not FAIL",
          res["rc"] == 3 and res["json"]["status"] == "CONFIRM_NEEDED"
          and not any(c["level"] == "FAIL" for c in res["json"]["checks"])
          and any(c["level"] == "CONFIRM_NEEDED" and "signal pytorch-model-cli" in c["message"]
                  for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"][:400]))
    want_cmd = (f"TASK_NAMES=pytorch-model-cli N_ATTEMPTS=7 AGENTS=moca "
                f"JOB_LABEL={VERSION}-core2-confirm ./scripts/bench.sh run core")
    check("signal drop: exact +7 confirmation command printed",
          conf.get("cells") == ["pytorch-model-cli"] and conf.get("command") == want_cmd
          and conf.get("regate", "").startswith("python3 scripts/regress.py \"")
          and res["json"]["message"].startswith("1 signal cell(s) need Stage-2 confirmation"),
          str(conf))
    core_txt, auth_txt = cand_pass_trials()
    core_txt["pytorch-model-cli"] = [0.0, 0.0, 0.0]
    res_txt = ws.gate(core_txt, auth_txt, core_label="signal-txt-000003-3", json_out=False)
    check("signal drop: text output prints the command",
          res_txt["rc"] == 3 and want_cmd in res_txt["stdout"]
          and "REGRESSION GATE: CONFIRM_NEEDED" in res_txt["stdout"], res_txt["stdout"][-500:])

    core, auth = cand_pass_trials()
    core["pytorch-model-cli"] = [1.0, 0.0, 0.0]   # expected 2, drop 1 → no per-cell check
    res = ws.gate(core, auth, core_label="signal-drop1-000003-3")
    check("signal one-attempt drop is tolerated",
          res["rc"] in (0, 1) and not any(
              c["level"] in ("FAIL", "CONFIRM_NEEDED") and "pytorch-model-cli" in c["message"]
              for c in (res["json"] or {}).get("checks", [])),
          str((res["json"] or {}).get("checks")))

    # --- signal Stage 2 (pooled k=10) ---------------------------------------
    # confirmed: 0/10 vs baseline 4/6 → Fisher p < 0.05 + drop ≥ 25 pts (and 0/10 rule)
    core, auth = cand_pass_trials()
    core["pytorch-model-cli"] = [0.0, 0.0, 0.0]
    stage1 = ws.gate(core, auth, core_label="s2-base-20261225-000003-3")
    confirm_dir = make_job(ws.root, "cab-core-s2-confirm-20261225-000005-5",
                           {"pytorch-model-cli": [0.0] * 7}, authored=False)
    res = ws.gate(core, auth, core_spec=f"{stage1['cand_core_dir']}+{confirm_dir}",
                  core_label="s2-base-dup-000003-3")
    # gate() created a new core job for the pool? no: core_spec is used as-is; but the
    # cand_auth is a fresh job (different repo commit is same); complete the pool:
    check("stage 2: 0/10 vs 4/6 → FAIL (Fisher confirmed / 0/10 rule)",
          res["rc"] == 1 and any(c["level"] == "FAIL" and "signal pytorch-model-cli" in c["message"]
                                 and "confirmed drop" in c["message"] and "Fisher p" in c["message"]
                                 for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stderr"][:300]))

    # not confirmed: 4/10 vs baseline 4/6 → drop 2 (expected 6) but Fisher p > 0.05 → WARN
    core_nc, auth_nc = cand_pass_trials()
    core_nc["pytorch-model-cli"] = [1.0, 0.0, 0.0]
    s1 = ws.gate(core_nc, auth_nc, core_label="s2-nc-base-20261225-000003-3")
    conf_nc = make_job(ws.root, "cab-core-s2-nc-confirm-20261225-000006-6",
                       {"pytorch-model-cli": [1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0]},
                       authored=False)
    res_nc = ws.gate(core_nc, auth_nc, core_spec=f"{s1['cand_core_dir']}+{conf_nc}",
                     core_label="s2-nc-dup-000003-3")
    check("stage 2: 4/10 vs 4/6 → WARN not confirmed, no FAIL on the cell",
          res_nc["rc"] == 0 and res_nc["json"]["status"] == "WARN"
          and any(c["level"] == "WARN" and "signal pytorch-model-cli" in c["message"]
                  and "not confirmed" in c["message"] for c in res_nc["json"]["checks"])
          and not any(c["level"] == "FAIL" and "pytorch-model-cli" in c["message"]
                      for c in res_nc["json"]["checks"]),
          str(res_nc["json"]["checks"] if res_nc["json"] else res_nc["stderr"][:300]))

    # --- tokens / fresh / cost ----------------------------------------------
    # tokens/solved > 1.25x AND paired per-task ratio CI lower > 1.10x → FAIL
    core, auth = cand_pass_trials()
    res = ws.gate(core, auth, core_label="tok-fail-000003-3",
                  core_kw={"in_tok": 2000, "out_tok": 200},
                  auth_kw={"in_tok": 2000, "out_tok": 200})
    check("tokens/solved confirmed by paired per-task ratio → FAIL",
          res["rc"] == 1 and any(c["level"] == "FAIL" and "tokens/solved" in c["message"]
                                 and "paired per-task median" in c["message"] for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"][:300]))
    if res["json"]:
        m = res["json"]["metrics"]["tb2"]
        check("token metrics recorded (tps ratio ~2.0, paired ratio ~2.0)",
              abs(m["tokens_per_solved"]["ratio"] - 2.0) < 1e-9
              and abs(m["paired_token_ratio"]["ratio"] - 2.0) < 1e-9, str(m["tokens_per_solved"]))

    # tokens/solved > 1.25x but the paired per-task median is not confirmed → WARN
    # (one heavy cell: per-task ratios [1, 1, 1, 4.6] → median 1.0, CI lower 1.0)
    ws2 = Workspace()
    cand_core = {
        "fix-git": [1.0] * 3,
        "mailman": [1.0] * 3,
        "pytorch-model-cli": [1.0, 1.0, 0.0],
        "dna-assembly": [1.0] * 3,
    }
    cdir = make_job(ws2.root, "cab-core-heavy-20261225-000003-3", cand_core, authored=False)
    for d in sorted(cdir.glob("dna-assembly__*")):
        data = json.loads((d / "result.json").read_text())
        data["agent_result"]["n_input_tokens"] = 5000
        data["agent_result"]["n_cache_tokens"] = 2500
        (d / "result.json").write_text(json.dumps(data))
    adir = make_job(ws2.root, "cab-authored-heavy-20261225-000004-4",
                    {t: [1.0] * 3 for t in AUTH_TASKS}, authored=True)
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = rg.main([str(cdir), str(adir), "--baseline", str(ws2.baseline),
                          "--core-list", str(ws2.roles), "--json"])
    except SystemExit as e:
        rc = e.code
    parsed = json.loads(out.getvalue()) if out.getvalue().strip().startswith("{") else {}
    check("tokens/solved 1.25x+ without paired confirmation → WARN, not FAIL",
          rc == 0
          and any(c["level"] == "WARN" and "tokens/solved" in c["message"] and "not confirmed" in c["message"]
                  for c in parsed.get("checks", []))
          and not any(c["level"] == "FAIL" and "tokens/solved" in c["message"]
                      for c in parsed.get("checks", [])),
          str(parsed.get("checks"))[:400])
    check("heavy-cell ratio: paired per-task median recorded as 1.0",
          (parsed.get("metrics", {}).get("tb2", {}).get("paired_token_ratio") or {}).get("ratio") == 1.0,
          str(parsed.get("metrics", {}).get("tb2", {}).get("paired_token_ratio")))
    ws2.close()

    # fresh tokens/solved + est $/solved > 1.25x → WARN (cache-busting)
    core, auth = cand_pass_trials()
    res = ws.gate(core, auth, core_label="fresh-warn-000003-3",
                  core_kw={"in_tok": 1000, "cache_tok": 0})
    check("fresh tokens/solved + est $/solved cache-busting → WARN",
          res["rc"] == 0
          and any(c["level"] == "WARN" and "fresh input tokens/solved" in c["message"]
                  for c in res["json"]["checks"])
          and any(c["level"] == "WARN" and "estimated $/solved" in c["message"]
                  for c in res["json"]["checks"])
          and not any(c["level"] == "FAIL" for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"][:300]))

    # --- contamination / exceptions / timeouts ------------------------------
    core, auth = cand_pass_trials()
    res = ws.gate(core, auth, core_label="contam-000003-3",
                  core_kw={"contaminated": {("fix-git", 0)}})
    check("contaminated candidate trial → FAIL",
          res["rc"] == 1 and any(c["level"] == "FAIL" and "contaminated trial" in c["message"]
                                 for c in res["json"]["checks"])
          and res["json"]["metrics"]["tb2"]["contaminated"]["candidate"] == 1,
          str(res["json"]["checks"] if res["json"] else res["stdout"][:300]))

    # baseline contamination recorded → WARN on every gate
    ws_cont = Workspace(seed_core_kw={"contaminated": {("mailman", 0)}})
    core, auth = cand_pass_trials()
    res = ws_cont.gate(core, auth, core_label="base-contam-000003-3")
    check("contaminated baseline → WARN (and recorded in the baseline)",
          res["rc"] == 0 and any(c["level"] == "WARN" and c["scope"] == "baseline"
                                 and "contaminated" in c["message"] for c in res["json"]["checks"])
          and json.loads(ws_cont.baseline.read_text())["tb2"]["contaminated_trials"] == 1,
          str(res["json"]["checks"] if res["json"] else res["stdout"][:300]))
    ws_cont.close()

    core, auth = cand_pass_trials()
    res = ws.gate(core, auth, core_label="newexc-000003-3",
                  core_kw={"exceptions": {("fix-git", 0): "VerifierError", ("mailman", 0): "VerifierError"}})
    check("new exception class > 10 % → FAIL",
          res["rc"] == 1 and any(c["level"] == "FAIL" and "new exception class VerifierError" in c["message"]
                                 for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"][:300]))

    # timeout spike: same class present in baseline (1/24 ≈ 4.2 %), candidate 3/12 = 25 %
    ws_to = Workspace(seed_core_kw={"exceptions": {("dna-assembly", 0): "AgentTimeoutError"}})
    core, auth = cand_pass_trials()
    res = ws_to.gate(core, auth, core_label="timeout-000003-3",
                     core_kw={"exceptions": {("fix-git", 0): "AgentTimeoutError",
                                             ("mailman", 0): "AgentTimeoutError",
                                             ("dna-assembly", 0): "AgentTimeoutError"}})
    check("timeout rate spike > +10 pts → FAIL",
          res["rc"] == 1 and any(c["level"] == "FAIL" and "timeout rate" in c["message"]
                                 for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"][:300]))
    ws_to.close()

    # --- score drop FAIL (5 majority flips → exact McNemar p = 0.0625) -------
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        tasks5 = ["fix-git", "mailman", "overfull-hbox", "pytorch-model-cli", "dna-assembly"]
        roles5 = {"fix-git": "anchor", "mailman": "anchor", "overfull-hbox": "anchor",
                  "pytorch-model-cli": "signal", "dna-assembly": "signal"}
        rpath = root / "core-list-5.txt"
        rpath.write_text("".join(f"{t} {r}\n" for t, r in roles5.items()))
        base5 = {
            "fix-git": [1.0] * 6,
            "mailman": [1.0] * 6,
            "overfull-hbox": [1.0] * 6,
            "pytorch-model-cli": [1.0, 1.0, 1.0, 1.0, 0.0, 0.0],
            "dna-assembly": [1.0, 1.0, 1.0, 0.0, 0.0, 0.0],
        }
        auth5 = {t: [1.0] * 3 for t in AUTH_TASKS}
        b_core = make_job(root, "cab-core-base-20261225-000001-1", base5, authored=False)
        b_auth = make_job(root, "cab-authored-base-20261225-000002-2", auth5, authored=True)
        bl = root / "b5.json"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rg.main([str(b_core), str(b_auth), "--baseline", str(bl), "--core-list", str(rpath),
                     "--update-baseline"])
        cand5 = {t: [0.0] * 3 for t in tasks5}
        c_core = make_job(root, "cab-core-cand-20261225-000003-3", cand5, authored=False)
        c_auth = make_job(root, "cab-authored-cand-20261225-000004-4", auth5, authored=True)
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = rg.main([str(c_core), str(c_auth), "--baseline", str(bl),
                              "--core-list", str(rpath), "--json"])
        except SystemExit as e:
            rc = e.code
        parsed = json.loads(out.getvalue())
        check("score drop (CI upper <= 0, McNemar p < 0.10) → FAIL",
              rc == 1 and any(c["level"] == "FAIL" and c["scope"] == "tb2"
                              and "score drop" in c["message"] and "McNemar" in c["message"]
                              for c in parsed["checks"]),
              str(parsed["checks"])[:400])
        check("score drop: exact McNemar p = 0.0625 for 5 flips",
              abs(parsed["metrics"]["tb2"]["p"] - 0.0625) < 1e-9, str(parsed["metrics"]["tb2"]))
        check("score drop: signal cells still emit CONFIRM_NEEDED alongside the FAIL",
              any(c["level"] == "CONFIRM_NEEDED" for c in parsed["checks"])
              and parsed["status"] == "FAIL", parsed["status"])

    # --- refusals (exit 2) ---------------------------------------------------
    core, auth = cand_pass_trials()
    res = ws.gate(core, auth, core_label="ref-effort-000003-3",
                  core_kw={"effort": "high"}, auth_kw={"effort": "high"})
    check("effort mismatch vs baseline → exit 2",
          res["rc"] == 2 and "effort differs from baseline" in res["stderr"],
          f"{res['rc']} {res['stderr']}")

    core, auth = cand_pass_trials()
    res = ws.gate(core, auth, core_label="ref-web-000003-3",
                  core_kw={"web_policy": "default"}, auth_kw={"web_policy": "default"})
    check("web_policy mismatch vs baseline → exit 2",
          res["rc"] == 2 and "web_policy differs from baseline" in res["stderr"],
          f"{res['rc']} {res['stderr']}")

    core, auth = cand_pass_trials()
    res = ws.gate(core, auth, core_label="ref-model-000003-3",
                  core_kw={"model": "opencode-go/other"}, auth_kw={"model": "opencode-go/other"})
    check("model mismatch vs baseline → exit 2",
          res["rc"] == 2 and "model differs from baseline" in res["stderr"],
          f"{res['rc']} {res['stderr']}")

    core, auth = cand_pass_trials()
    res_list = ws.gate({"fix-git": [1.0] * 3, "mailman": [1.0] * 3, "pytorch-model-cli": [1.0] * 3, "other-cell": [1.0] * 3},
                       auth, core_label="ref-list2-000003-3")
    check("mismatched TB2 list → exit 2",
          res_list["rc"] == 2 and "TB2 task list differs from baseline" in res_list["stderr"],
          f"{res_list['rc']} {res_list['stderr']}")
    res_auth = ws.gate(cand_pass_trials()[0], {"goos-suffix-trap": [1.0] * 3, "casefold-relative-path": [1.0] * 3},
                       core_label="ref-list3-000003-3", auth_label="ref-auth-list-4")
    check("mismatched authored list → exit 2",
          res_auth["rc"] == 2 and "authored task list differs from baseline" in res_auth["stderr"],
          f"{res_auth['rc']} {res_auth['stderr']}")

    # schema-1 baseline refusal
    sb = Path(tempfile.mkdtemp(dir=ws.root))
    (sb / "schema1.json").write_text(json.dumps({"schema": 1, "version": "v0.9.5"}))
    core, auth = cand_pass_trials()
    res = ws.gate(core, auth, core_label="ref-schema-000003-3",
                  baseline=sb / "schema1.json")
    check("schema-1 baseline → exit 2",
          res["rc"] == 2 and "baseline schema" in res["stderr"] and "schema-2" in res["stderr"],
          f"{res['rc']} {res['stderr']}")

    # pooled jobs disagreeing on policy → refusal
    pd = Path(tempfile.mkdtemp(dir=ws.root))
    core_a, auth_a = cand_pass_trials()
    j1 = make_job(pd, "cab-core-pa-20261225-000001-1", core_a, authored=False)
    j2 = make_job(pd, "cab-core-pb-20261225-000002-2", core_a, authored=False, effort="high")
    aj = make_job(pd, "cab-authored-pa-20261225-000003-3", auth_a, authored=True)
    err = io.StringIO()
    code = None
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rg.main([f"{j1}+{j2}", str(aj), "--baseline", str(ws.baseline), "--core-list", str(ws.roles)])
    except SystemExit as e:
        code = e.code
    check("pooled jobs disagreeing on effort → exit 2",
          code == 2 and "jobs disagree on effort" in err.getvalue(), f"{code} {err.getvalue()}")

    # two authored jobs → refusal
    pd2 = Path(tempfile.mkdtemp(dir=ws.root))
    j1 = make_job(pd2, "cab-core-pc-20261225-000001-1", core_a, authored=False)
    a1 = make_job(pd2, "cab-authored-pc-20261225-000002-2", auth_a, authored=True)
    a2 = make_job(pd2, "cab-authored-pd-20261225-000003-3", auth_a, authored=True)
    err = io.StringIO()
    code = None
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rg.main([str(j1), f"{a1}+{a2}", "--baseline", str(ws.baseline), "--core-list", str(ws.roles)])
    except SystemExit as e:
        code = e.code
    check("pooled authored slot → exit 2", code == 2 and "authored slot takes one" in err.getvalue(),
          f"{code} {err.getvalue()}")

    # single job → refusal
    err = io.StringIO()
    code = None
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rg.main([str(j1)])
    except SystemExit as e:
        code = e.code
    check("single job slot → exit 2", code == 2 and "exactly two slots" in err.getvalue(),
          f"{code} {err.getvalue()}")

    # different repo commits → exit 2
    core, auth = cand_pass_trials()
    res = ws.gate(core, auth, core_label="ref-commit-000003-3", auth_kw={"repo_commit": "def456"})
    check("different repo commits → exit 2",
          res["rc"] == 2 and "different repo commits" in res["stderr"], f"{res['rc']} {res['stderr']}")

    # unfinished candidate job → FAIL
    core, auth = cand_pass_trials()
    res = ws.gate(core, auth, core_label="unfinished-000003-3", auth_kw={"finished": False})
    check("unfinished job → FAIL",
          res["rc"] == 1 and res["json"]["status"] == "FAIL"
          and any("not finished" in c["message"] for c in res["json"]["checks"]),
          str(res["json"]["checks"] if res["json"] else res["stdout"][:300]))

    ws.close()

    if FAILS:
        print(f"\nFAIL {len(FAILS)}: {FAILS}")
        return 1
    print("\nPASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
