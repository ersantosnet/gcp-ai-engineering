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
"""Lesson 02.1 Demo: BigLake Object Tables & ObjectRef Multimodal Tables."""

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
from bq_ai_lab.sql_guard import (  # noqa: E402
    OBJECTREF_MAX_CONNECTIONS,
    OBJECTREF_MAX_PROJECTS,
    validate_sql_guardrails,
)
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "create_demo_cymbal_object_table",
        """
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_cymbal_pet_images`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png']
)
""".strip(),
    ),
    (
        "query_object_table_without_ref_shadowing",
        """
SELECT
  product_obj.uri,
  product_obj.content_type,
  product_obj.size,
  product_obj.updated,
  OBJ.GET_ACCESS_URL(product_obj.ref, 'r', INTERVAL 1 HOUR) AS runtime_access_json,
  OBJ.GET_READ_URL(product_obj.ref) AS studio_read_url_45m
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_cymbal_pet_images` AS product_obj
ORDER BY product_obj.uri
LIMIT 5
""".strip(),
    ),
    (
        "obj_list_and_fetch_metadata",
        """
SELECT
  listed.uri,
  OBJ.FETCH_METADATA(listed.ref) AS hydrated_ref
FROM OBJ.LIST('gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png') AS listed
ORDER BY listed.uri
LIMIT 5
""".strip(),
    ),
    (
        "create_demo_claim_multimodal_packets",
        """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_claim_multimodal_packets` AS
SELECT
  claim_table.policy_id,
  claim_table.claim_type,
  MAX(claim_table.estimated_repair_usd) AS estimated_repair_usd,
  COUNT(*) AS attachment_count,
  ARRAY_AGG(
    OBJ.FETCH_METADATA(
      OBJ.MAKE_REF(
        claim_table.asset_uri,
        '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'
      )
    )
    ORDER BY claim_table.mime_type
  ) AS delegated_attachments,
  ARRAY_AGG(
    OBJ.MAKE_REF(claim_table.asset_uri)
    ORDER BY claim_table.mime_type
  ) AS vpc_sc_direct_attachments
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_metadata` AS claim_table
GROUP BY claim_table.policy_id, claim_table.claim_type
""".strip(),
    ),
    (
        "inspect_claim_packet_metadata",
        """
SELECT
  packet.policy_id,
  packet.claim_type,
  packet.estimated_repair_usd,
  packet.attachment_count,
  att.uri AS attachment_uri,
  JSON_VALUE(att.details, '$.gcs_metadata.content_type') AS gcs_content_type,
  SAFE_CAST(JSON_VALUE(att.details, '$.gcs_metadata.size') AS INT64) AS gcs_size_bytes
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_claim_multimodal_packets` AS packet,
  UNNEST(packet.delegated_attachments) AS att
ORDER BY packet.policy_id, attachment_uri
LIMIT 10
""".strip(),
    ),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 02.1 Demo: Object Tables & ObjectRef Multimodal Tables."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 02.1 Demo Plan (Offline Render & ObjectRef Guardrails) ===")
        print(
            f"ObjectRef limits: max_connections={OBJECTREF_MAX_CONNECTIONS}, "
            f"max_external_projects={OBJECTREF_MAX_PROJECTS}"
        )
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failure in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        print(f"=== Lesson 02.1 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            try:
                est = dry_run_query(raw_sql, cfg)
                print(
                    f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                    f"est_usd=${est.estimated_usd:.6f}"
                )
            except Exception as exc:
                if "Not found" in str(exc) and (
                    "demo_cymbal_pet_images" in raw_sql
                    or "demo_claim_multimodal_packets" in raw_sql
                ):
                    print(f"Step {idx} ({step_name}): skipped dry-run (depends on earlier DDL)")
                else:
                    raise
        return 0

    print(f"=== Lesson 02.1 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"\nStep {idx} ({step_name}): {len(rows)} row(s)")
        for row in rows[:3]:
            print(" ", {k: str(v)[:120] for k, v in row.items()})
        if step_name == "create_demo_cymbal_object_table":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_cymbal_pet_images",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "02.1", "kind": "object_table"},
            )
        elif step_name == "create_demo_claim_multimodal_packets":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_claim_multimodal_packets",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "02.1", "kind": "multimodal_table"},
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
