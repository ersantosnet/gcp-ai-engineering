# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Stage 2 Capstone l06_1_daily_kpi_workflow."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def check_catalog_policy(table_fqn: str, aspects: Mapping[str, Any]) -> bool:
    """Return `True` if `table_fqn` is allowed for LLM queries, `False` if restricted/PII."""
    raise NotImplementedError("TODO: Implement check_catalog_policy(table_fqn, aspects).")


def check_readonly_sql(sql: str) -> bool:
    """Return `True` if `sql` contains zero mutating SQL verbs (`INSERT`/`DELETE`/`DROP`/...)."""
    raise NotImplementedError("TODO: Implement check_readonly_sql(sql).")


def mask_with_dlp(payload: Mapping[str, Any], dlp_client: Any) -> dict[str, Any]:
    """Run Cloud DLP de-identification on `payload` before synthesis or Model Armor screening.

    Return `{"redacted_text": str, "dlp_masked": bool, "findings_count": int}`.
    """
    raise NotImplementedError("TODO: Implement mask_with_dlp(payload, dlp_client).")


async def run_resumable_capstone_cycle(offline: bool = True) -> dict[str, Any]:
    """Execute the full Stage 2 resumable Workflow through Turn 1 pause and Turn 2 approval.

    Return a dict containing:
      - `confirmation_requested` (bool)
      - `confirmation_resumed` (bool)
      - `workflow_stage` (`"completed"`)
      - `catalog_blocked` (bool)
      - `dlp_masked` (bool)
      - `published_count` (int >= 1)
      - `audit_logs` (list of structured dicts containing `agent_start` and `agent_end`)
      - `last_run_duration_sec` (float >= 0.0)
    """
    raise NotImplementedError("TODO: Implement run_resumable_capstone_cycle(offline=True).")


def run_checks() -> None:
    """Verify learner Stage 2 capstone implementation."""
    check_catalog_policy("adk_workshop.thelook_orders_copy", {"classification": "INTERNAL"})


if __name__ == "__main__":
    run_checks()
