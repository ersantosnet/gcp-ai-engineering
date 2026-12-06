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
"""Lesson 05.2 [LIVE-OPT-IN] — Reference Solution (Break-It #9 Streaming & CDC Auditor)."""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

LESSON_ID = "05.2"
LESSON_TITLE = "Reference Solution — Break-It #9 Streaming & CDC Remediation Auditor"
EXEC_TAG: ExecTag = "LIVE-OPT-IN"
PREREQUISITE_NOTE = (
    "Live Dataflow/Kafka/Datastream execution requires opt-in GCP resources; "
    "deterministic Break-It #9 verification executes locally below."
)
APPEND_ROWS_CAP_BYTES: int = 10_485_760
SUPPORTED_SCHEMAS: frozenset[str] = frozenset({"AVRO", "PROTOBUF"})


def audit_streaming_pipeline_spec(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Audit Datastream `blmtConfig`, Dataflow Iceberg, Kafka Connect, and Schema Registry."""
    violations: list[str] = []

    ds_mode = str(spec.get("datastream_mode", "")).strip().lower()
    if ds_mode != "append_only":
        violations.append(f"BREAK_IT_9A_MODE: blmtConfig requires 'append_only', got {ds_mode!r}.")

    regions = {
        str(spec.get("connection_region", "")).strip(),
        str(spec.get("dataset_region", "")).strip(),
        str(spec.get("bucket_region", "")).strip(),
    }
    if "" in regions or len(regions) != 1:
        violations.append(f"BREAK_IT_9A_REGION: regions must match and be non-empty: {sorted(regions)}.")

    if spec.get("autosharding") is not False:
        violations.append("BREAK_IT_9B_AUTOSHARDING: disable autosharding to avoid 39-100 KB Parquet files.")
    part_fields = list(spec.get("partition_fields") or [])
    if "bucket(id, 64)" not in part_fields:
        violations.append("BREAK_IT_9B_BUCKETING: include 'bucket(id, 64)' in partition_fields.")

    max_poll = int(spec.get("max_poll_records", 500))
    max_rec_bytes = int(spec.get("max_record_bytes", 1))
    if max_rec_bytes <= 0 or max_poll <= 0:
        raise ValueError("max_poll_records and max_record_bytes must be positive integers.")
    batch_bytes = max_poll * max_rec_bytes
    recommended_poll = max(1, math.floor((0.80 * APPEND_ROWS_CAP_BYTES) / max_rec_bytes))
    if batch_bytes > APPEND_ROWS_CAP_BYTES:
        violations.append(
            f"BREAK_IT_9C_APPEND_ROWS: batch {batch_bytes:,} B exceeds 10 MiB ({APPEND_ROWS_CAP_BYTES:,} B); "
            f"lower max_poll_records to <= {recommended_poll}."
        )

    schema_fmt = str(spec.get("schema_registry_format", "")).strip().upper()
    if schema_fmt not in SUPPORTED_SCHEMAS:
        violations.append(
            f"SCHEMA_REGISTRY_FORMAT: {schema_fmt!r} unsupported (use AVRO or PROTOBUF only)."
        )

    if spec.get("mirrormaker_primary_is_target") is False:
        violations.append("MIRRORMAKER_TOPOLOGY: Connect primary Kafka cluster must be the target cluster.")

    return {
        "ok": not violations,
        "violations": violations,
        "estimated_batch_bytes": batch_bytes,
        "recommended_max_poll_records": recommended_poll,
    }


def _verify_solution(_cfg: LakehouseConfig) -> int:
    broken = audit_streaming_pipeline_spec(
        {
            "datastream_mode": "merge",
            "connection_region": "us-central1",
            "dataset_region": "US",
            "bucket_region": "us-central1",
            "autosharding": True,
            "partition_fields": [],
            "max_poll_records": 500,
            "max_record_bytes": 32_768,
            "schema_registry_format": "JSON",
            "mirrormaker_primary_is_target": False,
        }
    )
    fixed = audit_streaming_pipeline_spec(
        {
            "datastream_mode": "append_only",
            "connection_region": "us-central1",
            "dataset_region": "us-central1",
            "bucket_region": "us-central1",
            "autosharding": False,
            "partition_fields": ["bucket(id, 64)"],
            "max_poll_records": 240,
            "max_record_bytes": 32_768,
            "schema_registry_format": "AVRO",
            "mirrormaker_primary_is_target": True,
        }
    )
    assert broken["ok"] is False and len(broken["violations"]) == 7
    assert fixed["ok"] is True and fixed["violations"] == []
    print(json.dumps({"broken_audit": broken, "fixed_audit": fixed}, indent=2, sort_keys=True))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for Lesson 05.2 reference solution."""
    steps = (
        ("Verify Broken Spec Detection", "Catch all 7 Break-It #9, Schema Registry, and MirrorMaker violations."),
        ("Verify Fixed Spec Approval", "Approve append_only/us-central1, autosharding=false, bucket(id, 64), poll=240, AVRO."),
        ("Validate Solution SQL", "Verify Silver QUALIFY deduplication and 1-hour APPENDS() rollup."),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=_verify_solution,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
