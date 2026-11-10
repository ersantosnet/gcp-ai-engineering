# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
"""Lesson 02.1 Exercise — Apache Iceberg WAP, Time Travel & Small-File Compaction.

Complete the three TODO tasks below to build an end-to-end Write-Audit-Publish
(WAP), point-in-time `TIMESTAMP AS OF` extraction, and `rewrite_data_files`
compaction plan on Google Cloud BigLake Metastore (`project_lakehouse`).
"""

from __future__ import annotations

from typing import Any

from spark_ml_lab import LabConfig


def build_iceberg_wap_and_timetravel_plan(
    catalog: str = "project_lakehouse",
    namespace: str = "spark_ml_workshop",
    table: str = "silver_yellow_trips_iceberg",
    wap_branch: str = "wap_feature_audit_2026_03",
    as_of_timestamp: str = "2026-03-01 00:00:00",
    target_file_size_bytes: int = 536870912,
) -> dict[str, Any]:
    """Return the verified Iceberg v2 WAP, Time Travel, Compaction, and PyIceberg contract.

    Tasks:
      1. Construct the `CREATE TABLE IF NOT EXISTS` DDL for `USING iceberg` with
         `'format-version' = '2'` and `'write.wap.enabled' = 'true'`.
      2. Construct the `CALL <catalog>.system.fast_forward(...)` statement, the
         `TIMESTAMP AS OF` point-in-time query, and the
         `CALL <catalog>.system.rewrite_data_files(...)` binpack compaction call.
      3. Build a 7-field `pyiceberg.schema.Schema` matching the feature table and
         return a dict containing keys:
           - `"create_table_sql"`
           - `"fast_forward_sql"`
           - `"time_travel_sql"`
           - `"rewrite_data_files_sql"`
           - `"pyiceberg_schema"`
    """
    # TODO(student): Implement the Iceberg v2 WAP + Time Travel + Compaction SQL
    # plan and PyIceberg Schema inspection contract.
    raise NotImplementedError(
        "TODO(student): Complete build_iceberg_wap_and_timetravel_plan in Lesson 02.1 exercise.py."
    )


def main() -> None:
    """Run the Lesson 02.1 student exercise stub."""
    cfg = LabConfig(project_id="my-project-id")
    plan = build_iceberg_wap_and_timetravel_plan(
        catalog=cfg.biglake_catalog,
        namespace=cfg.bq_dataset,
    )
    print(f"Verified Lesson 02.1 plan keys: {sorted(plan.keys())}")


if __name__ == "__main__":
    main()
