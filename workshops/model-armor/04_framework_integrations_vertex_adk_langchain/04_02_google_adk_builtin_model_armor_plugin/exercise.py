#!/usr/bin/env python3
"""Lesson 04.2 — Google ADK Integration: Built-In `ModelArmorPlugin` & `ModelArmorConfig` — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `test_adk_model_armor_plugin()` using `google.adk.integrations.model_armor.ModelArmorPlugin` to verify `before_model_callback` blocks `PI-001` and sets `custom_metadata={'model_armor_blocked': True}`.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def test_adk_model_armor_plugin() -> Dict[str, object]:
    """TODO: Implement `test_adk_model_armor_plugin` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement test_adk_model_armor_plugin() in 04_02_google_adk_builtin_model_armor_plugin/exercise.py")


if __name__ == "__main__":
    print(test_adk_model_armor_plugin())
