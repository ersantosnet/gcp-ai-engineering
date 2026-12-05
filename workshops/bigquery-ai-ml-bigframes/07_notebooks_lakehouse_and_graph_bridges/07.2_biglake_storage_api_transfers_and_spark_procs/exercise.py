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
"""Lesson 07.2 Exercise: BigLake Parquet Governance, Storage Read API & Billing Advisor.

Complete the TODO functions below, then compare against `solution.py`.
Run `--print-plan` to inspect the exercise scaffold offline.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_biglake_storage_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build SQL steps exporting Parquet, creating `solution_biglake_shipments_parquet`, and auditing storage.

    TODO:
      1. Export `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments` to
         `gs://${GCS_BUCKET}/lakehouse/solution_shipments/part-*.parquet` (`format = 'PARQUET'`).
      2. Create `solution_biglake_shipments_parquet` WITH CONNECTION
         `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`.
      3. Query dataset-scoped `INFORMATION_SCHEMA.TABLES` joined with
         `INFORMATION_SCHEMA.TABLE_OPTIONS` to classify `EXTERNAL` BigLake tables
         vs. `BASE TABLE` native Capacitor tables (dataset IAM requires no
         project-level `roles/bigquery.resourceViewer`).
    """
    del cfg
    raise NotImplementedError(
        "TODO (Lesson 07.2): Implement build_biglake_storage_steps(cfg) for BigLake Parquet "
        "export, external table creation, and dataset INFORMATION_SCHEMA.TABLES audit. "
        "See exercise.sql and solution.py for guidance."
    )


def stream_carrier_arrow_batch(cfg: BqAiConfig, *, carrier: str = "PacificFreight") -> dict[str, Any]:
    """Stream projected Arrow batches for a single carrier via `BigQueryReadClient`.

    TODO:
      Configure `types.ReadSession.TableReadOptions` with `selected_fields` and
      `row_restriction = f"carrier = '{carrier}'"` using `DataFormat.ARROW`.
    """
    del cfg, carrier
    raise NotImplementedError(
        "TODO (Lesson 07.2): Implement stream_carrier_arrow_batch(cfg) using "
        "`google.cloud.bigquery_storage.BigQueryReadClient` and `DataFormat.ARROW`."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 07.2 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 07.2 Exercise Plan ===")
        print(f"Connection: {cfg.bq_connection_fqn} | Bucket: {cfg.gcs_bucket_uri}")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_biglake_storage_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
