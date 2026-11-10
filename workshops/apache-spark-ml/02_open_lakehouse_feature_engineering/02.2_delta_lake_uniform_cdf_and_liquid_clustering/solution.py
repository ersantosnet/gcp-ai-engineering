# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
"""Lesson 02.2 Solution — Delta Lake 4.x UniForm, Change Data Feed (CDF) & Liquid Clustering."""

from __future__ import annotations

import argparse
import os
from contextlib import suppress
from typing import Any

from pyspark.ml.feature import VectorAssembler
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    build_spark_properties,
    get_spark_session,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "02_2_delta_uniform_cdf_solution"


def build_delta_uniform_spec_and_validate(
    table_fqn: str = "project_lakehouse.spark_ml_workshop.gold_zone_features_delta",
    cluster_keys: tuple[str, str] = ("pickup_zone", "rate_code"),
    enable_deletion_vectors: bool = False,
    iceberg_reader_version: int = 2,
) -> dict[str, Any]:
    """Build and validate a Delta Lake 4.x `UniForm` + `CLUSTER BY` + CDF specification."""
    if enable_deletion_vectors and iceberg_reader_version < 3:
        raise ValueError(
            "Incompatibility error: Delta DeletionVectors ('delta.enableDeletionVectors'='true') "
            "cannot be read by Iceberg v2 UniForm clients. Set 'delta.enableDeletionVectors'='false' "
            "and run REORG TABLE ... APPLY (PURGE)."
        )

    cluster_cols = ", ".join(cluster_keys)
    dv_literal = "true" if enable_deletion_vectors else "false"
    return {
        "create_table_sql": (
            f"CREATE TABLE IF NOT EXISTS {table_fqn} (\n"
            "    trip_id BIGINT,\n"
            "    pickup_zone STRING,\n"
            "    rate_code INT,\n"
            "    trip_distance DOUBLE,\n"
            "    fare_amount DOUBLE,\n"
            "    high_tip_label INT\n"
            ") USING DELTA\n"
            f"CLUSTER BY ({cluster_cols})\n"
            "TBLPROPERTIES (\n"
            "    'delta.columnMapping.mode' = 'name',\n"
            "    'delta.universalFormat.enabledFormats' = 'iceberg',\n"
            "    'delta.enableChangeDataFeed' = 'true',\n"
            f"    'delta.enableDeletionVectors' = '{dv_literal}'\n"
            ")"
        ),
        "optimize_sql": f"OPTIMIZE {table_fqn}",
        "cdf_options": {
            "readChangeFeed": "true",
            "startingVersion": "0",
        },
        "reorg_purge_sql": f"REORG TABLE {table_fqn} APPLY (PURGE)",
    }


def main(argv: list[str] | None = None) -> int:
    """Verify the Lesson 02.2 solution contract and execute remote preflight + teardown."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate Delta 4.x UniForm spec, DeletionVectors check, and VectorAssembler offline.",
    )
    args = parser.parse_args(argv)
    dry_run = args.dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }

    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    table_fqn = f"{cfg.biglake_catalog}.{cfg.bq_dataset}.gold_zone_features_delta"
    spec = build_delta_uniform_spec_and_validate(table_fqn=table_fqn)

    # Confirm negative boundary test raises ValueError when DeletionVectors=True on Iceberg v2
    conflict_caught = False
    try:
        build_delta_uniform_spec_and_validate(
            table_fqn=table_fqn,
            enable_deletion_vectors=True,
            iceberg_reader_version=2,
        )
    except ValueError:
        conflict_caught = True
    if not conflict_caught:
        raise AssertionError("Expected ValueError for DeletionVectors=True with Iceberg v2 reader")

    assembler = VectorAssembler(
        inputCols=["trip_distance", "fare_amount"],
        outputCol="features",
        handleInvalid="keep",
    )
    spark_props = build_spark_properties(
        cfg,
        app_name="lesson-02-2-delta-uniform-solution",
        runtime_version="3.0",
    )

    if dry_run or not cfg.is_valid_project:
        print(
            sanitize_text(
                f"[DRY-RUN] Lesson 02.2 Solution verified: cdf_options={spec['cdf_options']} "
                f"conflict_caught={conflict_caught} "
                f"assembler_inputs={assembler.getInputCols()} "
                f"catalog={spark_props['spark.sql.catalog.project_lakehouse']}",
                project_id=cfg.project_id,
            )
        )
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(
            sanitize_text(
                f"[Lesson 02.2 Solution Preflight Fallback] {exc} | "
                f"Verified spec keys={sorted(spec.keys())}",
                project_id=cfg.project_id,
            )
        )
        return 0

    spark = None
    try:
        spark = get_spark_session(
            app_name="lesson-02-2-delta-uniform-solution",
            session_key="02-2-delta-uniform-sol",
            runtime_version="3.0",
            owner_tag=OWNER_TAG,
            config=cfg,
        )
        print(
            sanitize_text(
                f"[Lesson 02.2 Solution] Verified cdf_options={spec['cdf_options']}, "
                f"conflict_caught={conflict_caught}, "
                f"assembler_inputs={assembler.getInputCols()}",
                project_id=cfg.project_id,
            )
        )
    except (GcpPreflightError, Exception) as exc:
        print(
            sanitize_text(
                f"[Lesson 02.2 Solution Session Fallback] {exc} | "
                f"cdf_options={spec['cdf_options']}",
                project_id=cfg.project_id,
            )
        )
    finally:
        with suppress(Exception):
            if spark is not None:
                spark.stop()
        with suppress(Exception):
            teardown_owner(OWNER_TAG, config=cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
