#!/usr/bin/env python3
"""Lesson 05.3 — Protecting Google Cloud MCP Servers (`McpServerFloorSetting` & BigQuery Tool Poisoning) — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `configure_mcp_floor_and_screen_row()` to configure `McpServerFloorSetting` for `bigquery.googleapis.com` and block the poisoned BigQuery MCP response (`MCP-001`).
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def configure_mcp_floor_and_screen_row() -> Dict[str, object]:
    """TODO: Implement `configure_mcp_floor_and_screen_row` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement configure_mcp_floor_and_screen_row() in 05_03_mcp_google_cloud_servers_protection/exercise.py")


if __name__ == "__main__":
    print(configure_mcp_floor_and_screen_row())
