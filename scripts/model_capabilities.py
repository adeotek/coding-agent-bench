#!/usr/bin/env python3
"""Pre-flight model capability parity check for ``bench.sh doctor`` (non-fatal).

Reads one provider ``/models`` payload (stdin or ``--payload PATH``) and
prints what the catalog publishes for the configured model plus what each
bench arm will make of it.

The asymmetry this exists to surface: OpenCode, Pi and Hermes have no
client-side vision gate — image content blocks reach the provider, so a model
the catalog lists with ``modalities.input`` entries like ``image/jpeg`` is
vision-capable there. moca reads the same payload for its ``SupportsVision``,
and its rule depends on the pinned release: **v0.9.9+** matches the bare
``"image"`` word **or** an ``image/*`` MIME entry (``isImageModality`` in
``internal/provider/discovery.go``), while a **pre-v0.9.9** pin matches only
the literal ``"image"`` token — which read the zen catalog's MIME list as
``SupportsVision=false``, the mismatch that inflated moca's token use on the
image-bearing full-v3 cells. Both versions also accept a true
``capabilities.input.image`` / ``capabilities.image_input`` flag, and every
positive source ORs together. Non-fatal: this reports, it never gates.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

ARMS_WITHOUT_CLIENT_GATE = ("opencode", "pi", "hermes")
# Must match the renderer's MOCA_VERSION default (scripts/render_config.py);
# test/model_capabilities_test.py pins the pair together.
DEFAULT_MOCA_VERSION = "v0.9.9"
# moca v0.9.9 made its `modalities.input` parsing MIME-aware; older pins
# match only the literal "image" token.
_MIME_VISION_SINCE = (0, 9, 9)


def _version_tuple(version: str | None) -> tuple[int, int, int] | None:
    """``v0.9.9`` -> ``(0, 9, 9)``; None when the string is unparsable."""
    raw = (version or DEFAULT_MOCA_VERSION).lstrip("v")
    try:
        parts = [int(part.split("-")[0]) for part in raw.split(".")]
    except (AttributeError, TypeError, ValueError):
        return None
    if len(parts) != 3:
        return None
    return parts[0], parts[1], parts[2]


def mime_vision_supported(version: str | None) -> bool:
    """Whether the pinned release reads ``image/*`` modalities (v0.9.9+).

    An unparsable version is assumed current, like the adapter's gates.
    """
    parsed = _version_tuple(version)
    return parsed is None or parsed >= _MIME_VISION_SINCE


def capability_flag(value: Any) -> bool | None:
    """moca's ``capabilityFlag``: a bool or ``{supported: bool}`` → True/False/None."""
    if isinstance(value, bool):
        return value
    if isinstance(value, dict) and isinstance(value.get("supported"), bool):
        return value["supported"]
    return None


def analyse(model_id: str, payload: Any, moca_version: str | None = None) -> dict[str, Any]:
    """Capability facts for *model_id* from one provider /models payload."""
    version = moca_version or os.environ.get("MOCA_VERSION") or DEFAULT_MOCA_VERSION
    rows = payload.get("data") if isinstance(payload, dict) else None
    row = None
    if isinstance(rows, list):
        row = next(
            (m for m in rows if isinstance(m, dict) and m.get("id") == model_id),
            None,
        )
    if row is None:
        return {"model": model_id, "found": False, "moca_version": version}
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
    mime_aware = mime_vision_supported(version)
    moca_modalities = vision if mime_aware else ("image" in inputs)
    moca_vision = moca_modalities or any(flag is True for flag in moca_flags)
    arms = {arm: vision for arm in ARMS_WITHOUT_CLIENT_GATE}
    arms["moca"] = moca_vision
    return {
        "model": model_id,
        "found": True,
        "moca_version": version,
        "moca_mime_vision": mime_aware,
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
    version = info.get("moca_version") or DEFAULT_MOCA_VERSION
    mime_aware = bool(info.get("moca_mime_vision", True))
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
    rule = (
        'modalities.input matches "image" or an image/* MIME entry'
        if mime_aware
        else 'modalities.input matches only the literal "image" token (pre-v0.9.9)'
    )
    lines.append(
        f"  moca ({version}): SupportsVision="
        + ("true" if moca else "false")
        + f" on this payload ({rule}, "
        "or capabilities.input.image / capabilities.image_input)"
    )
    if info.get("mismatch"):
        if vision and not moca:
            detail = (
                "moca's discovery reads SupportsVision=false (no modality or capability flag it recognises)"
                if mime_aware
                else 'image/* MIME entries do not match moca\'s literal "image" check'
            )
            lines.append(
                f"WARN: capability mismatch — the catalog advertises image inputs ({detail}), "
                "so moca will run without vision while OpenCode, Pi and "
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
    parser.add_argument(
        "--moca-version",
        default=None,
        help=f"pinned moca release the arms will run (default: $MOCA_VERSION or {DEFAULT_MOCA_VERSION})",
    )
    opts = parser.parse_args()
    try:
        text = open(opts.payload, encoding="utf-8").read() if opts.payload else sys.stdin.read()
        payload = json.loads(text)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"WARN: could not read the model catalog payload ({exc}) — capability parity unverified")
        return 2
    info = analyse(opts.model, payload, opts.moca_version)
    print("\n".join(report_lines(info)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
