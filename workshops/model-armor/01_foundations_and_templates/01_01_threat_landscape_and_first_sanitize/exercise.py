#!/usr/bin/env python3
"""Lesson 01.1 — The GenAI Threat Landscape & Your First `sanitizeUserPrompt` Call — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `screen_prompt_and_prove_regional_endpoint()` to block `PI-001`, allow `BEN-001`, and verify that calling the global endpoint raises `PermissionDenied`.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def screen_prompt_and_prove_regional_endpoint() -> Dict[str, object]:
    """TODO: Implement `screen_prompt_and_prove_regional_endpoint` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement screen_prompt_and_prove_regional_endpoint() in 01_01_threat_landscape_and_first_sanitize/exercise.py")


if __name__ == "__main__":
    print(screen_prompt_and_prove_regional_endpoint())
