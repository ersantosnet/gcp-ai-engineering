"""Lesson 03.1 Solution — Lightning Engine (`2.3` Premium `runtime=native`) & `run-nqe-tool` Qualification."""

from __future__ import annotations

import argparse
import os
from contextlib import suppress
from typing import Any

from pyspark.sql import functions as F
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    build_spark_properties,
    get_spark_session,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "03_1_solution"

SAMPLE_APPS_RECOMMENDED_TSV = """application_id\tapp_name\tsupported_sql_duration_pct\tjni_transitions\testimated_speedup\trecommended_for_boost
app-20261108-001\tnyc-taxi-iceberg-feature-agg\t94.2\t0\t2.85\ttrue
app-20261108-002\tecommerce-order-join-rollup\t88.6\t1\t2.40\ttrue
app-20261108-003\tlegacy-row-python-udf-etl\t41.0\t9\t0.89\tfalse
"""


def build_validated_lightning_nqe_props(
    cfg: LabConfig,
    *,
    app_name: str = "m03-01-solution",
) -> dict[str, str]:
    """Build Managed Spark `2.3` Premium Lightning Engine NQE properties via `spark_ml_lab`."""
    props = build_spark_properties(
        cfg,
        app_name=app_name,
        runtime_version="2.3",
        enable_lightning_nqe=True,
    )
    assert props["dataproc.tier"] == "premium"
    assert props["spark.dataproc.engine"] == "lightningEngine"
    assert props["spark.dataproc.lightningEngine.runtime"] == "native"
    return props


def filter_apps_recommended_for_boost(
    apps_tsv: str = SAMPLE_APPS_RECOMMENDED_TSV,
    *,
    min_supported_pct: float = 70.0,
    max_jni_transitions: int = 2,
) -> list[dict[str, Any]]:
    """Parse `AppsRecommendedForBoost.tsv` from `run-nqe-tool` and return qualifying workloads."""
    qualifying: list[dict[str, Any]] = []
    lines = [ln.strip() for ln in apps_tsv.strip().splitlines() if ln.strip()]
    for row in lines[1:]:
        app_id, name, pct_s, jni_s, speedup_s, rec_s = row.split("\t")
        pct = float(pct_s)
        jni = int(jni_s)
        rec = rec_s.lower() == "true"
        if rec and pct >= min_supported_pct and jni <= max_jni_transitions:
            qualifying.append({
                "application_id": app_id,
                "app_name": name,
                "supported_sql_duration_pct": pct,
                "jni_transitions": jni,
                "estimated_speedup": float(speedup_s),
            })
    return qualifying


def run_solution(*, dry_run: bool = False) -> dict[str, Any]:
    """Validate or execute the Lesson 03.1 Lightning Engine NQE solution."""
    dry_run = bool(dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"})
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    props = build_validated_lightning_nqe_props(cfg)
    candidates = filter_apps_recommended_for_boost()
    result: dict[str, Any] = {
        "runtime_version": "2.3",
        "dataproc_tier": props["dataproc.tier"],
        "engine": props["spark.dataproc.engine"],
        "lightning_runtime": props["spark.dataproc.lightningEngine.runtime"],
        "qualifying_apps": [c["app_name"] for c in candidates],
    }

    if dry_run or not cfg.is_valid_project:
        print(
            f"[Lesson 03.1 Solution Dry-Run] runtime=2.3 | tier={result['dataproc_tier']} "
            f"| spark.dataproc.lightningEngine.runtime={result['lightning_runtime']} "
            f"| qualifying_apps={result['qualifying_apps']}"
        )
        return result

    try:
        verified_cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(f"[Lesson 03.1 Solution Preflight Fallback] {sanitize_text(str(exc), project_id=cfg.project_id)}")
        return result

    spark = get_spark_session(
        "m03-01-solution",
        session_key="m03-01-sol",
        runtime_version="2.3",
        enable_lightning_nqe=True,
        owner_tag=OWNER_TAG,
        config=verified_cfg,
    )
    try:
        agg_df = (
            spark.read.format("iceberg")
            .load(f"`{verified_cfg.biglake_catalog}`.silver.nyc_taxi_sample")
            .filter(F.col("fare_amount") > F.lit(0.0))
            .groupBy("passenger_count")
            .agg(
                F.count("*").alias("trips"),
                F.round(F.avg("total_amount"), 2).alias("avg_total"),
            )
        )
        result["group_count"] = int(agg_df.count())
        print(f"[Lesson 03.1 Solution Live] group_count={result['group_count']}")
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
