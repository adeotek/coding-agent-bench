#!/usr/bin/env python3
"""Unit tests for scripts/model_capabilities.py — the doctor capability parity check."""
from __future__ import annotations

import importlib.util
import json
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


def main() -> int:
    # the real zen payload shape: image/* MIME entries, no literal "image"
    zen = {"data": [row("deepseek-v4.1-flash",
                        modalities=["text", "image/jpeg", "image/png", "image/gif", "image/webp"],
                        capabilities={"tools": {"supported": True}, "reasoning": {"supported": True}})]}
    info = mc.analyse("deepseek-v4.1-flash", zen)
    check("catalog modality image/* is vision-capable", info["vision_capable"] is True, str(info))
    check("moca's literal-image discovery reads SupportsVision=false",
          info["moca_vision"] is False, str(info))
    check("the mismatch is flagged", info["mismatch"] is True, str(info))
    lines = "\n".join(mc.report_lines(info))
    check("report warns about the mismatch", "WARN: capability mismatch" in lines and "SupportsVision=false" in lines,
          lines)
    check("report lists the catalog modalities", "image/jpeg" in lines, lines)

    # a literal "image" entry (the shape moca matches)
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
        check("CLI prints the report and exits 0",
              proc.returncode == 0 and "WARN: capability mismatch" in proc.stdout,
              f"rc={proc.returncode} out={proc.stdout!r} err={proc.stderr!r}")
        bad = subprocess.run(
            [sys.executable, str(REPO / "scripts" / "model_capabilities.py"),
             "--model", "x", "--payload", str(Path(td) / "nope.json")],
            capture_output=True, text=True,
        )
        check("CLI treats an unreadable payload as a warning (exit 2)",
              bad.returncode == 2 and "WARN" in bad.stdout, f"rc={bad.returncode} {bad.stdout!r}")

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
