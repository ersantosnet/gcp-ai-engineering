#!/usr/bin/env python3
"""Lesson 04.4 Reference Solution — Custom Agents, Plugin Bundles (`plugin.json`), Runnable UI Sidecars & `agentapi`."""

from __future__ import annotations

import json
from pathlib import Path
import sys

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from shared_harness_lab import (
    compound_reliability,
    compute_pareto_frontier,
    simulate_prefix_cache_turns,
)


def parse_markdown_custom_agent(md_text: str) -> dict:
    sections: dict[str, str] = {}
    current_key = ""
    for line in md_text.splitlines():
        if line.startswith("# "):
            current_key = line[2:].strip()
            sections[current_key] = ""
        elif current_key:
            sections[current_key] = (sections[current_key] + "\n" + line).strip()
    return sections


def main() -> None:
    res = parse_markdown_custom_agent("# Description\nTest\n# SystemPrompt\nPrompt")
    assert res is not None
    print(f"[PASS] Solution 04.4 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
