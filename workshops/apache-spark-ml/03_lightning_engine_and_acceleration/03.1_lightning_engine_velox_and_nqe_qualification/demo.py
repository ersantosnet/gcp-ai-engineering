"""Lesson 03.1 Demo — Lightning Engine (`2.3` Premium `runtime=native`) & `run-nqe-tool` Qualification."""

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
    build_spark_properties,
    get_spark_session,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "03_1_lightning_nqe"

SAMPLE_APPS_RECOMMENDED_TSV = """application_id\tapp_name\tsupported_sql_duration_pct\tjni_transitions\testimated_speedup\trecommended_for_boost
app-20261108-001\tnyc-taxi-iceberg-feature-agg\t94.2\t0\t2.85\ttrue
app-20261108-002\tecommerce-order-join-rollup\t88.6\t1\t2.40\ttrue
app-20261108-003\tlegacy-row-python-udf-etl\t41.0\t9\t0.89\tfalse
"""

SAMPLE_UNSUPPORTED_OPERATORS_TSV = """application_id\toperator_name\tfallback_reason\toccurrence_count
app-20261108-003\tBatchEvalPython\tOpaque row-based Python UDF forces ColumnarToRow fallback\t9
app-20261108-002\t ObjectHashAggregate\tTypedImperativeAggregate falls back to JVM hash aggregate\t1
"""


def parse_nqe_qualification_tsv(
    apps_tsv: str = SAMPLE_APPS_RECOMMENDED_TSV,
    unsupported_tsv: str = SAMPLE_UNSUPPORTED_OPERATORS_TSV,
    *,
    min_supported_pct: float = 70.0,
) -> dict[str, Any]:
    """Parse `run-nqe-tool` `AppsRecommendedForBoost.tsv` and `UnsupportedOperators.tsv` outputs."""
    recommended_apps: list[dict[str, Any]] = []
    rejected_apps: list[dict[str, Any]] = []

    lines = [ln.strip() for ln in apps_tsv.strip().splitlines() if ln.strip()]
    for row in lines[1:]:
        app_id, name, pct_s, jni_s, speedup_s, rec_s = row.split("\t")
        record = {
            "application_id": app_id,
            "app_name": name,
            "supported_sql_duration_pct": float(pct_s),
            "jni_transitions": int(jni_s),
            "estimated_speedup": float(speedup_s),
            "recommended_for_boost": rec_s.lower() == "true",
        }
        if record["recommended_for_boost"] and record["supported_sql_duration_pct"] >= min_supported_pct:
            recommended_apps.append(record)
        else:
            rejected_apps.append(record)

    unsupported_ops: list[dict[str, Any]] = []
    u_lines = [ln.strip() for ln in unsupported_tsv.strip().splitlines() if ln.strip()]
    for row in u_lines[1:]:
        app_id, op_name, reason, cnt_s = row.split("\t")
        unsupported_ops.append({
            "application_id": app_id,
            "operator_name": op_name,
            "fallback_reason": reason,
            "occurrence_count": int(cnt_s),
        })

    return {
        "tool": "run-nqe-tool",
        "artifacts": ("AppsRecommendedForBoost.tsv", "UnsupportedOperators.tsv"),
        "recommended_apps": recommended_apps,
        "rejected_apps": rejected_apps,
        "unsupported_operators": unsupported_ops,
    }


def build_lightning_nqe_configuration(cfg: LabConfig) -> dict[str, Any]:
    """Build verified Managed Spark `2.3` Premium Lightning Engine NQE session & batch specs."""
    session_props = build_spark_properties(
        cfg,
        app_name="m03-01-lightning-nqe",
        runtime_version="2.3",
        enable_lightning_nqe=True,
    )
    batch_spec = build_serverless_batch_spec(
        f"gs://{cfg.gcs_staging_bucket}/jobs/m03_01_lightning_nqe.py",
        "m03-01-lightning-nqe-batch",
        cfg,
        runtime_version="2.3",
        enable_lightning_nqe=True,
    )
    assert session_props["dataproc.tier"] == "premium"
    assert session_props["spark.dataproc.engine"] == "lightningEngine"
    assert session_props["spark.dataproc.lightningEngine.runtime"] == "native"
    return {
        "runtime_version": "2.3",
        "gce_supported_image": "3.0.2+",
        "dataproc_tier": session_props["dataproc.tier"],
        "engine": session_props["spark.dataproc.engine"],
        "lightning_runtime": session_props["spark.dataproc.lightningEngine.runtime"],
        "session_properties": session_props,
        "batch_spec": batch_spec,
    }


def run_demo(*, dry_run: bool = False) -> dict[str, Any]:
    """Execute or dry-run Lesson 03.1 Lightning Engine NQE & `run-nqe-tool` qualification."""
    dry_run = bool(dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"})
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    nqe_cfg = build_lightning_nqe_configuration(cfg)
    qual_report = parse_nqe_qualification_tsv()

    summary: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "runtime_version": nqe_cfg["runtime_version"],
        "dataproc_tier": nqe_cfg["dataproc_tier"],
        "engine": nqe_cfg["engine"],
        "spark.dataproc.lightningEngine.runtime": nqe_cfg["lightning_runtime"],
        "qualification_tool": qual_report["tool"],
        "recommended_count": len(qual_report["recommended_apps"]),
        "unsupported_op_count": len(qual_report["unsupported_operators"]),
    }

    if dry_run or not cfg.is_valid_project:
        print(
            f"[Lesson 03.1 Dry-Run] project={summary['project']} "
            f"| runtime={summary['runtime_version']} | tier={summary['dataproc_tier']}"
        )
        print(
            f"  spark.dataproc.engine                  = {summary['engine']}\n"
            f"  spark.dataproc.lightningEngine.runtime = {summary['spark.dataproc.lightningEngine.runtime']}"
        )
        print(
            f"  run-nqe-tool AppsRecommendedForBoost   = {summary['recommended_count']} recommended "
            f"| {summary['unsupported_op_count']} unsupported operator entries"
        )
        return summary

    try:
        verified_cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(f"[Lesson 03.1 Preflight Fallback] {sanitize_text(str(exc), project_id=cfg.project_id)}")
        return summary

    spark = get_spark_session(
        "m03-01-lightning-nqe",
        session_key="m03-01-nqe",
        runtime_version="2.3",
        enable_lightning_nqe=True,
        owner_tag=OWNER_TAG,
        config=verified_cfg,
    )
    try:
        taxi_agg_df = (
            spark.read.format("iceberg")
            .load(f"`{verified_cfg.biglake_catalog}`.silver.nyc_taxi_sample")
            .filter(F.col("fare_amount") > F.lit(0.0))
            .groupBy("PULocationID")
            .agg(
                F.count("*").alias("trip_count"),
                F.round(F.avg("fare_amount"), 2).alias("avg_fare"),
                F.round(F.sum("total_amount"), 2).alias("gross_revenue"),
            )
            .orderBy(F.desc("trip_count"))
        )
        summary["top_zones_aggregated"] = int(taxi_agg_df.limit(10).count())
        print(f"[Lesson 03.1 Live] top_zones_aggregated={summary['top_zones_aggregated']}")
    finally:
        with suppress(Exception):
            spark.stop()
        teardown_owner(OWNER_TAG, config=verified_cfg)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Validate NQE config & TSV parser offline")
    args = parser.parse_args()
    run_demo(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
