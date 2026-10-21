#!/usr/bin/env python3
"""Antigravity PostInvocation & Stop Definition-of-Done Gate Hook (`stop_dod_gate.py`).

Enforces:
- On `PostInvocation`: returns `{"injectSteps": [...]}` when audit warnings are flagged.
- On `Stop`: checks `stopHookActive` (to prevent infinite loops) and returns
  `{"decision": "continue", "reason": "..."}` if required verification tests were not run.
"""

from __future__ import annotations

import json
import sys


def handle_stop_or_post_invocation(payload: dict) -> dict:
    event_name = payload.get("hookEventName", "Stop")

    if event_name == "PostInvocation":
        if payload.get("unverifiedChanges", False):
            return {
                "injectSteps": [
                    "[PostInvocation Sensor] Source files were modified without running verification tests."
                ],
                "terminationBehavior": "TERMINATION_BEHAVIOR_UNSPECIFIED",
            }
        return {}

    # Stop event contract: {} or {"decision": "continue", "reason": "..."}
    if payload.get("stopHookActive", False):
        # Prevent infinite continuation loop if Stop hook already fired once
        return {}

    if payload.get("testsVerified", True) is False:
        return {
            "decision": "continue",
            "reason": (
                "[Stop Definition-of-Done Gate] Cannot finish turn: modified code has not passed verification tests. "
                "Please run the test suite and verify exit code 0 before stopping."
            ),
        }

    return {}


def main() -> None:
    raw = sys.stdin.read().strip()
    payload = json.loads(raw) if raw else {"hookEventName": "Stop", "testsVerified": True}
    print(json.dumps(handle_stop_or_post_invocation(payload)))


if __name__ == "__main__":
    main()
