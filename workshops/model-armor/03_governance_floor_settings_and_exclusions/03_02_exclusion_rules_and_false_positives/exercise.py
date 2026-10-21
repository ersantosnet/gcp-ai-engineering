#!/usr/bin/env python3
"""Lesson 03.2 — Exclusion Rules (`WordList` & `RegexRule`) for Eliminating False Positives — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `configure_and_test_exclusion_rules()` to allowlist `EX-001` (via `WordList`) and `EX-002` (via `RegexRule`) while still blocking `PI-001`.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def configure_and_test_exclusion_rules() -> Dict[str, object]:
    """TODO: Implement `configure_and_test_exclusion_rules` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement configure_and_test_exclusion_rules() in 03_02_exclusion_rules_and_false_positives/exercise.py")


if __name__ == "__main__":
    print(configure_and_test_exclusion_rules())
