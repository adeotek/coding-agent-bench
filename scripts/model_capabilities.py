#!/usr/bin/env python3
"""Pre-flight model capability parity check for ``bench.sh doctor`` (non-fatal).

Reads one provider ``/models`` payload (stdin or ``--payload PATH``) and
prints what the catalog publishes for the configured model plus what each
bench arm will make of it.

The asymmetry this exists to surface: OpenCode, Pi and Hermes have no
client-side vision gate — image content blocks reach the provider, so a model
the catalog lists with ``modalities.input`` entries like ``image/jpeg`` is
vision-capable there. moca discovers its own ``SupportsVision`` from the same
payload: it matches the literal ``"image"`` token in ``modalities.input`` (not
the ``image/*`` MIME subtypes) or a true ``capabilities.input.image`` /
``capabilities.image_input`` flag. A catalog that publishes only MIME entries
therefore reads as vision-capable to the catalog while moca runs with
``SupportsVision=false`` — a capability mismatch that shows up as a large
token gap on image-bearing tasks. Non-fatal: this reports, it never gates.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

ARMS_WITHOUT_CLIENT_GATE = ("opencode", "pi", "hermes")


def capability_flag(value: Any) -> bool | None:
    """moca's ``capabilityFlag``: a bool or ``{supported: bool}`` → True/False/None."""
    if isinstance(value, bool):
        return value
    if isinstance(value, dict) and isinstance(value.get("supported"), bool):
        return value["supported"]
    return None


def analyse(model_id: str, payload: Any) -> dict[str, Any]:
    """Capability facts for *model_id* from one provider /models payload."""
    rows = payload.get("data") if isinstance(payload, dict) else None
    row = None
    if isinstance(rows, list):
        row = next(
            (m for m in rows if isinstance(m, dict) and m.get("id") == model_id),
            None,
        )
    if row is None:
        return {"model": model_id, "found": False}
    modalities = row.get("modalities") if isinstance(row.get("modalities"), dict) else {}
    raw_inputs = modalities.get("input")
    inputs = [x for x in raw_inputs if isinstance(x, str)] if isinstance(raw_inputs, list) else []
    caps = row.get("capabilities") if isinstance(row.get("capabilities"), dict) else {}
    cap_input = caps.get("input") if isinstance(caps.get("input"), dict) else {}

    vision = any(x == "image" or x.startswith("image/") for x in inputs)
    moca_flags = [
        capability_flag(cap_input.get("image")),
        capability_flag(caps.get("image_input")),
    ]
    moca_vision = ("image" in inputs) or any(flag is True for flag in moca_flags)
    arms = {arm: vision for arm in ARMS_WITHOUT_CLIENT_GATE}
    arms["moca"] = moca_vision
    return {
        "model": model_id,
        "found": True,
        "input_modalities": inputs,
        "vision_capable": vision,
        "moca_vision": moca_vision,
        "arms": arms,
        "mismatch": moca_vision != vision,
    }


def report_lines(info: dict[str, Any]) -> list[str]:
    model = info.get("model", "?")
    if not info.get("found"):
        return [f"WARN: {model} is not listed in the provider catalog payload — capability parity unverified"]
    inputs = info.get("input_modalities") or []
    listed = ", ".join(inputs) if inputs else "(none published)"
    vision = bool(info.get("vision_capable"))
    moca = bool(info.get("moca_vision"))
    lines = [
        f"catalog: {model} modalities.input = {listed} → {'vision-capable' if vision else 'text-only'}"
    ]
    lines.append(
        "  opencode / pi / hermes: "
        + ("image inputs reach the provider (no client-side gate)" if vision else "model publishes no image input")
    )
    lines.append(
        "  moca: SupportsVision="
        + ("true" if moca else "false")
        + " on this payload (matches literal \"image\" in modalities.input, "
        "or capabilities.input.image / capabilities.image_input)"
    )
    if info.get("mismatch"):
        if vision and not moca:
            lines.append(
                "WARN: capability mismatch — the catalog advertises image inputs (image/* MIME entries do not "
                "match moca's literal \"image\" check), so moca will run without vision while OpenCode, Pi and "
                "Hermes can use it; image-bearing tasks will diverge in tokens and correctness."
            )
        else:
            lines.append(
                "WARN: capability mismatch — moca advertises vision where the catalog lists no image input."
            )
    elif vision:
        lines.append("OK: all four arms read the same vision capability from this payload")
    else:
        lines.append("OK: text-only model — no vision capability to diverge on")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", required=True, help="bare model id listed by the provider catalog")
    parser.add_argument("--payload", help="path to a saved /models JSON payload (default: stdin)")
    opts = parser.parse_args()
    try:
        text = open(opts.payload, encoding="utf-8").read() if opts.payload else sys.stdin.read()
        payload = json.loads(text)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"WARN: could not read the model catalog payload ({exc}) — capability parity unverified")
        return 2
    info = analyse(opts.model, payload)
    print("\n".join(report_lines(info)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
