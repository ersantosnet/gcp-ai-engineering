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

_APPROVED = frozenset({"PUBLIC", "INTERNAL"})


def evaluate_catalog_gate(table_fqn: str, aspects: Mapping[str, Any]) -> dict[str, Any]:
    """Evaluate Knowledge Catalog sensitivity aspects before querying BigQuery."""
    if not isinstance(aspects, Mapping):
        return {"table_fqn": table_fqn, "allowed": False, "reason": "invalid_aspects"}
    allowed_flag = aspects.get("data_governance.allowed_for_llm")
    if (
        allowed_flag is not None
        and allowed_flag is not True
        and not (isinstance(allowed_flag, str) and allowed_flag.strip().lower() == "true")
    ):
        return {"table_fqn": table_fqn, "allowed": False, "reason": "allowed_for_llm=False"}
    if bool(aspects.get("data_governance.pii_present")):
        return {"table_fqn": table_fqn, "allowed": False, "reason": "pii_present=True"}
    raw_levels = [
        v
        for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
        if v is not None
    ]
    if not raw_levels:
        return {"table_fqn": table_fqn, "allowed": False, "reason": "classification=MISSING"}
    for raw_level in raw_levels:
        if not isinstance(raw_level, str):
            return {"table_fqn": table_fqn, "allowed": False, "reason": "classification=INVALID"}
        level = raw_level.strip().upper()
        if level not in _APPROVED:
            return {
                "table_fqn": table_fqn,
                "allowed": False,
                "reason": f"classification={level or 'MISSING'}",
            }
    if str(aspects.get("pii_columns") or "").strip():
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
    assert evaluate_catalog_gate("adk_workshop.empty_aspect", {})["allowed"] is False
    assert evaluate_catalog_gate("adk_workshop.pii_table", {"classification": "pii"})["allowed"] is False
    assert evaluate_catalog_gate("adk_workshop.conf_table", {"classification": "CONFIDENTIAL"})["allowed"] is False
    assert (
        evaluate_catalog_gate(
            "adk_workshop.public_table", {"classification": "PUBLIC", "pii_columns": None}
        )["allowed"]
        is True
    )
    print("[offline] l04_5 solution checks passed (users and untagged blocked, orders allowed).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
