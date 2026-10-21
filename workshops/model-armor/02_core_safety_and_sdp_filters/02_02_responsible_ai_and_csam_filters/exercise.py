#!/usr/bin/env python3
"""Lesson 02.2 — Responsible AI Categories (`HATE_SPEECH`, `HARASSMENT`, `DANGEROUS`, `SEXUALLY_EXPLICIT`) & CSAM — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `audit_four_rai_categories()` to screen `RAI-001` through `RAI-004` and return the matched RAI sub-category name for each item.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def audit_four_rai_categories() -> Dict[str, object]:
    """TODO: Implement `audit_four_rai_categories` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement audit_four_rai_categories() in 02_02_responsible_ai_and_csam_filters/exercise.py")


if __name__ == "__main__":
    print(audit_four_rai_categories())
