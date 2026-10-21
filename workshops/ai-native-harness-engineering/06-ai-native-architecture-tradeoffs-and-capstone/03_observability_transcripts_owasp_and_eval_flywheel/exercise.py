#!/usr/bin/env python3
"""Lesson 06.3 Exercise — Transcript Auditing (`transcript.jsonl`), OpenTelemetry Spans & OWASP Agentic Gates."""

from __future__ import annotations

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
    """TODO: Return step_index values that have a non-empty 'truncated_fields' list."""
    raise NotImplementedError("TODO: Inspect transcript.jsonl steps for truncated_fields.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    find_truncated_transcript_steps([{"step_index": 1, "truncated_fields": ["thinking"]}])


if __name__ == "__main__":
    main()
