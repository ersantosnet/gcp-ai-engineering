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
"""Lesson 02.3 Demo: Multimodal Gemini & Native SQL Image Tensor Transforms."""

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
        "create_demo_vision_pet_images",
        """
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_vision_pet_images`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png']
)
""".strip(),
    ),
    (
        "multimodal_gemini_pet_catalog",
        """
WITH vision_attrs AS (
  SELECT
    pet_images.uri,
    AI.GENERATE(
      (
        'Identify this pet product, its dominant color, and target animal category:',
        OBJ.GET_ACCESS_URL(pet_images.ref, 'r')
      ),
      endpoint => 'gemini-3.8-flash',
      output_schema => 'product_title STRING, target_animal STRING, dominant_color STRING',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 128}}'
    ) AS attrs
  FROM `${PROJECT_ID}.${BQ_DATASET}.demo_vision_pet_images` AS pet_images
  ORDER BY pet_images.uri
  LIMIT 3
)
SELECT
  uri,
  attrs.product_title,
  attrs.target_animal,
  attrs.dominant_color,
  attrs.status
FROM vision_attrs
""".strip(),
    ),
    (
        "multimodal_insurance_damage_triage",
        """
WITH claim_triage AS (
  SELECT
    claim_obj.claim_id,
    claim_obj.policy_id,
    claim_obj.estimated_repair_usd,
    AI.GENERATE(
      (
        CONCAT(
          'Inspect this insurance asset alongside the adjuster note ("',
          claim_obj.adjuster_summary,
          '") and estimated repair reserve USD ',
          CAST(claim_obj.estimated_repair_usd AS STRING),
          '. Return concise structured triage fields:'
        ),
        OBJ.GET_ACCESS_URL(claim_obj.object_ref, 'r')
      ),
      endpoint => 'gemini-3.8-flash',
      output_schema => 'visual_summary STRING, severity_tier STRING, requires_field_adjuster BOOL',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 512}}'
    ) AS triage
  FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_objects` AS claim_obj
  WHERE claim_obj.mime_type = 'image/png'
  LIMIT 3
)
SELECT
  claim_id,
  policy_id,
  estimated_repair_usd,
  triage.visual_summary,
  triage.severity_tier,
  triage.requires_field_adjuster,
  triage.status
FROM claim_triage
""".strip(),
    ),
    (
        "native_sql_image_tensor_transforms",
        """
WITH transformed AS (
  SELECT
    pet_images.uri,
    ML.CONVERT_IMAGE_TYPE(
      ML.CONVERT_COLOR_SPACE(
        ML.RESIZE_IMAGE(
          ML.DECODE_IMAGE(pet_images.data),
          64,
          64,
          FALSE
        ),
        'HSV'
      )
    ) AS hsv_converted_img
  FROM `${PROJECT_ID}.${BQ_DATASET}.demo_vision_pet_images` AS pet_images
  ORDER BY pet_images.uri
  LIMIT 3
)
SELECT
  uri,
  hsv_converted_img.dimensions[OFFSET(0)] AS height_px,
  hsv_converted_img.dimensions[OFFSET(1)] AS width_px,
  hsv_converted_img.dimensions[OFFSET(2)] AS channels,
  ARRAY_LENGTH(hsv_converted_img.values) AS total_pixel_values
FROM transformed
""".strip(),
    ),
    (
        "create_demo_cloud_vision_model",
        """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_vision_model`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  remote_service_type = 'CLOUD_AI_VISION_V1'
)
""".strip(),
    ),
    (
        "cloud_vision_ml_annotate_image",
        """
SELECT
  uri,
  JSON_VALUE(ml_annotate_image_result, '$.label_annotations[0].description') AS top_vision_label,
  SAFE_CAST(JSON_VALUE(ml_annotate_image_result, '$.label_annotations[0].score') AS FLOAT64) AS top_label_score,
  ml_annotate_image_status
FROM ML.ANNOTATE_IMAGE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_vision_model`,
  (
    SELECT *
    FROM `${PROJECT_ID}.${BQ_DATASET}.demo_vision_pet_images`
    ORDER BY uri
    LIMIT 3
  ),
  STRUCT(['LABEL_DETECTION'] AS vision_features)
)
""".strip(),
    ),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 02.3 Demo: Multimodal Gemini & Image SQL Transforms."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 02.3 Demo Plan (Offline Render & Guardrail Audit) ===")
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failure in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        print(f"=== Lesson 02.3 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            try:
                est = dry_run_query(raw_sql, cfg)
                print(
                    f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                    f"est_usd=${est.estimated_usd:.6f}"
                )
            except Exception as exc:
                if "Not found" in str(exc) and (
                    "demo_vision_pet_images" in raw_sql or "demo_cloud_vision_model" in raw_sql
                ):
                    print(f"Step {idx} ({step_name}): skipped dry-run (depends on earlier DDL)")
                else:
                    raise
        return 0

    print(f"=== Lesson 02.3 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        if step_name == "native_sql_image_tensor_transforms":
            try:
                res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
            except Exception as exc:
                print(
                    f"\nStep {idx} ({step_name}): skipped on-demand fallback — "
                    "ML.DECODE_IMAGE / ML.RESIZE_IMAGE / ML.CONVERT_IMAGE_TYPE require a "
                    f"BigQuery Enterprise or Enterprise Plus reservation ({str(exc)[:180]})"
                )
                continue
        else:
            res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"\nStep {idx} ({step_name}): {len(rows)} row(s)")
        for row in rows[:3]:
            print(" ", row)
        if step_name == "create_demo_vision_pet_images":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_vision_pet_images",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "02.3", "kind": "object_table"},
            )
        elif step_name == "create_demo_cloud_vision_model":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_cloud_vision_model",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "02.3", "service": "CLOUD_AI_VISION_V1"},
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
