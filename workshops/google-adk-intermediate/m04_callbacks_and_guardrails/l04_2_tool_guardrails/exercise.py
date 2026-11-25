# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for l04_2_tool_guardrails."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def validate_readonly_sql(sql: str, allowed_datasets: Sequence[str]) -> tuple[bool, str]:
    """Return `(True, 'ok')` only if `sql` is read-only and references only `allowed_datasets`.

    Return `(False, reason)` when `sql` contains any mutating verb (`INSERT`, `UPDATE`,
    `DELETE`, `DROP`, `TRUNCATE`, `MERGE`, `ALTER`, `CREATE`) or references a qualified
    table outside `allowed_datasets`.
    """
    raise NotImplementedError("TODO: Implement validate_readonly_sql(sql, allowed_datasets).")


def redact_tool_payload(payload: dict[str, Any], dlp_client: Any) -> dict[str, Any]:
    """De-identify PII inside `payload` via `dlp_client.deidentify_text(...)`.

    Return `{"redacted_text": ..., "findings_count": ..., "dlp_masked": bool}`.
    """
    raise NotImplementedError("TODO: Implement redact_tool_payload(payload, dlp_client).")


def run_checks() -> None:
    """Verify learner guardrail helpers."""
    validate_readonly_sql("SELECT * FROM adk_workshop.thelook_orders_copy LIMIT 5", ("adk_workshop",))


if __name__ == "__main__":
    run_checks()
