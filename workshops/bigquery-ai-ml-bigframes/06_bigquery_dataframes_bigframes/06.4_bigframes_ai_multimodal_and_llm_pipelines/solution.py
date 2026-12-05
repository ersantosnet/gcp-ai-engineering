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
"""Lesson 06.4 Solution: Multimodal Telecom Tower Enrichment with bbq.obj & bbq.ai."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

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

SOLUTION_SEED_SQL = """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_06_4_tower_enriched` AS
WITH tower_kpis AS (
  SELECT
    primary_tower_id AS tower_id,
    COUNT(*) AS subscribers,
    ROUND(AVG(dropped_call_rate), 4) AS avg_dropped_call_rate,
    ROUND(AVG(CAST(churned AS FLOAT64)), 4) AS churn_rate
  FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
  GROUP BY primary_tower_id
),
tower_assets AS (
  SELECT
    'TWR-NE-042' AS tower_id,
    CONCAT('gs://${GCS_BUCKET}/multimodal_samples/pdfs/telecom_tower_inspection_042.pdf') AS asset_uri,
    'Sector B down-tilt drift causing elevated dropped calls and 5G subscriber churn.' AS inspection_summary
  UNION ALL
  SELECT
    'TWR-NE-019',
    CONCAT('gs://${GCS_BUCKET}/multimodal_samples/images/tower_antenna_inspection.png'),
    'Routine visual inspection passed with minor bracket oxidation.'
)
SELECT
  k.tower_id,
  k.subscribers,
  k.avg_dropped_call_rate,
  k.churn_rate,
  a.asset_uri,
  a.inspection_summary,
  OBJ.MAKE_REF(a.asset_uri, '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}') AS object_ref
FROM tower_kpis AS k
JOIN tower_assets AS a
  USING (tower_id)
""".strip()


def run_multimodal_tower_enrichment(cfg: BqAiConfig) -> dict[str, Any]:
    """Run multimodal ObjectRef + bbq.ai enrichment in bigframes==2.54.0."""
    import bigframes
    import bigframes.bigquery as bbq
    import bigframes.pandas as bpd
    from bigframes import BigQueryOptions

    execute_query_guarded(SOLUTION_SEED_SQL, cfg, max_bytes_billed=cfg.max_bytes_billed)
    dest_table = f"{cfg.project_id}.{cfg.bq_dataset}.solution_06_4_tower_enriched"
    record_resource(
        "bq_table",
        dest_table,
        owner_tag=cfg.owner_tag,
        metadata={"lesson": "06.4", "scope": "solution"},
    )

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
        df = session.read_gbq(dest_table)
        df["meta_ref"] = bbq.obj.fetch_metadata(df["object_ref"])
        df["runtime_ref"] = bbq.obj.get_access_url(df["meta_ref"], mode="r")
        df["dispatch_priority"] = bbq.ai.classify(
            df["inspection_summary"],
            categories=["urgent_rf_repair", "routine_maintenance", "healthy"],
            endpoint=cfg.gemini_lite_model,
        )
        df["summary_embedding"] = bbq.ai.embed(
            df["inspection_summary"],
            endpoint=cfg.embedding_model,
        )
        preview = df[["tower_id", "subscribers", "churn_rate", "dispatch_priority"]].peek(n=5)
        assert len(preview) > 0, "Expected non-empty enriched tower rows."
        return {
            "table": dest_table,
            "rows": len(preview),
            "preview": preview,
        }
    finally:
        session.close()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 06.4 Reference Solution.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        import bigframes.bigquery as bbq

        cfg = BqAiConfig.from_env()
        assert hasattr(bbq.obj, "make_ref") and hasattr(bbq.obj, "get_access_url")
        assert hasattr(bbq.ai, "classify") and hasattr(bbq.ai, "embed")
        rendered = render_sql_template(SOLUTION_SEED_SQL, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        assert guard.ok, f"Guardrail failure: {guard.errors}"
        print("=== Lesson 06.4 Solution Plan [bbq.obj + bbq.ai verified, guard=OK] ===")
        print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        est = dry_run_query(SOLUTION_SEED_SQL, cfg)
        print(
            f"Lesson 06.4 Solution dry-run · project={mask_identifier(cfg.project_id)} · "
            f"bytes={est.total_bytes_processed:,} · est_usd=${est.estimated_usd:.6f}"
        )
        return 0

    outcome = run_multimodal_tower_enrichment(cfg)
    print(f"Lesson 06.4 Solution OK · table={outcome['table']} · rows={outcome['rows']}")
    print(outcome["preview"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
