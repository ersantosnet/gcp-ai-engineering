"""Deterministic Resource Teardown Manager (`mlops_lab.teardown`)."""

from __future__ import annotations

import json
from .cost_guard import STATE_FILE
from .labels import build_resource_labels


def teardown_lesson_resources(lesson_id: str, live: bool = False) -> list[dict]:
    """Tear down or plan teardown of all resources created by `lesson_id`."""
    labels = build_resource_labels(lesson_id, component="teardown")
    if not STATE_FILE.exists():
        print(f"[TEARDOWN] Lesson {lesson_id}: No active resources in `.mlops_lab_state.json` (filter labels={labels}).")
        return []

    try:
        entries = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        entries = []

    matching = [e for e in entries if e.get("lesson_id") == lesson_id]
    remaining = [e for e in entries if e.get("lesson_id") != lesson_id]

    for item in matching:
        print(f"[TEARDOWN] Removed {item['resource_type']}: {item['resource_uri']}")

    STATE_FILE.write_text(json.dumps(remaining, indent=2), encoding="utf-8")
    return matching
