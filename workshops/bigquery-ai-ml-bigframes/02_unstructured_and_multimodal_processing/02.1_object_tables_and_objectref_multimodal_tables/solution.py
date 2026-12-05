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
"""Lesson 02.1 Solution: Governed Multimodal Insurance ObjectRef Catalog."""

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


def build_multimodal_catalog_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return validated SQL steps for `solution_insurance_asset_catalog`."""
    del cfg
    return [
        (
            "create_solution_insurance_asset_catalog",
            """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_insurance_asset_catalog` AS
SELECT
  claim_table.claim_id,
  claim_table.policy_id,
  claim_table.claim_type,
  claim_table.mime_type,
  claim_table.estimated_repair_usd,
  claim_table.asset_uri,
  OBJ.FETCH_METADATA(
    OBJ.MAKE_REF(
      claim_table.asset_uri,
      '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'
    )
  ) AS delegated_ref,
  OBJ.MAKE_REF(claim_table.asset_uri) AS direct_vpc_sc_ref
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_metadata` AS claim_table
""".strip(),
        ),
        (
            "inspect_solution_asset_catalog",
            """
SELECT
  catalog.claim_id,
  catalog.policy_id,
  catalog.claim_type,
  catalog.mime_type,
  JSON_VALUE(catalog.delegated_ref.details, '$.gcs_metadata.content_type') AS fetched_content_type,
  OBJ.GET_ACCESS_URL(catalog.delegated_ref, 'r', INTERVAL 1 HOUR) AS runtime_access_url,
  OBJ.GET_READ_URL(catalog.delegated_ref).status AS read_url_status,
  catalog.direct_vpc_sc_ref.uri AS direct_uri
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_insurance_asset_catalog` AS catalog
ORDER BY catalog.claim_id
LIMIT 10
""".strip(),
        ),
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 02.1 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 02.1 Solution Plan (Offline) ===")
        for idx, (step_name, raw_sql) in enumerate(build_multimodal_catalog_steps(cfg), start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failure in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_multimodal_catalog_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 02.1 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(steps, start=1):
            try:
                est = dry_run_query(raw_sql, cfg)
                print(
                    f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                    f"est_usd=${est.estimated_usd:.6f}"
                )
            except Exception as exc:
                if "Not found" in str(exc) and "solution_insurance_asset_catalog" in raw_sql:
                    print(f"Step {idx} ({step_name}): skipped dry-run (depends on step 1 DDL)")
                else:
                    raise
        return 0

    print(f"=== Lesson 02.1 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    catalog_rows: list[dict[str, object]] = []
    for idx, (step_name, raw_sql) in enumerate(steps, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name == "create_solution_insurance_asset_catalog":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_insurance_asset_catalog",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "02.1", "scope": "solution"},
            )
        elif step_name == "inspect_solution_asset_catalog":
            catalog_rows = rows

    assert len(catalog_rows) >= 1, "Expected hydrated ObjectRef catalog rows."
    assert all(str(r.get("direct_uri", "")).startswith("gs://") for r in catalog_rows)
    print(f"Solution verified across {len(catalog_rows)} multimodal claim asset(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
