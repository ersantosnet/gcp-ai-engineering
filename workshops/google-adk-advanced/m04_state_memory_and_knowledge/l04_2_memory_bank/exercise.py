# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l04_2: Choosing between preload_memory and load_memory."""

from __future__ import annotations


def select_memory_tool_mode(latency_budget_ms: int, always_need_context: bool) -> str:
    """Choose `"preload_memory"` vs `"load_memory"` based on latency budget and recall needs.

    TODO:
      1. Raise `ValueError` if `latency_budget_ms <= 0`.
      2. Return `"preload_memory"` when `always_need_context` is True and `latency_budget_ms >= 200`.
      3. Otherwise return `"load_memory"` so the model fetches memories on demand.
    """
    raise NotImplementedError("TODO: Implement select_memory_tool_mode in l04_2/exercise.py")


def format_memory_scope(app_name: str, user_id: str) -> dict[str, str]:
    """Return a validated Memory Bank scope dictionary `{"app_name": ..., "user_id": ...}`.

    TODO:
      1. Strip `app_name` and `user_id`.
      2. Raise `ValueError` if either is empty or contains whitespace.
      3. Return `{"app_name": clean_app, "user_id": clean_user}`.
    """
    raise NotImplementedError("TODO: Implement format_memory_scope in l04_2/exercise.py")


def run_checks() -> None:
    assert select_memory_tool_mode(300, True) == "preload_memory"
    assert select_memory_tool_mode(120, True) == "load_memory"
    assert select_memory_tool_mode(500, False) == "load_memory"
    assert format_memory_scope("thelook_app", "analyst_01") == {
        "app_name": "thelook_app",
        "user_id": "analyst_01",
    }


if __name__ == "__main__":
    run_checks()
