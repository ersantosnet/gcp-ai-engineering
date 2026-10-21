#!/usr/bin/env python3
"""Lesson 04.4 — Closing the 3 Built-In ADK Plugin Gaps: `after_tool_callback`, SDP Redaction Rewriting, & Multimodal `ByteDataItem` — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `verify_hardened_adk_guard_closes_all_three_gaps()` to prove that poisoned tool output (`PI-006`), SDP prompt rewriting (`SDP-001`), and PDF `ByteDataItem` attachments are all handled.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def verify_hardened_adk_guard_closes_all_three_gaps() -> Dict[str, object]:
    """TODO: Implement `verify_hardened_adk_guard_closes_all_three_gaps` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement verify_hardened_adk_guard_closes_all_three_gaps() in 04_04_closing_adk_plugin_gaps_after_tool_and_sdp/exercise.py")


if __name__ == "__main__":
    print(verify_hardened_adk_guard_closes_all_three_gaps())
