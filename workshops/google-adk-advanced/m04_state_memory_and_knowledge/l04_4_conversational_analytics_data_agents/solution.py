# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l04_4: Read-only DataAgentToolConfig guardrails."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from adk_lab.offline import activate_offline_mode, is_offline_mode
from google.adk.tools.data_agent.config import DataAgentToolConfig


def build_readonly_data_agent_config(location: str, *, max_rows: int = 50) -> DataAgentToolConfig:
    """Return a validated, strictly read-only `DataAgentToolConfig`."""
    clean_loc = location.strip()
    if not clean_loc or clean_loc.lower() == "global":
        raise ValueError("location must be a non-empty regional value (e.g., us-central1), not 'global'.")
    if not (1 <= max_rows <= 500):
        raise ValueError(f"max_rows must be within 1..500, got {max_rows}.")
    return DataAgentToolConfig(
        max_query_result_rows=max_rows,
        enable_data_agent_modification=False,
        location=clean_loc,
    )


def run_checks(offline: bool = True) -> None:
    cfg = build_readonly_data_agent_config("us-central1", max_rows=50)
    assert cfg.enable_data_agent_modification is False
    assert cfg.max_query_result_rows == 50
    assert cfg.location == "us-central1"
    for bad_loc, bad_rows in [("global", 50), ("us-central1", 0), ("us-central1", 501)]:
        try:
            build_readonly_data_agent_config(bad_loc, max_rows=bad_rows)
        except ValueError:
            continue
        raise AssertionError(f"Expected ValueError for location={bad_loc!r}, max_rows={bad_rows}")
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l04_4 solution checks passed: location={cfg.location}, max_rows={cfg.max_query_result_rows}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l04_4 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    activate_offline_mode(True)
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
