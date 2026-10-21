#!/usr/bin/env python3
"""Lesson 05.2 — Agent Gateway & Cloud Networking Integration (Zero-Code Perimeter Enforcement) — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `simulate_agent_gateway_callout()` on `COMBO-001` and return the list of all filters that reported `MATCH_FOUND` in a single pass.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def simulate_agent_gateway_callout() -> Dict[str, object]:
    """TODO: Implement `simulate_agent_gateway_callout` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement simulate_agent_gateway_callout() in 05_02_agent_gateway_and_networking/exercise.py")


if __name__ == "__main__":
    print(simulate_agent_gateway_callout())
