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
"""Lesson 02.2 Solution: Parse-Once (raw-docai) & Chunk-Many (AI.CHUNK_DOCUMENT)."""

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


def build_parse_and_chunk_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return validated SQL steps for parse-once raw-docai and AI.CHUNK_DOCUMENT."""
    del cfg
    return [
        (
            "create_solution_parsed_filings_raw",
            """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_parsed_filings_raw` AS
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
            "solution_chunk_600_tokens",
            """
SELECT
  chunk_id,
  start_page,
  end_page,
  LENGTH(content) AS chunk_chars,
  SUBSTR(content, 1, 180) AS content_preview,
  status
FROM AI.CHUNK_DOCUMENT(
  (
    SELECT
      ref,
      parsed_document
    FROM `${PROJECT_ID}.${BQ_DATASET}.solution_parsed_filings_raw`
  ),
  chunk_size => 600
)
ORDER BY start_page, chunk_id
LIMIT 15
""".strip(),
        ),
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 02.2 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 02.2 Solution Plan (Offline) ===")
        for idx, (step_name, raw_sql) in enumerate(build_parse_and_chunk_steps(cfg), start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failure in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_parse_and_chunk_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 02.2 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(steps, start=1):
            try:
                est = dry_run_query(raw_sql, cfg)
                print(
                    f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                    f"est_usd=${est.estimated_usd:.6f}"
                )
            except Exception as exc:
                if "Not found" in str(exc) and "solution_parsed_filings_raw" in raw_sql:
                    print(f"Step {idx} ({step_name}): skipped dry-run (depends on step 1 DDL)")
                else:
                    raise
        return 0

    print(f"=== Lesson 02.2 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    chunks: list[dict[str, object]] = []
    for idx, (step_name, raw_sql) in enumerate(steps, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name == "create_solution_parsed_filings_raw":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_parsed_filings_raw",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "02.2", "scope": "solution"},
            )
        elif step_name == "solution_chunk_600_tokens":
            chunks = rows

    assert len(chunks) >= 1, "Expected at least one semantic document chunk."
    assert all("chunk_id" in r and "start_page" in r and "content_preview" in r for r in chunks)
    print(f"Solution verified across {len(chunks)} page-tracked document chunk(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
