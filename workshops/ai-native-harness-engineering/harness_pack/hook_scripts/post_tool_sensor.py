#!/usr/bin/env python3
"""Antigravity PostToolUse Feedback Sensor Hook (`post_tool_sensor.py`).

Per the Antigravity `hooks.md` contract, `PostToolUse` returns either `{}` (preserve
original tool output) or `{"overwriteResult": "..."}` (never `injectSteps`).
"""

from __future__ import annotations

import ast
import json
import re
import sys

BLOCKING_ALERT_RE = re.compile(r"\b(?:window\.)?(?:alert|confirm|prompt)\s*\(")


def handle_post_tool_use(payload: dict) -> dict:
    tool_name = payload.get("toolName", "")
    tool_input = payload.get("toolInput", {}) or {}
    tool_response = str(payload.get("toolResponse", ""))

    if tool_name in {"write_file", "edit_file"}:
        path = str(tool_input.get("Path", ""))
        content = str(tool_input.get("Content") or tool_input.get("Replacement") or "")

        if path.endswith((".html", ".js", ".ts", ".tsx")) and BLOCKING_ALERT_RE.search(content):
            return {
                "overwriteResult": (
                    f"{tool_response}\n[PostToolUse Sensor FAILURE] Detected prohibited browser blocking dialog "
                    f"(alert/confirm/prompt) in {path}. Remediation: Replace with <dialog> modal or role='status' toast."
                )
            }

        if path.endswith(".py") and content.strip():
            try:
                ast.parse(content)
            except SyntaxError as exc:
                return {
                    "overwriteResult": (
                        f"{tool_response}\n[PostToolUse AST Sensor FAILURE] SyntaxError in {path}:{exc.lineno}: {exc.msg}. "
                        "Remediation: Fix the Python syntax error before proceeding."
                    )
                }

    return {}


def main() -> None:
    raw = sys.stdin.read().strip()
    payload = json.loads(raw) if raw else {}
    print(json.dumps(handle_post_tool_use(payload)))


if __name__ == "__main__":
    main()
