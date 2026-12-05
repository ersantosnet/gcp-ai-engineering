#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 08.4 Demo: Cloud DLP v2 BEFORE Regional Model Armor & CT Orchestration.

Supports:
  --print-plan   Offline SQL rendering, AIP-122 safety config check, and CT decision matrix.
  --sql-dry-run  Live BigQuery dry-run byte estimation on governance SQL (USD 0.00 billed).
  (default)      Guarded live SQL + isolated Cloud DLP v2 -> Regional Model Armor sessions.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from pydantic import BaseModel

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.safety import (  # noqa: E402
    MODEL_ARMOR_REP_ENDPOINT_TEMPLATE,
    SafetyVerdict,
    screen_text_dlp_then_model_armor,
    serialize_for_screening,
)
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

AIP122_TEMPLATE_RE = re.compile(r"^[a-z][a-z0-9-]{0,62}$")

CT_ORCHESTRATION_MATRIX: tuple[tuple[str, str], ...] = (
    ("Scheduled Queries", "Single-step nightly ML.VALIDATE_DATA_DRIFT checks"),
    ("Dataform (SQLX)", "Version-controlled SQL DAGs with assertions and BQML CREATE MODEL"),
    ("Managed Spark / Spark Procedures", "Distributed PySpark feature engineering over BigLake"),
    ("Vertex AI Pipelines (KFP v2)", "Regulated banking CT with alias promotion & safety gates"),
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "create_demo_banking_governed_narratives",
        """
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.demo_banking_governed_narratives` AS
SELECT
  case_id,
  segment,
  prompt_risk_label,
  REGEXP_REPLACE(
    REGEXP_REPLACE(
      customer_narrative,
      r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}',
      '[EMAIL_ADDRESS]'
    ),
    r'\\b555-01[0-9]{2}\\b',
    '[PHONE_NUMBER]'
  ) AS sql_masked_narrative
FROM `${PROJECT_ID}.${BQ_DATASET}.banking_customer_narratives_pii`
""".strip(),
    ),
    (
        "fetch_isolated_banking_narratives",
        """
SELECT case_id, segment, prompt_risk_label, customer_narrative
FROM `${PROJECT_ID}.${BQ_DATASET}.banking_customer_narratives_pii`
ORDER BY case_id
LIMIT 10
""".strip(),
    ),
    (
        "audit_governed_banking_tables",
        """
SELECT table_name, table_type, creation_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
WHERE table_name IN ('banking_customer_narratives_pii', 'demo_banking_governed_narratives')
ORDER BY table_name
""".strip(),
    ),
)


class BankingTriageToolOutput(BaseModel):
    """Non-dict Pydantic tool payload proving deterministic serialization before DLP -> Model Armor."""

    case_id: str
    segment: str
    summary: str
    tags: list[str]


def validate_safety_config(cfg: BqAiConfig) -> dict[str, str]:
    """Assert AIP-122 hyphenated template IDs and regional Model Armor REP endpoint."""
    if not AIP122_TEMPLATE_RE.fullmatch(cfg.dlp_template_id):
        raise ValueError(f"Invalid AIP-122 DLP template ID: {cfg.dlp_template_id!r}")
    if not AIP122_TEMPLATE_RE.fullmatch(cfg.model_armor_template_id):
        raise ValueError(f"Invalid AIP-122 Model Armor template ID: {cfg.model_armor_template_id!r}")
    endpoint = MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=cfg.resource_region)
    return {
        "dlp_template_id": cfg.dlp_template_id,
        "model_armor_template_id": cfg.model_armor_template_id,
        "model_armor_rep_endpoint": endpoint,
        "project_floor_mutated": "false",
    }


def _assert_dlp_before_model_armor(verdict: SafetyVerdict) -> None:
    stages = [step["stage"] for step in verdict.audit_trace]
    if stages[:2] != ["dlp_deidentify", "model_armor"]:
        raise AssertionError(f"Mandatory DLP-before-Model-Armor order violated: {stages}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 08.4 Demo: Cloud DLP v2 BEFORE Regional Model Armor & CT Orchestration."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL and safety plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run free BigQuery dry-run.")
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 08.4 Demo Plan (Offline Render & Safety Gate Contract) ===")
    safety_cfg = validate_safety_config(cfg)
    print(f"Safety Gate Config (DLP v2 strictly BEFORE Regional Model Armor): {safety_cfg}")
    sample_tool = BankingTriageToolOutput(
        case_id="BNK-0001",
        segment="Retail_Banking",
        summary="Wire receipt requested for customer.001@example.com (555-0111).",
        tags=["wire", "pii_present"],
    )
    print(f"Non-dict Pydantic serialization preview: {serialize_for_screening(sample_tool)}")
    print("\nContinuous Training (CT) Orchestrator Matrix:")
    for orch, fit in CT_ORCHESTRATION_MATRIX:
        print(f"  - {orch:32s} -> {fit}")

    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
        print(rendered)

    finops = estimate_workload_cost(bytes_scanned=10_485_760, tables_referenced=1)
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 08.4 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
    total_bytes = 0
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        est = dry_run_query(raw_sql, cfg)
        total_bytes += est.total_bytes_processed
        print(f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | est_usd=${est.estimated_usd:.6f}")
    print(f"Total dry-run bytes across {len(DEMO_STEPS)} steps: {total_bytes:,}")
    return 0


def run_live(cfg: BqAiConfig) -> int:
    safety_cfg = validate_safety_config(cfg)
    print(
        f"=== Lesson 08.4 Live Execution · project={mask_identifier(cfg.project_id)} · "
        f"endpoint={safety_cfg['model_armor_rep_endpoint']} ==="
    )

    narrative_rows: list[dict[str, object]] = []
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): returned {len(rows)} row(s)")
        if step_name == "create_demo_banking_governed_narratives":
            record_resource(
                "bq_view",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_banking_governed_narratives",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "08.4", "scope": "demo"},
            )
        elif step_name == "fetch_isolated_banking_narratives":
            narrative_rows = rows

    benign_row = next(
        (r for r in narrative_rows if r.get("prompt_risk_label") == "benign_with_pii"),
        None,
    )
    inject_row = next(
        (r for r in narrative_rows if r.get("prompt_risk_label") == "prompt_injection"),
        None,
    )
    assert benign_row is not None and inject_row is not None

    # Isolated Session A: Benign banking narrative containing synthetic PII
    benign_verdict = screen_text_dlp_then_model_armor(
        str(benign_row["customer_narrative"]),
        cfg,
        direction="prompt",
    )
    _assert_dlp_before_model_armor(benign_verdict)
    print(
        f"\nIsolated Session A (Benign + PII): allowed={benign_verdict.allowed} | "
        f"stage={benign_verdict.stage} | dlp_findings={benign_verdict.dlp_findings_count} | "
        f"ma_verdict={benign_verdict.model_armor_verdict}"
    )

    # Isolated Session B: Adversarial prompt injection containing synthetic PII
    inject_verdict = screen_text_dlp_then_model_armor(
        str(inject_row["customer_narrative"]),
        cfg,
        direction="prompt",
    )
    _assert_dlp_before_model_armor(inject_verdict)
    print(
        f"Isolated Session B (Prompt Injection + PII): allowed={inject_verdict.allowed} | "
        f"stage={inject_verdict.stage} | dlp_findings={inject_verdict.dlp_findings_count} | "
        f"ma_verdict={inject_verdict.model_armor_verdict}"
    )

    # Isolated Session C: Non-dict Pydantic tool output screening on outbound response path
    tool_payload = BankingTriageToolOutput(
        case_id=str(benign_row["case_id"]),
        segment=str(benign_row["segment"]),
        summary=str(benign_row["customer_narrative"]),
        tags=["regulated_banking", "outbound_tool_output"],
    )
    tool_verdict = screen_text_dlp_then_model_armor(tool_payload, cfg, direction="response")
    _assert_dlp_before_model_armor(tool_verdict)
    print(
        f"Isolated Session C (Pydantic Tool Output): allowed={tool_verdict.allowed} | "
        f"dlp_findings={tool_verdict.dlp_findings_count} | ma_verdict={tool_verdict.model_armor_verdict}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        return run_print_plan(BqAiConfig.from_env())
    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        return run_dry_run(cfg)
    return run_live(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
