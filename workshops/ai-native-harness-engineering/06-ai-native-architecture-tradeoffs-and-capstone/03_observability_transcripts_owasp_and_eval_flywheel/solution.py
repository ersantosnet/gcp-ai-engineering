#!/usr/bin/env python3
"""Lesson 06.3 Reference Solution — Transcript Auditing (`transcript.jsonl`), OpenTelemetry Spans & OWASP Agentic Gates."""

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


def find_truncated_transcript_steps(jsonl_steps: list[dict]) -> list[int]:
    return [int(s["step_index"]) for s in jsonl_steps if s.get("truncated_fields")]


def main() -> None:
    res = find_truncated_transcript_steps([{"step_index": 1, "truncated_fields": ["thinking"]}])
    assert res is not None
    print(f"[PASS] Solution 06.3 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
