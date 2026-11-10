# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
"""Lesson 02.2 Exercise — Delta Lake 4.x UniForm, Change Data Feed (CDF) & Liquid Clustering.

Complete the TODO tasks below to configure a Delta Lake 4.x feature table with
Hilbert-curve Liquid Clustering (`CLUSTER BY`), Universal Format (`UniForm`),
Change Data Feed (`readChangeFeed`), and `DeletionVectors` compatibility checks.
"""

from __future__ import annotations

from typing import Any

from spark_ml_lab import LabConfig


def build_delta_uniform_spec_and_validate(
    table_fqn: str = "project_lakehouse.spark_ml_workshop.gold_zone_features_delta",
    cluster_keys: tuple[str, str] = ("pickup_zone", "rate_code"),
    enable_deletion_vectors: bool = False,
    iceberg_reader_version: int = 2,
) -> dict[str, Any]:
    """Build and validate a Delta Lake 4.x `UniForm` + `CLUSTER BY` + CDF specification.

    Tasks:
      1. If `enable_deletion_vectors` is `True` while `iceberg_reader_version < 3`,
         raise a `ValueError` explaining the `DeletionVectors` vs Iceberg v2 `UniForm`
         reader incompatibility.
      2. Construct the `CREATE TABLE IF NOT EXISTS ... USING DELTA CLUSTER BY (...)`
         DDL with `'delta.columnMapping.mode' = 'name'`,
         `'delta.universalFormat.enabledFormats' = 'iceberg'`,
         `'delta.enableChangeDataFeed' = 'true'`, and
         `'delta.enableDeletionVectors' = 'false'`.
      3. Return a dictionary containing `"create_table_sql"`, `"optimize_sql"`,
         `"cdf_options"` (`{"readChangeFeed": "true", "startingVersion": "0"}`),
         and `"reorg_purge_sql"`.
    """
    # TODO(student): Implement the Delta 4.x UniForm + Liquid Clustering + CDF
    # specification and DeletionVectors compatibility guard.
    raise NotImplementedError(
        "TODO(student): Complete build_delta_uniform_spec_and_validate in Lesson 02.2 exercise.py."
    )


def main() -> None:
    """Run the Lesson 02.2 student exercise stub."""
    cfg = LabConfig(project_id="my-project-id")
    table_fqn = f"{cfg.biglake_catalog}.{cfg.bq_dataset}.gold_zone_features_delta"
    spec = build_delta_uniform_spec_and_validate(table_fqn=table_fqn)
    print(f"Verified Lesson 02.2 spec keys: {sorted(spec.keys())}")


if __name__ == "__main__":
    main()
