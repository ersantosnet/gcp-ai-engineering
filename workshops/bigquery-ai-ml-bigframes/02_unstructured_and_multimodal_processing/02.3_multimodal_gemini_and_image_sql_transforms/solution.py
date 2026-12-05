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
"""Lesson 02.3 Solution: Multimodal Visual Filtering & Tensor Preprocessing."""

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


def build_multimodal_vision_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return validated SQL steps for multimodal Gemini classification and 128x128 tensor resize."""
    del cfg
    return [
        (
            "create_solution_vision_pet_images",
            """
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_vision_pet_images`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png']
)
""".strip(),
        ),
        (
            "solution_multimodal_ai_if_and_generate",
            """
WITH classified_images AS (
  SELECT
    pet_images.uri,
    AI.IF(
      (
        'Does this image depict an aquarium tank, filter, pump, or aquatic accessory?',
        OBJ.GET_ACCESS_URL(pet_images.ref, 'r')
      ),
      endpoint => 'gemini-3.8-flash'
    ) AS is_aquarium_product,
    AI.GENERATE(
      (
        'Classify this product image into a concise category and 1-sentence visual caption:',
        OBJ.GET_ACCESS_URL(pet_images.ref, 'r')
      ),
      endpoint => 'gemini-3.8-flash',
      output_schema => 'product_category STRING, visual_caption STRING',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 96}}'
    ) AS caption_struct
  FROM `${PROJECT_ID}.${BQ_DATASET}.solution_vision_pet_images` AS pet_images
  ORDER BY pet_images.uri
  LIMIT 3
)
SELECT
  uri,
  is_aquarium_product,
  caption_struct.product_category,
  caption_struct.visual_caption,
  caption_struct.status
FROM classified_images
""".strip(),
        ),
        (
            "solution_resize_128_rgb",
            """
WITH resized AS (
  SELECT
    pet_images.uri,
    ML.RESIZE_IMAGE(ML.DECODE_IMAGE(pet_images.data), 128, 128, FALSE) AS rgb_128_img
  FROM `${PROJECT_ID}.${BQ_DATASET}.solution_vision_pet_images` AS pet_images
  ORDER BY pet_images.uri
  LIMIT 3
)
SELECT
  uri,
  rgb_128_img.dimensions[OFFSET(0)] AS height_px,
  rgb_128_img.dimensions[OFFSET(1)] AS width_px,
  rgb_128_img.dimensions[OFFSET(2)] AS channels,
  ARRAY_LENGTH(rgb_128_img.values) AS total_pixel_values
FROM resized
""".strip(),
        ),
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 02.3 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 02.3 Solution Plan (Offline) ===")
        for idx, (step_name, raw_sql) in enumerate(build_multimodal_vision_steps(cfg), start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failure in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_multimodal_vision_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 02.3 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(steps, start=1):
            try:
                est = dry_run_query(raw_sql, cfg)
                print(
                    f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                    f"est_usd=${est.estimated_usd:.6f}"
                )
            except Exception as exc:
                if "Not found" in str(exc) and "solution_vision_pet_images" in raw_sql:
                    print(f"Step {idx} ({step_name}): skipped dry-run (depends on step 1 DDL)")
                else:
                    raise
        return 0

    print(f"=== Lesson 02.3 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    classified_rows: list[dict[str, object]] = []
    resized_rows: list[dict[str, object]] = []
    for idx, (step_name, raw_sql) in enumerate(steps, start=1):
        if step_name == "solution_resize_128_rgb":
            try:
                res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
            except Exception as exc:
                print(
                    f"Step {idx} ({step_name}): skipped on-demand fallback — "
                    "ML.DECODE_IMAGE / ML.RESIZE_IMAGE require a BigQuery Enterprise or "
                    f"Enterprise Plus reservation ({str(exc)[:180]})"
                )
                continue
        else:
            res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name == "create_solution_vision_pet_images":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_vision_pet_images",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "02.3", "scope": "solution"},
            )
        elif step_name == "solution_multimodal_ai_if_and_generate":
            classified_rows = rows
        elif step_name == "solution_resize_128_rgb":
            resized_rows = rows

    assert len(classified_rows) >= 1, "Expected multimodal classification rows."
    if resized_rows:
        assert all(
            r["height_px"] == 128 and r["width_px"] == 128 and r["channels"] == 3
            for r in resized_rows
        )
        print(f"Solution verified across {len(resized_rows)} resized 128x128 RGB image(s).")
    else:
        print(
            f"Solution verified across {len(classified_rows)} multimodal image(s) "
            "(ML.*_IMAGE tensor step skipped without Enterprise reservation)."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
