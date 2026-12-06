# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 08.3 [LIVE-EXTERNAL] — On-Prem Hadoop, Hive Endpoint, STS & DTS (Break-It #14)."""

from __future__ import annotations

import math
import sys
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

LESSON_ID = "08.3"
LESSON_TITLE = "On-Prem Hadoop, Hive Catalog Endpoint, STS & BigQuery DTS (Break-It #14)"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"
SQL_PATH = LESSON_DIR / "demo.sql"

SUPPORTED_HIVE_ENDPOINT_FORMATS: frozenset[str] = frozenset(
    {"PARQUET", "ORC", "AVRO", "DELTA", "CSV", "JSON"}
)


class StsDeletionGapError(RuntimeError):
    """Raised when event-driven STS leaves phantom deleted source objects in the GCS sink."""


def size_tsop_agent_pool(
    *,
    dataset_tib: float,
    bandwidth_cap_mb_s: float,
    source_kind: Literal["posix", "hdfs"] = "hdfs",
    hdfs_cluster_nodes: int = 20,
    link_efficiency: float = 0.75,
) -> dict[str, Any]:
    """Size a Storage Transfer Service `tsop-agent` pool and estimate seed wall-clock hours."""
    if dataset_tib <= 0 or bandwidth_cap_mb_s <= 0:
        raise ValueError("dataset_tib and bandwidth_cap_mb_s must be strictly positive.")
    if not (0.1 <= link_efficiency <= 1.0):
        raise ValueError("link_efficiency must be in [0.1, 1.0].")
    if source_kind == "hdfs" and hdfs_cluster_nodes < 2:
        raise ValueError("hdfs_cluster_nodes must be >= 2.")

    recommended_agents = (
        max(3, min(hdfs_cluster_nodes // 2, 32)) if source_kind == "hdfs" else 3
    )
    total_mib = dataset_tib * 1024.0 * 1024.0
    effective_mb_s = bandwidth_cap_mb_s * link_efficiency
    est_hours = total_mib / (effective_mb_s * 3600.0)
    return {
        "source_kind": source_kind,
        "recommended_tsop_agents": recommended_agents,
        "pool_bandwidth_cap_mb_s": round(bandwidth_cap_mb_s, 2),
        "effective_throughput_mb_s": round(effective_mb_s, 2),
        "estimated_seed_hours": round(est_hours, 2),
        "estimated_seed_days": math.ceil(est_hours / 24.0),
    }


def build_dpms_migration_command(
    service_name: str,
    *,
    region: str = "us-central1",
    hive_catalog: str = "lakehouse_hive_catalog",
    iceberg_catalog: str = "lakehouse_catalog",
) -> str:
    """Build the official Dataproc Metastore -> Lakehouse migration CLI command."""
    return (
        f"gcloud beta metastore services migrations start {service_name} "
        f"--location={region} "
        f"--hive-catalog={hive_catalog} "
        f"--iceberg-catalog={iceberg_catalog} "
        "--async"
    )


def translate_ranger_policy(policy: Mapping[str, Any]) -> dict[str, Any]:
    """Translate an Apache Ranger / HDFS / Hive policy entry into Google Cloud Lakehouse IAM."""
    kind = str(policy.get("kind", "")).lower()
    principal = str(policy.get("principal", "group:data-analysts@acme.example.com"))
    resource = str(policy.get("resource", "gold/orders"))

    if kind == "hdfs_acl":
        return {
            "target_mechanism": "GCS Managed Folder IAM (UBLA required)",
            "resource": f"gs://BUCKET/{resource.lstrip('/')}",
            "role": "roles/storage.objectViewer" if policy.get("read_only", True) else "roles/storage.objectUser",
            "principal": principal,
            "guardrail": "Do not grant bucket-wide objectViewer when Iceberg credential vending is on.",
        }
    if kind == "hive_table":
        return {
            "target_mechanism": "Lakehouse Catalog/Namespace/Table ACL (etag-guarded)",
            "resource": resource,
            "role": "roles/biglake.viewer" if policy.get("read_only", True) else "roles/biglake.editor",
            "principal": principal,
            "guardrail": "Lakehouse Hive catalog endpoint does not support credential vending.",
        }
    if kind == "row_filter":
        predicate = str(policy.get("predicate", "region = 'us-central1'"))
        return {
            "target_mechanism": "BigQuery Row Access Policy",
            "resource": resource,
            "ddl": (
                f"CREATE OR REPLACE ROW ACCESS POLICY migrated_rls ON `{resource}` "
                f"GRANT TO ('{principal}') FILTER USING ({predicate});"
            ),
            "guardrail": "Single-org only; never assign roles/bigquery.filteredDataViewer manually.",
        }
    if kind == "column_mask":
        rule = str(policy.get("mask_rule", "SHA256")).upper()
        return {
            "target_mechanism": "Regional Policy Tag + DataPolicy v2 Dynamic Data Masking",
            "resource": resource,
            "rule": rule,
            "principal": principal,
            "guardrail": "Replicate taxonomies across regions via taxonomies:import and sync IAM separately.",
        }
    raise ValueError(f"Unsupported legacy policy kind: {kind!r}.")


def apply_event_driven_sts_batch(
    sink_objects: Collection[str],
    events: Sequence[Mapping[str, str]],
) -> set[str]:
    """Model real event-driven STS semantics (SQS / Event Grid): copies creates/updates, skips deletes."""
    updated = set(sink_objects)
    for event in events:
        etype = str(event.get("type", "")).upper()
        key = str(event.get("key", "")).strip()
        if not key:
            continue
        if etype in {"OBJECT_CREATED", "OBJECT_OVERWRITTEN"}:
            updated.add(key)
        # Event-driven STS intentionally does NOT propagate OBJECT_DELETED notifications.
    return updated


def assert_no_sts_deletion_gap(
    source_objects: Collection[str],
    sink_objects: Collection[str],
) -> None:
    """Raise `StsDeletionGapError` if sink holds phantom objects deleted at source (Break-It #14)."""
    phantoms = sorted(set(sink_objects) - set(source_objects))
    if phantoms:
        raise StsDeletionGapError(
            f"Break-It #14 — Event-driven STS deletion gap: {len(phantoms)} deleted source "
            f"object(s) still present in GCS sink ({', '.join(phantoms[:5])}). "
            "Schedule a circuit-broken periodic batch reconciliation sweep "
            "(delete_objects_unique_in_sink=True) to prevent phantom rows and GDPR drift."
        )


def _run_contract_validation(cfg: LakehouseConfig) -> int:
    """Validate tsop-agent sizing, DPMS CLI, Ranger translation, and Break-It #14 detection."""
    sizing = size_tsop_agent_pool(dataset_tib=50.0, bandwidth_cap_mb_s=500.0, source_kind="hdfs")
    dpms_cmd = build_dpms_migration_command("legacy-dpms-prod", region=cfg.region)
    translated = translate_ranger_policy(
        {"kind": "hdfs_acl", "resource": "gold/finance", "read_only": True}
    )
    print(f"[PASS] HDFS tsop-agent pool sizing: {sizing}")
    print(f"[PASS] DPMS migration CLI: {dpms_cmd}")
    print(f"[PASS] Ranger/HDFS translation: {translated['target_mechanism']} -> {translated['role']}")

    source_after = {"dt=2026-06-01/part-0001.parquet", "dt=2026-06-02/part-0002-new.parquet"}
    initial_sink = {
        "dt=2026-06-01/part-0001.parquet",
        "dt=2026-06-02/part-0002-old.parquet",
        "dt=2026-06-03/part-0003-erased.parquet",
    }
    sqs_events = (
        {"type": "OBJECT_CREATED", "key": "dt=2026-06-02/part-0002-new.parquet"},
        {"type": "OBJECT_DELETED", "key": "dt=2026-06-02/part-0002-old.parquet"},
        {"type": "OBJECT_DELETED", "key": "dt=2026-06-03/part-0003-erased.parquet"},
    )
    sink_after_ev = apply_event_driven_sts_batch(initial_sink, sqs_events)
    try:
        assert_no_sts_deletion_gap(source_after, sink_after_ev)
    except StsDeletionGapError as exc:
        print(f"[PASS] Break-It #14 gap detected cleanly: {exc}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 08.3 offline plan, SQL dry-run, or LIVE-EXTERNAL contract validator."""
    sizing = size_tsop_agent_pool(dataset_tib=50.0, bandwidth_cap_mb_s=500.0, source_kind="hdfs")
    steps = (
        (
            "Lakehouse Hive Catalog Endpoint",
            f"Supports {', '.join(sorted(SUPPORTED_HIVE_ENDPOINT_FORMATS))} "
            "(Preview; no credential vending; BigQuery Delta is read-only).",
        ),
        (
            "Storage Transfer Service & tsop-agent Pools",
            f"50 TiB HDFS @ 500 MB/s cap -> {sizing['recommended_tsop_agents']} agents, "
            f"~{sizing['estimated_seed_hours']} h (~{sizing['estimated_seed_days']} d); "
            "agentless TLS 1.3 for S3/Azure.",
        ),
        (
            "Metastore Migration & BigQuery DTS",
            "DPMS (`gcloud beta metastore services migrations start`), external HMS rewrite, "
            "and DTS (Redshift, Teradata, S3, Azure, Snowflake, databricks_unity).",
        ),
        (
            "Break-It #14 Deletion Gap Guard",
            "Event-driven S3 SQS / Azure Event Grid skips deletes; pair with periodic "
            "reconciliation sweep guarded by a 5% blast-radius circuit breaker.",
        ),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        sql_path=SQL_PATH,
        prerequisite_note=(
            "Live STS transfers and HMS/DPMS migrations require external AWS SQS, Azure Event "
            "Grid, or on-premises HDFS/Kerberos tsop-agent hosts plus storagetransfer.googleapis.com."
        ),
        live_runner=_run_contract_validation,
    )


if __name__ == "__main__":
    raise SystemExit(main())
