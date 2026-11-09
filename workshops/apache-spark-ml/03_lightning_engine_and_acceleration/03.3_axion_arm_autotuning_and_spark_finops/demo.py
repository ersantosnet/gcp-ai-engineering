"""Lesson 03.3 Demo — Google Axion ARM (`c4a`), Serverless Autotuning, `venv-pack` & DWS Flex Start FinOps."""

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

OWNER_TAG = "03_3_axion_autotuning_finops"
DEFAULT_AUTOTUNING_SCENARIOS: tuple[str, ...] = ("SCALING", "BROADCAST_HASH_JOIN", "MEMORY")


def build_axion_autotuned_dws_batch_spec(
    cfg: LabConfig,
    *,
    batch_id: str = "m03-03-axion-autotune-dws",
    driver_machine_type: str = "c4a-standard-4",
    executor_machine_type: str = "c4a-standard-8",
    dws_allocation_timeout: str = "1800s",
    autotuning_scenarios: tuple[str, ...] = DEFAULT_AUTOTUNING_SCENARIOS,
) -> dict[str, Any]:
    """Build a Serverless Batch spec combining Axion ARM (`c4a`), Autotuning, `venv-pack`, and DWS."""
    bucket = cfg.gcs_staging_bucket or f"{cfg.masked_project_id}-spark-ml-staging"
    venv_uri = (
        cfg.venv_archive_gcs_uri
        or f"gs://{bucket}/envs/spark_ml_venv.tar.gz#environment"
    )
    extra_properties = {
        "spark.dataproc.driver.machineType": driver_machine_type,
        "spark.dataproc.executor.machineType": executor_machine_type,
        "spark.dataproc.autotuning.scenarios": ",".join(autotuning_scenarios),
    }
    spec = build_serverless_batch_spec(
        f"gs://{bucket}/jobs/m03_03_axion_finops_job.py",
        batch_id,
        cfg,
        runtime_version="3.0",
        enable_dws_flex_start=True,
        dws_allocation_timeout=dws_allocation_timeout,
        venv_archive_gcs_uri=venv_uri,
        extra_properties=extra_properties,
        ttl_seconds=3600,
    )
    spec["batch"]["runtime_config"]["autotuning_config"] = {
        "scenarios": list(autotuning_scenarios),
    }
    spec["packaging_tool"] = "venv-pack"
    return spec


def run_demo(*, dry_run: bool = False) -> dict[str, Any]:
    """Execute or dry-run Lesson 03.3 Axion ARM (`c4a`), Autotuning, `venv-pack` & DWS FinOps."""
    dry_run = bool(dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"})
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    spec = build_axion_autotuned_dws_batch_spec(cfg)
    props = spec["batch"]["runtime_config"]["properties"]
    autotune_scenarios = spec["batch"]["runtime_config"]["autotuning_config"]["scenarios"]
    archives = spec["batch"]["pyspark_batch"].get("archive_uris", [])

    summary: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "driver_machine_type": props["spark.dataproc.driver.machineType"],
        "executor_machine_type": props["spark.dataproc.executor.machineType"],
        "autotuning_scenarios": autotune_scenarios,
        "packaging_tool": spec["packaging_tool"],
        "archive_uris": [sanitize_text(u, project_id=cfg.project_id) for u in archives],
        "pyspark_python": props["spark.pyspark.python"],
        "provisioning_mode": props["spark.dataproc.executor.provisioning.mode"],
        "allocationTimeout": props["spark.dataproc.executor.provisioning.allocationTimeout"],
    }

    if dry_run or not cfg.is_valid_project:
        print(
            f"[Lesson 03.3 Dry-Run] project={summary['project']} "
            f"| driver={summary['driver_machine_type']} | executor={summary['executor_machine_type']}"
        )
        print(
            f"  Autotuning scenarios : {summary['autotuning_scenarios']}\n"
            f"  venv-pack archive    : {summary['archive_uris'][0]} -> {summary['pyspark_python']}\n"
            f"  DWS Flex Start queue : mode={summary['provisioning_mode']} | allocationTimeout={summary['allocationTimeout']}"
        )
        return summary

    try:
        verified_cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(f"[Lesson 03.3 Preflight Fallback] {sanitize_text(str(exc), project_id=cfg.project_id)}")
        return summary

    spark = get_spark_session(
        "m03-03-axion-finops",
        session_key="m03-03-finops",
        runtime_version="3.0",
        owner_tag=OWNER_TAG,
        config=verified_cfg,
    )
    try:
        gold_df = (
            spark.read.format("iceberg")
            .load(f"`{verified_cfg.biglake_catalog}`.gold.customer_order_features")
            .groupBy("status")
            .agg(
                F.count("*").alias("customer_count"),
                F.round(F.avg("order_item_count"), 2).alias("avg_items"),
            )
        )
        summary["status_groups_profiled"] = int(gold_df.count())
        print(f"[Lesson 03.3 Live] status_groups_profiled={summary['status_groups_profiled']}")
    finally:
        with suppress(Exception):
            spark.stop()
        teardown_owner(OWNER_TAG, config=verified_cfg)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Validate Axion/Autotuning/DWS spec offline")
    args = parser.parse_args()
    run_demo(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
