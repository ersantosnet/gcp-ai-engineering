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
"""Lesson 02.4 Demo: Cloud AI Services, Persistent Python UDFs & Remote Functions."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "create_demo_cloud_translate_model",
        """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_translate_model`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  remote_service_type = 'CLOUD_AI_TRANSLATE_V3'
)
""".strip(),
    ),
    (
        "run_ml_translate_v3",
        """
SELECT
  review_id,
  language_code,
  JSON_VALUE(ml_translate_result, '$.translations[0].translated_text') AS translated_en,
  ml_translate_status
FROM ML.TRANSLATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_translate_model`,
  (
    SELECT
      review_id,
      language_code,
      review_text AS text_content
    FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
    WHERE language_code != 'en'
    ORDER BY review_id
    LIMIT 4
  ),
  STRUCT('TRANSLATE_TEXT' AS translate_mode, 'en' AS target_language_code)
)
""".strip(),
    ),
    (
        "create_demo_cloud_nl_model",
        """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_nl_model`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  remote_service_type = 'CLOUD_AI_NATURAL_LANGUAGE_V1'
)
""".strip(),
    ),
    (
        "run_ml_understand_text",
        """
SELECT
  claim_id,
  claim_type,
  SAFE_CAST(JSON_VALUE(ml_understand_text_result, '$.document_sentiment.score') AS FLOAT64) AS sentiment_score,
  SAFE_CAST(JSON_VALUE(ml_understand_text_result, '$.document_sentiment.magnitude') AS FLOAT64) AS sentiment_magnitude,
  ml_understand_text_status
FROM ML.UNDERSTAND_TEXT(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_nl_model`,
  (
    SELECT
      claim_id,
      claim_type,
      adjuster_summary AS text_content
    FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_metadata`
    ORDER BY claim_id
    LIMIT 5
  ),
  STRUCT('ANALYZE_SENTIMENT' AS nlu_option)
)
""".strip(),
    ),
    (
        "create_demo_persistent_python_udf",
        '''
CREATE OR REPLACE FUNCTION `${PROJECT_ID}.${BQ_DATASET}.demo_normalize_claim`(raw_claim STRING)
RETURNS STRING
LANGUAGE python
OPTIONS (
  runtime_version = 'python-3.11',
  entry_point = 'normalize_claim'
)
AS r"""
import hashlib
import re

def normalize_claim(raw_claim: str) -> str:
    if not raw_claim:
        return "UNKNOWN-0000"
    cleaned = re.sub(r"[^A-Za-z0-9-]+", "_", raw_claim.strip().upper())[:48]
    digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:6].upper()
    return f"{cleaned}-{digest}"
"""
'''.strip(),
    ),
    (
        "invoke_demo_persistent_python_udf",
        """
SELECT
  claim_id,
  policy_id,
  `${PROJECT_ID}.${BQ_DATASET}.demo_normalize_claim`(CONCAT(policy_id, '::', claim_id)) AS normalized_claim_key,
  estimated_repair_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_metadata`
ORDER BY claim_id
LIMIT 5
""".strip(),
    ),
)

_DDL_DEPENDENCY_MARKERS = (
    "demo_cloud_translate_model",
    "demo_cloud_nl_model",
    "demo_normalize_claim",
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 02.4 Demo: Cloud AI Services & Persistent Python UDFs."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 02.4 Demo Plan (Offline Render & Persistent PyUDF Audit) ===")
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failure in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK, warnings={len(guard.warnings)}] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        print(f"=== Lesson 02.4 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            try:
                est = dry_run_query(raw_sql, cfg)
                print(
                    f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                    f"est_usd=${est.estimated_usd:.6f}"
                )
            except Exception as exc:
                if "Not found" in str(exc) and any(m in raw_sql for m in _DDL_DEPENDENCY_MARKERS):
                    print(f"Step {idx} ({step_name}): skipped dry-run (depends on earlier DDL)")
                else:
                    raise
        return 0

    print(f"=== Lesson 02.4 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"\nStep {idx} ({step_name}): {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
        if step_name == "create_demo_cloud_translate_model":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_cloud_translate_model",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "02.4", "service": "CLOUD_AI_TRANSLATE_V3"},
            )
        elif step_name == "create_demo_cloud_nl_model":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_cloud_nl_model",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "02.4", "service": "CLOUD_AI_NATURAL_LANGUAGE_V1"},
            )
        elif step_name == "create_demo_persistent_python_udf":
            record_resource(
                "bq_routine",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_normalize_claim",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "02.4", "language": "python-3.11"},
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
