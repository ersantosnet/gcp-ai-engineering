# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l07_2: Stage 3 Capstone — TheLook Governed Data Agent.

Implement all 5 capstone governance functions below, then grade your work with:
    uv run --directory workshops/google-adk-advanced python \
        m07_quality_and_capstone/l07_2_capstone_governed_data_agent/grade.py --offline --target exercise
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def validate_capstone_sql_readonly(sql: str) -> bool:
    """Return True iff `sql` is a read-only SELECT/WITH query referencing allowlisted TheLook tables.

    TODO:
      1. Reject empty SQL, multi-statement semicolons, and DML/DDL keywords
         (INSERT, UPDATE, DELETE, DROP, TRUNCATE, MERGE, ALTER, CREATE).
      2. Require queries to reference `bigquery-public-data.thelook_ecommerce` or `adk_workshop`.
    """
    raise NotImplementedError("TODO: Implement validate_capstone_sql_readonly in l07_2/exercise.py")


def deidentify_tool_output_with_dlp(payload: dict[str, Any], dlp_client: Any) -> dict[str, Any]:
    """Mask PII inside `payload` using `dlp_client` BEFORE Regional Model Armor screens tool output.

    TODO:
      1. Serialize `payload` to JSON and call `dlp_client.deidentify_text(...)`.
      2. Return `{"redacted_payload": ..., "dlp_findings": ..., "order_rule": "dlp_before_model_armor_repo_rule"}`.
    """
    raise NotImplementedError("TODO: Implement deidentify_tool_output_with_dlp in l07_2/exercise.py")


def validate_byte_data_attachment(data: bytes, byte_data_type: str, location: str) -> dict[str, Any]:
    """Validate Model Armor ByteDataItem limits (69 B <= len <= 4 MB; IMAGE Preview us/eu only).

    TODO: Raise ValueError on out-of-range sizes or non-us/eu IMAGE locations; return summary dict otherwise.
    """
    raise NotImplementedError("TODO: Implement validate_byte_data_attachment in l07_2/exercise.py")


def validate_governance_manifests(manifests_dir: Path) -> dict[str, Any]:
    """Validate all Preview governance manifests in `infra/manifests/` against hard platform limits.

    TODO:
      1. Verify `agent_engine_identity_config.json` sets `identity_type == "AGENT_IDENTITY"`.
      2. Verify `agent_gateway_ingress.yaml` has `<= 1` `CONTENT_AUTHZ` policy.
      3. Verify `agent_gateway_egress.yaml` has `<= 4` custom authz policies and `ext_proc` `FULL_DUPLEX_STREAMED`.
      4. Verify `semantic_governance_policy.yaml` uses NLC-only `DRY_RUN` with zero CEL expressions.
    """
    raise NotImplementedError("TODO: Implement validate_governance_manifests in l07_2/exercise.py")


def run_governed_capstone_cycle(*, offline: bool = True) -> dict[str, Any]:
    """Execute the Stage 3 Capstone ADK App across injection-block + DLP-masked tool + Memory Bank recall.

    TODO: Build the real `App` via `build_capstone_app(...)`, run it with `InMemoryRunner`, and return
    a dictionary with `app_name`, `injection_blocked`, `dlp_masked`, `dlp_order_rule`, `memory_loaded`, and `final_text`.
    """
    raise NotImplementedError("TODO: Implement run_governed_capstone_cycle in l07_2/exercise.py")


if __name__ == "__main__":
    validate_capstone_sql_readonly("SELECT COUNT(*) FROM `bigquery-public-data.thelook_ecommerce.orders`")
