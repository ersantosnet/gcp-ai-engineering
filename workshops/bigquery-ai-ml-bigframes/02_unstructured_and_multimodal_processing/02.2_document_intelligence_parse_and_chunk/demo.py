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
"""Lesson 02.2 Demo: GA AI.PARSE_DOCUMENT & AI.CHUNK_DOCUMENT (Parse-Once, Chunk-Many)."""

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
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import (  # noqa: E402
    PARSE_DOCUMENT_PAGE_LIMIT,
    UNSUPPORTED_PARSE_DOCUMENT_LOCATIONS,
    validate_sql_guardrails,
)
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "parse_public_bank_statement_layout_v1",
        """
SELECT
  INT64(block.id) AS block_id,
  JSON_VALUE(block.type) AS block_type,
  INT64(block.page_number) AS page_number,
  SUBSTR(JSON_VALUE(block.content), 1, 160) AS content_preview
FROM
  UNNEST(
    JSON_QUERY_ARRAY(
      AI.PARSE_DOCUMENT(
        'gs://cloud-samples-data/documentai/SampleDocuments/BANK_STATEMENT_PROCESSOR/lending_bankstatement.pdf',
        connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
        options => JSON '{"schema": "layout-v1"}'
      ).blocks
    )
  ) AS block
ORDER BY block_id
LIMIT 10
""".strip(),
    ),
    (
        "parse_once_raw_docai_table",
        """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_parsed_claims_raw` AS
SELECT
  claim_obj.claim_id,
  claim_obj.policy_id,
  claim_obj.claim_type,
  claim_obj.object_ref AS ref,
  AI.PARSE_DOCUMENT(
    claim_obj.object_ref,
    connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
    options => JSON '{"schema": "raw-docai"}'
  ) AS parsed_document
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_objects` AS claim_obj
WHERE claim_obj.mime_type = 'application/pdf'
""".strip(),
    ),
    (
        "chunk_many_400_tokens",
        """
SELECT
  chunk_id,
  start_page,
  end_page,
  SUBSTR(content, 1, 200) AS chunk_preview,
  status
FROM AI.CHUNK_DOCUMENT(
  (
    SELECT
      ref,
      parsed_document
    FROM `${PROJECT_ID}.${BQ_DATASET}.demo_parsed_claims_raw`
  ),
  chunk_size => 400
)
ORDER BY start_page, chunk_id
LIMIT 10
""".strip(),
    ),
    (
        "chunk_many_800_tokens",
        """
SELECT
  COUNT(*) AS total_chunks_800,
  MIN(start_page) AS first_page,
  MAX(end_page) AS last_page,
  COUNTIF(status != '') AS error_chunks
FROM AI.CHUNK_DOCUMENT(
  (
    SELECT
      ref,
      parsed_document
    FROM `${PROJECT_ID}.${BQ_DATASET}.demo_parsed_claims_raw`
  ),
  chunk_size => 800
)
""".strip(),
    ),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 02.2 Demo: AI.PARSE_DOCUMENT & AI.CHUNK_DOCUMENT."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 02.2 Demo Plan (Offline Render & DocAI Guardrails) ===")
        print(
            f"Hard limits: max_pages={PARSE_DOCUMENT_PAGE_LIMIT} (no page-range selection), "
            f"excluded_regions={sorted(UNSUPPORTED_PARSE_DOCUMENT_LOCATIONS)}"
        )
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failure in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        parse_once_est = estimate_workload_cost(bytes_scanned=10_485_760, docai_pages=6)
        reparse_5x_est = estimate_workload_cost(bytes_scanned=10_485_760, docai_pages=30)
        print(f"\nParse-Once (6 pages):   {parse_once_est.format_summary()}")
        print(f"Direct 5x Re-Parse (30): {reparse_5x_est.format_summary()}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        print(f"=== Lesson 02.2 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            try:
                est = dry_run_query(raw_sql, cfg)
                print(
                    f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                    f"est_usd=${est.estimated_usd:.6f}"
                )
            except Exception as exc:
                if "Not found" in str(exc) and "demo_parsed_claims_raw" in raw_sql:
                    print(f"Step {idx} ({step_name}): skipped dry-run (depends on step 2 DDL)")
                else:
                    raise
        return 0

    print(f"=== Lesson 02.2 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"\nStep {idx} ({step_name}): {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
        if step_name == "parse_once_raw_docai_table":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_parsed_claims_raw",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "02.2", "schema": "raw-docai"},
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
