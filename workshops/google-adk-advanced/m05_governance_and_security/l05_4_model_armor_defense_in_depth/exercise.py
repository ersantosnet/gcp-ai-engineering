# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l05_4: Regional Model Armor template URIs and ByteDataItem bounds."""

from __future__ import annotations


def validate_byte_data_bounds(data: bytes, byte_data_type: str, location: str) -> dict[str, object]:
    """Validate Model Armor `ByteDataItem` payload size (`69 B <= size <= 4 MB`) and IMAGE region.

    TODO:
      1. Raise `ValueError` if `len(data) > 4 * 1024 * 1024` (4 MB limit).
      2. If `byte_data_type.upper() == "IMAGE"`, require `location.lower().startswith(("us", "eu"))`
         (Preview IMAGE screening is limited to US and EU endpoints; raise `ValueError` otherwise).
      3. Return `{"screenable": len(data) >= 69, "size_bytes": len(data), "byte_data_type": byte_data_type.upper()}`.
    """
    raise NotImplementedError("TODO: Implement validate_byte_data_bounds in l05_4/exercise.py")


def build_regional_template_name(project_id: str, location: str, template_id: str) -> str:
    """Build `projects/{project_id}/locations/{location}/templates/{template_id}` rejecting `"global"`.

    TODO:
      1. Validate `project_id`, `location`, and `template_id` are non-empty.
      2. Reject `location.lower() == "global"` with `ValueError` (templates use regional REP endpoints only).
      3. Return the full template resource name string.
    """
    raise NotImplementedError("TODO: Implement build_regional_template_name in l05_4/exercise.py")


def run_checks() -> None:
    res = validate_byte_data_bounds(b"A" * 128, "IMAGE", "us-central1")
    assert res["screenable"] is True
    tpl = build_regional_template_name("my-project-id", "us-central1", "adk-thelook-armor-v1")
    assert tpl == "projects/my-project-id/locations/us-central1/templates/adk-thelook-armor-v1"


if __name__ == "__main__":
    run_checks()
