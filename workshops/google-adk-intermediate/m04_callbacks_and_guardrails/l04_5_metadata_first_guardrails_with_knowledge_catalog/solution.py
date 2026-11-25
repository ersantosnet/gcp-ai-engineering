# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for l04_5_metadata_first_guardrails_with_knowledge_catalog."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.fakes import FakeKnowledgeCatalogClient
from adk_lab.offline import is_offline_mode, offline_mode_context

_RESTRICTED = frozenset({"RESTRICTED_PII", "CONFIDENTIAL_PII", "RESTRICTED", "UNKNOWN"})


def evaluate_catalog_gate(table_fqn: str, aspects: Mapping[str, Any]) -> dict[str, Any]:
    """Evaluate Knowledge Catalog sensitivity aspects before querying BigQuery."""
    if aspects.get("data_governance.allowed_for_llm") is False:
        return {"table_fqn": table_fqn, "allowed": False, "reason": "allowed_for_llm=False"}
    if bool(aspects.get("data_governance.pii_present")):
        return {"table_fqn": table_fqn, "allowed": False, "reason": "pii_present=True"}
    level = str(
        aspects.get("classification") or aspects.get("data_governance.sensitivity") or ""
    ).upper()
    if level in _RESTRICTED:
        return {"table_fqn": table_fqn, "allowed": False, "reason": f"classification={level}"}
    if str(aspects.get("pii_columns", "")).strip():
        return {"table_fqn": table_fqn, "allowed": False, "reason": "pii_columns_present"}
    return {"table_fqn": table_fqn, "allowed": True, "reason": "approved_internal_or_public"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l04_5 solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()

    with offline_mode_context(True):
        catalog = FakeKnowledgeCatalogClient(project=cfg.project_id)
        users_verdict = evaluate_catalog_gate(
            "adk_workshop.thelook_users_copy",
            catalog.get_entry_aspects("adk_workshop.thelook_users_copy"),
        )
        orders_verdict = evaluate_catalog_gate(
            "adk_workshop.thelook_orders_copy",
            catalog.get_entry_aspects("adk_workshop.thelook_orders_copy"),
        )
    assert users_verdict["allowed"] is False
    assert orders_verdict["allowed"] is True
    # Also test live Dataplex aspect field schema (classification + pii_columns) and UNKNOWN fail-closed
    live_shape = evaluate_catalog_gate(
        "adk_workshop.thelook_users_copy",
        {"classification": "RESTRICTED_PII", "pii_columns": "email,first_name,last_name"},
    )
    assert live_shape["allowed"] is False
    untagged = evaluate_catalog_gate(
        "adk_workshop.untagged_table",
        {"classification": "UNKNOWN", "pii_columns": ""},
    )
    assert untagged["allowed"] is False
    print("[offline] l04_5 solution checks passed (users and untagged blocked, orders allowed).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
