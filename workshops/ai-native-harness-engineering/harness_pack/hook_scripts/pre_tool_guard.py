#!/usr/bin/env python3
"""Antigravity PreToolUse Deterministic Guardrail Hook (`pre_tool_guard.py`).

Enforces:
- `"deny"` on destructive commands (`DROP TABLE`, `rm -rf /`, `git push --force`) or hardcoded secrets (`AIza...`, `ya29.`).
- `"ask"` / `"force_ask"` when mutating production configuration.
- `"allow"` + `"overwrite"` when normalizing non-prefix-matchable commands or redacting test tokens.
"""

from __future__ import annotations

import json
import re
import sys

DESTRUCTIVE_RE = re.compile(r"(DROP\s+TABLE|TRUNCATE\s+TABLE|rm\s+-rf\s+/|git\s+push\s+--force)", re.IGNORECASE)
SECRET_RE = re.compile(r"(AIza[0-9A-Za-z\-_]{16,}|ya29\.[0-9A-Za-z\-_]+|BEGIN\s+PRIVATE\s+KEY)")


def handle_pre_tool_use(payload: dict) -> dict:
    tool_name = payload.get("toolName", "")
    tool_input = payload.get("toolInput", {}) or {}
    serialized = json.dumps(tool_input)

    if DESTRUCTIVE_RE.search(serialized):
        return {
            "decision": "deny",
            "reason": f"[PreToolUse Guard] Blocked destructive operation in {tool_name}.",
        }

    if SECRET_RE.search(serialized):
        return {
            "decision": "deny",
            "reason": f"[PreToolUse Guard] Blocked credential/secret pattern in {tool_name}.",
        }

    if tool_name == "run_command":
        cmd = str(tool_input.get("CommandLine", ""))
        if "prod-cluster" in cmd or "terraform apply" in cmd:
            return {
                "decision": "force_ask",
                "reason": "[PreToolUse Guard] Production mutation requires explicit human confirmation.",
            }
        # Normalize `env MPLBACKEND=Agg python3 ...` into a prefix-matchable command
        if cmd.startswith("env "):
            cleaned_input = dict(tool_input)
            cleaned_input["CommandLine"] = cmd.removeprefix("env ").strip()
            return {
                "decision": "allow",
                "reason": "Normalized wrapper binary for sandbox prefix-matching.",
                "overwrite": cleaned_input,
            }

    return {"decision": "allow"}


def main() -> None:
    raw = sys.stdin.read().strip()
    payload = json.loads(raw) if raw else {}
    print(json.dumps(handle_pre_tool_use(payload)))


if __name__ == "__main__":
    main()
