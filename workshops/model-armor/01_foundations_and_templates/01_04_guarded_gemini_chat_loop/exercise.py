#!/usr/bin/env python3
"""Lesson 01.4 — Building a Guarded Gemini Chat Loop (Explicit vs. Inline `ModelArmorConfig`) — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `run_guarded_chat_scenarios()` to test a clean turn, a blocked prompt turn, a blocked response turn, and prove that supplying `safety_settings` alongside `model_armor_config` raises `ValueError`.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def run_guarded_chat_scenarios() -> Dict[str, object]:
    """TODO: Implement `run_guarded_chat_scenarios` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement run_guarded_chat_scenarios() in 01_04_guarded_gemini_chat_loop/exercise.py")


if __name__ == "__main__":
    print(run_guarded_chat_scenarios())
