#!/usr/bin/env python3
"""Antigravity SessionStart & PreInvocation Hook (`session_context_primer.py`).

Reads protojson camelCase event from `stdin` and outputs a spec-valid
`{"injectSteps": [...], "terminationBehavior": ...}` response on `stdout`.
"""

from __future__ import annotations

import json
import sys


def handle_event(payload: dict) -> dict:
    event_name = payload.get("hookEventName", "SessionStart")
    cwd = payload.get("cwd", "/workspace")
    if event_name == "SessionStart":
        msg = (
            f"[Harness Guide — SessionStart] Workspace='{cwd}' | "
            "Rule Budget <= 20,000 tokens | Zero-Secrets Policy Active."
        )
    else:
        turn_idx = payload.get("turnIndex", 1)
        msg = (
            f"[Harness Guide — PreInvocation Turn {turn_idx}] "
            "Prefer deterministic DAG Workflows or Progressive Skills before eager tool loops."
        )
    return {
        "injectSteps": [msg],
        "terminationBehavior": "TERMINATION_BEHAVIOR_UNSPECIFIED",
    }


def main() -> None:
    raw = sys.stdin.read().strip()
    payload = json.loads(raw) if raw else {"hookEventName": "SessionStart"}
    print(json.dumps(handle_event(payload)))


if __name__ == "__main__":
    main()
