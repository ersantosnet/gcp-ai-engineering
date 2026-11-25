# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for l04_5_metadata_first_guardrails_with_knowledge_catalog."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def evaluate_catalog_gate(table_fqn: str, aspects: Mapping[str, Any]) -> dict[str, Any]:
    """Return an allow/block governance decision from Knowledge Catalog aspects.

    Requirements:
      1. Block when `allowed_for_llm` is `False`, `pii_present` is `True`,
         `classification`/`data_governance.sensitivity` is in
         `{"RESTRICTED_PII", "CONFIDENTIAL_PII", "RESTRICTED"}`, or `pii_columns` is non-empty.
      2. Return `{"table_fqn": table_fqn, "allowed": bool, "reason": str}`.
    """
    raise NotImplementedError("TODO: Implement evaluate_catalog_gate(table_fqn, aspects).")


def run_checks() -> None:
    """Verify learner catalog sensitivity evaluator."""
    evaluate_catalog_gate("adk_workshop.thelook_users_copy", {"classification": "RESTRICTED_PII"})


if __name__ == "__main__":
    run_checks()
