"""Lesson 03.3 Solution — Google Axion ARM (`c4a`), Serverless Autotuning, `venv-pack` & DWS FinOps."""

from __future__ import annotations

import argparse
import os
from contextlib import suppress
from typing import Any

from pyspark.sql import functions as F
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    build_serverless_batch_spec,
    get_spark_session,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "03_3_solution"


def build_finops_serverless_batch_spec(
    cfg: LabConfig,
    *,
    batch_id: str = "m03-03-finops-solution",
    executor_machine_type: str = "c4a-standard-8",
    dws_allocation_timeout: str = "1800s",
    autotuning_scenarios: tuple[str, ...] = ("SCALING", "BROADCAST_HASH_JOIN", "MEMORY"),
) -> dict[str, Any]:
    """Build a FinOps-optimized Serverless Batch spec using `build_serverless_batch_spec`."""
    bucket = cfg.gcs_staging_bucket or f"{cfg.masked_project_id}-spark-ml-staging"
    venv_uri = (
        cfg.venv_archive_gcs_uri
        or f"gs://{bucket}/envs/spark_ml_venv.tar.gz#environment"
    )
    spec = build_serverless_batch_spec(
        f"gs://{bucket}/jobs/m03_03_finops_solution.py",
        batch_id,
        cfg,
        runtime_version="3.0",
        enable_dws_flex_start=True,
        dws_allocation_timeout=dws_allocation_timeout,
        venv_archive_gcs_uri=venv_uri,
        extra_properties={
            "spark.dataproc.driver.machineType": "c4a-standard-4",
            "spark.dataproc.executor.machineType": executor_machine_type,
            "spark.dataproc.autotuning.scenarios": ",".join(autotuning_scenarios),
        },
        ttl_seconds=3600,
    )
    spec["batch"]["runtime_config"]["autotuning_config"] = {
        "scenarios": list(autotuning_scenarios),
    }
    spec["packaging_tool"] = "venv-pack"
    return spec


def run_solution(*, dry_run: bool = False) -> dict[str, Any]:
    """Validate or execute the Lesson 03.3 Axion ARM / Autotuning / `venv-pack` / DWS solution."""
    dry_run = bool(dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"})
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    spec = build_finops_serverless_batch_spec(cfg)
    props = spec["batch"]["runtime_config"]["properties"]
    result: dict[str, Any] = {
        "driver_machine": props["spark.dataproc.driver.machineType"],
        "executor_machine": props["spark.dataproc.executor.machineType"],
        "autotuning_scenarios": spec["batch"]["runtime_config"]["autotuning_config"]["scenarios"],
        "packaging_tool": spec["packaging_tool"],
        "pyspark_python": props["spark.pyspark.python"],
        "allocationTimeout": props["spark.dataproc.executor.provisioning.allocationTimeout"],
    }

    if dry_run or not cfg.is_valid_project:
        print(
            f"[Lesson 03.3 Solution Dry-Run] executor={result['executor_machine']} "
            f"| autotuning={result['autotuning_scenarios']} "
            f"| tool={result['packaging_tool']} "
            f"| allocationTimeout={result['allocationTimeout']}"
        )
        return result

    try:
        verified_cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(f"[Lesson 03.3 Solution Preflight Fallback] {sanitize_text(str(exc), project_id=cfg.project_id)}")
        return result

    spark = get_spark_session(
        "m03-03-solution",
        session_key="m03-03-sol",
        runtime_version="3.0",
        owner_tag=OWNER_TAG,
        config=verified_cfg,
    )
    try:
        cnt = (
            spark.read.format("iceberg")
            .load(f"`{verified_cfg.biglake_catalog}`.gold.customer_order_features")
            .filter(F.col("order_item_count") >= F.lit(1))
            .count()
        )
        result["gold_rows_verified"] = int(cnt)
        print(f"[Lesson 03.3 Solution Live] gold_rows_verified={result['gold_rows_verified']}")
    finally:
        with suppress(Exception):
            spark.stop()
        teardown_owner(OWNER_TAG, config=verified_cfg)

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Run offline validation")
    args = parser.parse_args()
    run_solution(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
