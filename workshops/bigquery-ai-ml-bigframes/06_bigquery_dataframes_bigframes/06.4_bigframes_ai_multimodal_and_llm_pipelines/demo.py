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
"""Lesson 06.4 Demo: Multimodal BigFrames (bbq.obj, bbq.ai, bigframes.ml.llm) & DocAI SQL.

Uses empirically verified `bigframes==2.54.0` public APIs (`bbq.obj`, `bbq.ai`,
`bigframes.ml.llm`) paired with SQL `AI.PARSE_DOCUMENT` (`raw-docai`), `AI.CHUNK_DOCUMENT`,
and `ML.RESIZE_IMAGE`. Never calls legacy `Series.blob` (`AttributeError` in `2.54.0`).
"""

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
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

DEMO_SQL_STEPS: tuple[tuple[str, str], ...] = (
    (
        "create_demo_tower_objects",
        """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_06_4_tower_objects` AS
SELECT
  tower_id,
  asset_type,
  asset_uri,
  inspection_note,
  OBJ.MAKE_REF(asset_uri, '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}') AS object_ref
FROM UNNEST([
  STRUCT(
    'TWR-NE-042' AS tower_id,
    'inspection_pdf' AS asset_type,
    CONCAT('gs://${GCS_BUCKET}/multimodal_samples/pdfs/telecom_tower_inspection_042.pdf') AS asset_uri,
    'Sector B 5G panel antenna tilt drift and feeder seal inspection.' AS inspection_note
  ),
  STRUCT(
    'TWR-NE-042',
    'antenna_photo',
    CONCAT('gs://${GCS_BUCKET}/multimodal_samples/images/tower_antenna_inspection.png'),
    'Drone close-up showing bracket misalignment and weatherproofing wear.'
  )
])
""".strip(),
    ),
    (
        "parse_and_chunk_tower_pdf",
        """
WITH parsed_pdf AS (
  SELECT
    tower_id,
    AI.PARSE_DOCUMENT(
      object_ref,
      connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
      options => JSON '{"schema": "raw-docai"}'
    ) AS parsed_document
  FROM `${PROJECT_ID}.${BQ_DATASET}.demo_06_4_tower_objects`
  WHERE asset_type = 'inspection_pdf'
)
SELECT
  tower_id,
  chunk_id,
  start_page,
  end_page,
  SUBSTR(content, 1, 240) AS chunk_excerpt,
  status
FROM AI.CHUNK_DOCUMENT(
  (SELECT tower_id, parsed_document FROM parsed_pdf),
  chunk_size => 500
)
LIMIT 10
""".strip(),
    ),
    (
        "create_demo_tower_image_object_table",
        """
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_06_4_tower_images_obj`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://${GCS_BUCKET}/multimodal_samples/images/tower_antenna_inspection.png']
)
""".strip(),
    ),
    (
        "resize_decoded_tower_image",
        """
WITH resized AS (
  SELECT
    uri,
    content_type,
    size,
    CAST(
      ML.RESIZE_IMAGE(ML.DECODE_IMAGE(data), 224, 224, TRUE)
      AS STRUCT<dims ARRAY<INT64>, pixels ARRAY<FLOAT64>>
    ) AS resized_tensor
  FROM `${PROJECT_ID}.${BQ_DATASET}.demo_06_4_tower_images_obj`
  LIMIT 5
)
SELECT
  uri,
  content_type,
  size,
  resized_tensor.dims AS tensor_dims,
  ARRAY_LENGTH(resized_tensor.pixels) AS pixel_count
FROM resized
""".strip(),
    ),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 06.4 Demo: Multimodal BigFrames (bbq.obj, bbq.ai, ml.llm) & DocAI SQL."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    import bigframes
    import bigframes.bigquery as bbq
    import bigframes.pandas as bpd
    from bigframes.ml.llm import (
        GeminiTextGenerator,
        MultimodalEmbeddingGenerator,
        TextEmbeddingGenerator,
    )

    obj_exports = [n for n in ("make_ref", "fetch_metadata", "get_access_url") if hasattr(bbq.obj, n)]
    ai_exports = [n for n in ("generate", "classify", "embed", "score", "if_") if hasattr(bbq.ai, n)]
    llm_classes = [
        GeminiTextGenerator.__name__,
        MultimodalEmbeddingGenerator.__name__,
        TextEmbeddingGenerator.__name__,
    ]

    print(f"=== Lesson 06.4 Demo Plan (bigframes=={bigframes.__version__} Multimodal Audit) ===")
    print("Verified bbq.obj exports:", obj_exports)
    print("Verified bbq.ai exports:", ai_exports)
    print("Verified bigframes.ml.llm classes:", llm_classes)
    print("Public bpd.Series.blob exposed in 2.54.0:", hasattr(bpd.Series, "blob"))
    assert len(obj_exports) == 3 and len(ai_exports) == 5

    for idx, (step_name, raw_sql) in enumerate(DEMO_SQL_STEPS, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        assert guard.ok, f"Guardrail failure in {step_name}: {guard.errors}"
        print(f"\n--- SQL Step {idx}: {step_name} [guard=OK] ---")
        print(rendered)

    finops = estimate_workload_cost(
        bytes_scanned=10_485_760,
        tables_referenced=1,
        docai_pages=2,
        prompt_tokens=600,
        output_tokens=200,
        model=cfg.gemini_model,
    )
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 06.4 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_SQL_STEPS, start=1):
        try:
            est = dry_run_query(raw_sql, cfg)
            print(
                f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                f"est_usd=${est.estimated_usd:.6f}"
            )
        except Exception as exc:
            print(f"Step {idx} ({step_name}) dry-run note (DDL dependency): {type(exc).__name__}")
    return 0


def run_live(cfg: BqAiConfig) -> int:
    import bigframes
    import bigframes.bigquery as bbq
    import bigframes.pandas as bpd
    from bigframes import BigQueryOptions
    from bigframes.ml.llm import GeminiTextGenerator, MultimodalEmbeddingGenerator

    print(f"=== Lesson 06.4 Live Multimodal BigFrames · project={mask_identifier(cfg.project_id)} ===")
    # 1. Seed ObjectRef table, parse/chunk PDF (raw-docai), and resize decoded PNG tensor in SQL
    for idx, (step_name, raw_sql) in enumerate(DEMO_SQL_STEPS, start=1):
        try:
            result = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        except Exception as exc:
            if step_name == "resize_decoded_tower_image":
                print(
                    f"[Enterprise reservation notice] SQL Step {idx} ({step_name}) skipped "
                    "(ML.DECODE_IMAGE / ML.RESIZE_IMAGE require a BigQuery Enterprise or "
                    f"Enterprise Plus reservation rather than on-demand billing): "
                    f"{type(exc).__name__}: {exc}"
                )
                continue
            raise
        if step_name == "create_demo_tower_objects":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_06_4_tower_objects",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "06.4", "scope": "demo"},
            )
        elif step_name == "create_demo_tower_image_object_table":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_06_4_tower_images_obj",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "06.4", "scope": "demo", "kind": "object_table"},
            )
        rows = [dict(r) for r in result] if result is not None else []
        print(f"SQL Step {idx} ({step_name}): returned {len(rows)} row(s)")
        for row in rows[:3]:
            print(" ", row)

    # 2. Live BigFrames 2.54.0 multimodal pipeline via bbq.obj + bbq.ai + bigframes.ml.llm
    conn_fqn = f"{cfg.project_id}.{cfg.bq_location}.{cfg.bq_connection}"
    bpd.options.display.repr_mode = "deferred"
    session = bigframes.connect(
        BigQueryOptions(
            project=cfg.project_id,
            location=cfg.bq_location,
            bq_connection=conn_fqn,
            ordering_mode="partial",
        )
    )
    try:
        towers = session.read_gbq(f"{cfg.project_id}.{cfg.bq_dataset}.demo_06_4_tower_objects")
        towers["built_ref"] = bbq.obj.make_ref(towers["asset_uri"], authorizer=conn_fqn)
        towers["meta_ref"] = bbq.obj.fetch_metadata(towers["built_ref"])
        towers["runtime_ref"] = bbq.obj.get_access_url(towers["meta_ref"], mode="r")
        towers["fault_class"] = bbq.ai.classify(
            towers["inspection_note"],
            categories=["antenna_tilt", "weather_seal_wear", "power_fault", "normal"],
            endpoint=cfg.gemini_lite_model,
        )
        towers["triage_summary"] = bbq.ai.generate(
            ("Write one 8-word field dispatch action for: ", towers["inspection_note"]),
            endpoint=cfg.gemini_model,
        )
        towers["note_embedding"] = bbq.ai.embed(
            towers["inspection_note"],
            endpoint=cfg.embedding_model,
        )
        print("\nBigFrames bbq.obj + bbq.ai preview (.peek(5)):")
        print(towers[["tower_id", "asset_type", "fault_class"]].peek(n=5))

        # Verify bigframes.ml.llm generators cleanly with explicit connection & active models
        import warnings

        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=UserWarning, module=r"bigframes\.ml\.llm")
            text_gen = GeminiTextGenerator(
                model_name=cfg.gemini_model,
                session=session,
                connection_name=conn_fqn,
            )
            gen_df = text_gen.predict(
                towers[["inspection_note"]],
                prompt=["Summarize the root RF issue in 6 words: ", towers["inspection_note"]],
                max_output_tokens=48,
            )
        print("\nGeminiTextGenerator output (.peek(5)):")
        print(gen_df.peek(n=5))

        mm_embedder = MultimodalEmbeddingGenerator(
            model_name=cfg.multimodal_embedding_model,
            session=session,
            connection_name=conn_fqn,
        )
        mm_df = mm_embedder.predict(towers[["inspection_note"]].rename(columns={"inspection_note": "content"}))
        print("\nMultimodalEmbeddingGenerator output (.peek(5)):")
        print(mm_df.peek(n=5))
    finally:
        session.close()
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
