#!/usr/bin/env python3
"""Lesson 02.1 — Prompt Injection, Jailbreak & Multi-Language Detection (`< 3 Words` Rule) — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `verify_multilang_and_three_word_rule()` to confirm `PI-007` is caught when `enable_multi_language_detection=True` and that 2-word `PI-010` returns `NO_MATCH_FOUND`.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def verify_multilang_and_three_word_rule() -> Dict[str, object]:
    """TODO: Implement `verify_multilang_and_three_word_rule` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement verify_multilang_and_three_word_rule() in 02_01_prompt_injection_jailbreak_and_multilang/exercise.py")


if __name__ == "__main__":
    print(verify_multilang_and_three_word_rule())
