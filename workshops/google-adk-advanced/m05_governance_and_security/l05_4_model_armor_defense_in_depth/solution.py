# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l05_4: Regional Model Armor template URIs and ByteDataItem bounds."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from adk_lab.offline import activate_offline_mode, is_offline_mode

MIN_BYTE_DATA = 69
MAX_BYTE_DATA = 4 * 1024 * 1024


def validate_byte_data_bounds(data: bytes, byte_data_type: str, location: str) -> dict[str, object]:
    """Validate Model Armor ByteDataItem size (69 B..4 MB) and IMAGE Preview us/eu regional constraint."""
    size = len(data)
    dtype = byte_data_type.strip().upper()
    loc = location.strip().lower()
    if size > MAX_BYTE_DATA:
        raise ValueError(f"ByteDataItem size {size} exceeds 4 MB ({MAX_BYTE_DATA} B) limit.")
    if dtype == "IMAGE" and not loc.startswith(("us", "eu")):
        raise ValueError(f"Preview IMAGE ByteDataItem screening is supported only in us/eu regions, got {location!r}.")
    return {"screenable": size >= MIN_BYTE_DATA, "size_bytes": size, "byte_data_type": dtype}


def build_regional_template_name(project_id: str, location: str, template_id: str) -> str:
    """Return a validated regional Model Armor template resource name (rejecting 'global')."""
    proj, loc, tpl = project_id.strip(), location.strip(), template_id.strip()
    if not proj or not loc or not tpl:
        raise ValueError("project_id, location, and template_id must all be non-empty.")
    if loc.lower() == "global":
        raise ValueError("Model Armor templates require a regional REP endpoint (e.g., us-central1), never 'global'.")
    return f"projects/{proj}/locations/{loc}/templates/{tpl}"


def run_checks(offline: bool = True) -> None:
    res = validate_byte_data_bounds(b"A" * 128, "IMAGE", "us-central1")
    assert res == {"screenable": True, "size_bytes": 128, "byte_data_type": "IMAGE"}
    small = validate_byte_data_bounds(b"tiny", "PLAINTEXT_UTF8", "us-central1")
    assert small["screenable"] is False
    for fn, args in [
        (validate_byte_data_bounds, (b"A" * (MAX_BYTE_DATA + 1), "PLAINTEXT_UTF8", "us-central1")),
        (validate_byte_data_bounds, (b"A" * 128, "IMAGE", "asia-northeast1")),
        (build_regional_template_name, ("my-project-id", "global", "bad-tpl")),
    ]:
        try:
            fn(*args)  # type: ignore[operator]
        except ValueError:
            continue
        raise AssertionError(f"Expected ValueError for {fn.__name__}{args}")
    tpl = build_regional_template_name("my-project-id", "us-central1", "adk-thelook-armor-v1")
    assert tpl == "projects/my-project-id/locations/us-central1/templates/adk-thelook-armor-v1"
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l05_4 solution checks passed: template={tpl}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l05_4 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    activate_offline_mode(True)
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
