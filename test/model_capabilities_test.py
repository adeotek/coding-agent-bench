#!/usr/bin/env python3
"""Unit tests for scripts/model_capabilities.py — the doctor capability parity check."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("model_capabilities", REPO / "scripts" / "model_capabilities.py")
assert spec and spec.loader
mc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mc)

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'ok  ' if cond else 'FAIL'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def row(model_id: str, *, modalities: list[str] | None = None, capabilities: dict | None = None) -> dict:
    out: dict = {"id": model_id}
    if modalities is not None:
        out["modalities"] = {"input": modalities, "output": ["text"]}
    if capabilities is not None:
        out["capabilities"] = capabilities
    return out


def renderer_default_pin() -> str:
    """The moca pin the renderer emits when no knob env is set."""
    rspec = importlib.util.spec_from_file_location("render_config", REPO / "scripts" / "render_config.py")
    assert rspec and rspec.loader
    rc = importlib.util.module_from_spec(rspec)
    rspec.loader.exec_module(rc)
    knobs = ("MOCA_VERSION", "MOCA_MODE", "MOCA_MAX_STEPS", "AGENTS", "ZEN_MODEL",
             "ZEN_EFFORT", "TASK_NAMES", "TASK_FILE", "LOCAL_TASKS", "SHARD", "N_ATTEMPTS",
             "HERMES_VERSION", "HERMES_BASE_URL", "OPENCODE_VERSION", "PI_VERSION", "WEB_POLICY")
    saved = {k: os.environ.pop(k, None) for k in knobs}
    try:
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            cfg = rc.build("core")
        agent = next(a for a in cfg["agents"] if a.get("import_path") == "agents.moca:Moca")
        return agent["kwargs"]["version"]
    finally:
        for key in knobs:
            os.environ.pop(key, None)
        for key, value in saved.items():
            if value is not None:
                os.environ[key] = value


def main() -> int:
    saved_version = os.environ.pop("MOCA_VERSION", None)  # the default-version path is under test
    try:
        default_pin = renderer_default_pin()
        check("doctor default moca version matches the renderer's default pin",
              mc.DEFAULT_MOCA_VERSION == default_pin,
              f"doctor={mc.DEFAULT_MOCA_VERSION} renderer={default_pin}")

        # the real zen payload shape: image/* MIME entries, no literal "image"
        zen = {"data": [row("deepseek-v4.1-flash",
                            modalities=["text", "image/jpeg", "image/png", "image/gif", "image/webp"],
                            capabilities={"tools": {"supported": True}, "reasoning": {"supported": True}})]}
        # v0.9.9+ reads MIME modalities: all four arms agree, no warning.
        info = mc.analyse("deepseek-v4.1-flash", zen)
        check("catalog modality image/* is vision-capable", info["vision_capable"] is True, str(info))
        check("v0.9.9+ moca treats image/* MIME entries as vision",
              info["moca_vision"] is True and info["moca_mime_vision"] is True, str(info))
        check("v0.9.9+ has no mismatch", info["mismatch"] is False, str(info))
        lines = "\n".join(mc.report_lines(info))
        check("v0.9.9+ report says all four arms agree",
              "OK: all four arms read the same vision capability" in lines and "WARN" not in lines, lines)
        check("report lists the catalog modalities", "image/jpeg" in lines, lines)

        # a pre-v0.9.9 pin matched only the literal "image" token — the old mismatch.
        old = mc.analyse("deepseek-v4.1-flash", zen, "v0.9.8")
        check("pre-v0.9.9 moca's literal-image discovery reads SupportsVision=false",
              old["moca_vision"] is False and old["moca_mime_vision"] is False, str(old))
        check("pre-v0.9.9 mismatch is flagged", old["mismatch"] is True, str(old))
        old_lines = "\n".join(mc.report_lines(old))
        check("pre-v0.9.9 report warns about the mismatch",
              "WARN: capability mismatch" in old_lines and "SupportsVision=false" in old_lines, old_lines)
        check("the MIME gate: v0.9.9+ yes, v0.9.8 no, unparsable assumed current",
              mc.mime_vision_supported("v0.9.9") and mc.mime_vision_supported("0.9.9")
              and not mc.mime_vision_supported("v0.9.8")
              and mc.mime_vision_supported("garbage") and mc.mime_vision_supported(None),
              "version gate")

        # a literal "image" entry (both discovery rules match it)
        literal = {"data": [row("vision-model", modalities=["text", "image"])]}
        info2 = mc.analyse("vision-model", literal)
        check("literal 'image' is vision-capable for both catalog and moca",
              info2["vision_capable"] and info2["moca_vision"] and not info2["mismatch"], str(info2))
        check("no mismatch message when both agree", "WARN" not in "\n".join(mc.report_lines(info2)))

        # capability flag forms moca accepts
        for caps in (
            {"input": {"image": True}},
            {"input": {"image": {"supported": True}}},
            {"image_input": True},
            {"image_input": {"supported": True}},
        ):
            payload = {"data": [row("flagged", modalities=["text"], capabilities=caps)]}
            got = mc.analyse("flagged", payload)
            check(f"moca capability flag {caps} is recognised",
                  got["moca_vision"] is True and got["mismatch"] is True, str(got))
        explicit_false = {"data": [row("flagged", modalities=["text"],
                                       capabilities={"input": {"image": False}})]}
        got = mc.analyse("flagged", explicit_false)
        check("explicit capabilities.input.image=false stays false",
              got["moca_vision"] is False and got["vision_capable"] is False, str(got))

        # text-only model: no mismatch
        plain = {"data": [row("text-model", modalities=["text"])]}
        info3 = mc.analyse("text-model", plain)
        check("text-only model has no mismatch and says so",
              not info3["vision_capable"] and not info3["moca_vision"] and not info3["mismatch"]
              and "text-only model" in "\n".join(mc.report_lines(info3)), str(info3))

        # unpublished modalities / missing model
        unknown = mc.analyse("missing", {"data": [row("other", modalities=["text"])]})
        check("missing model is reported as not listed",
              unknown["found"] is False and "not listed" in "\n".join(mc.report_lines(unknown)), str(unknown))
        bare = {"data": [row("bare")]}
        info4 = mc.analyse("bare", bare)
        check("row with no modalities/capabilities is text-only with no mismatch",
              info4["found"] and not info4["vision_capable"] and not info4["mismatch"], str(info4))

        # CLI path: payload file, stdout report
        import subprocess, sys
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "models.json"
            p.write_text(json.dumps(zen))
            proc = subprocess.run(
                [sys.executable, str(REPO / "scripts" / "model_capabilities.py"),
                 "--model", "deepseek-v4.1-flash", "--payload", str(p)],
                capture_output=True, text=True,
            )
            check("CLI report at the default pin exits 0 with no mismatch",
                  proc.returncode == 0 and "WARN" not in proc.stdout
                  and "OK: all four arms read the same vision capability" in proc.stdout,
                  f"rc={proc.returncode} out={proc.stdout!r} err={proc.stderr!r}")
            old_proc = subprocess.run(
                [sys.executable, str(REPO / "scripts" / "model_capabilities.py"),
                 "--model", "deepseek-v4.1-flash", "--payload", str(p), "--moca-version", "v0.9.8"],
                capture_output=True, text=True,
            )
            check("CLI --moca-version v0.9.8 prints the literal-image mismatch WARN",
                  old_proc.returncode == 0 and "WARN: capability mismatch" in old_proc.stdout,
                  f"rc={old_proc.returncode} out={old_proc.stdout!r} err={old_proc.stderr!r}")
            bad = subprocess.run(
                [sys.executable, str(REPO / "scripts" / "model_capabilities.py"),
                 "--model", "x", "--payload", str(Path(td) / "nope.json")],
                capture_output=True, text=True,
            )
            check("CLI treats an unreadable payload as a warning (exit 2)",
                  bad.returncode == 2 and "WARN" in bad.stdout, f"rc={bad.returncode} {bad.stdout!r}")
    finally:
        if saved_version is not None:
            os.environ["MOCA_VERSION"] = saved_version

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
