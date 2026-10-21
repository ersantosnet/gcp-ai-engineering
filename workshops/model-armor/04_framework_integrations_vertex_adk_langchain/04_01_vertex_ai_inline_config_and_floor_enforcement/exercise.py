#!/usr/bin/env python3
"""Lesson 04.1 — Vertex AI Gemini Integration: Inline `ModelArmorConfig` vs. `AiPlatformFloorSetting` — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `verify_vertex_inline_and_floor_config()` to test inline `ModelArmorConfig` blocking (`finish_reason == 'MODEL_ARMOR'`) and configure `AiPlatformFloorSetting`.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def verify_vertex_inline_and_floor_config() -> Dict[str, object]:
    """TODO: Implement `verify_vertex_inline_and_floor_config` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement verify_vertex_inline_and_floor_config() in 04_01_vertex_ai_inline_config_and_floor_enforcement/exercise.py")


if __name__ == "__main__":
    print(verify_vertex_inline_and_floor_config())
