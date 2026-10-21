#!/usr/bin/env python3
"""Lesson 04.3 — LangChain Integration: `ModelArmorSanitizePromptRunnable`, `ModelArmorSanitizeResponseRunnable`, & `ModelArmorMiddleware` — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `run_langchain_model_armor_pipeline()` to verify LCEL prompt blocking (`fail_open=False`), response blocking, and SDP redaction forwarding.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def run_langchain_model_armor_pipeline() -> Dict[str, object]:
    """TODO: Implement `run_langchain_model_armor_pipeline` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement run_langchain_model_armor_pipeline() in 04_03_langchain_runnables_and_middleware/exercise.py")


if __name__ == "__main__":
    print(run_langchain_model_armor_pipeline())
