#!/usr/bin/env python3
"""Lesson 03.1 — Hierarchical Floor Settings (`Organization` → `Folder` → `Project` Minimum Baselines) — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `enforce_and_verify_project_floor_setting()` to enable a Project `FloorSetting` on the global endpoint, verify that a non-compliant template is rejected, and restore the floor setting.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def enforce_and_verify_project_floor_setting() -> Dict[str, object]:
    """TODO: Implement `enforce_and_verify_project_floor_setting` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement enforce_and_verify_project_floor_setting() in 03_01_floor_settings_hierarchy/exercise.py")


if __name__ == "__main__":
    print(enforce_and_verify_project_floor_setting())
