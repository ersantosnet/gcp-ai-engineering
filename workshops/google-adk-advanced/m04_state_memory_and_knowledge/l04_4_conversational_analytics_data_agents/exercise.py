# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l04_4: Read-only DataAgentToolConfig guardrails."""

from __future__ import annotations

from google.adk.tools.data_agent.config import DataAgentToolConfig


def build_readonly_data_agent_config(location: str, *, max_rows: int = 50) -> DataAgentToolConfig:
    """Build a strictly read-only `DataAgentToolConfig`.

    TODO:
      1. Validate `location` is non-empty and not `"global"` (raise `ValueError`).
      2. Validate `1 <= max_rows <= 500` (raise `ValueError` otherwise).
      3. Return `DataAgentToolConfig(max_query_result_rows=max_rows, enable_data_agent_modification=False, location=location.strip())`.
    """
    raise NotImplementedError("TODO: Implement build_readonly_data_agent_config in l04_4/exercise.py")


def run_checks() -> None:
    cfg = build_readonly_data_agent_config("us-central1", max_rows=50)
    assert cfg.enable_data_agent_modification is False
    assert cfg.max_query_result_rows == 50
    assert cfg.location == "us-central1"


if __name__ == "__main__":
    run_checks()
