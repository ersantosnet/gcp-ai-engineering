#!/usr/bin/env python3
"""Lesson 03.3 — Filter Version Pinning (`STABLE` vs `LATEST`) & Bidirectional Streaming (`BUFFERED` vs `REALTIME`) — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `compare_buffered_vs_realtime_streaming()` on a 3-chunk split injection and verify version pinning (`STABLE` vs `LATEST`).
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def compare_buffered_vs_realtime_streaming() -> Dict[str, object]:
    """TODO: Implement `compare_buffered_vs_realtime_streaming` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement compare_buffered_vs_realtime_streaming() in 03_03_filter_version_pinning_and_streaming/exercise.py")


if __name__ == "__main__":
    print(compare_buffered_vs_realtime_streaming())
