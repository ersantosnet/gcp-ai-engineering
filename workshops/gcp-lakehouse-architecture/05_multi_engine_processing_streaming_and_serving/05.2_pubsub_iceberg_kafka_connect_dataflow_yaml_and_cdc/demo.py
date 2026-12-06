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
"""Lesson 05.2 [LIVE-OPT-IN] — Pub/Sub, Managed Kafka, Dataflow Beam YAML & Break-It #9 Demo."""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import (  # noqa: E402
    GLOBAL_ENDPOINT_MODELS,
    LakehouseConfig,
    resolve_model_location,
)
from lakehouse_lab.medallion_model import small_file_planning_curve  # noqa: E402

LESSON_ID = "05.2"
LESSON_TITLE = "Pub/Sub to Iceberg, Managed Kafka Connect, Dataflow Beam YAML & CDC (Break-It #9)"
EXEC_TAG: ExecTag = "LIVE-OPT-IN"
PREREQUISITE_NOTE = (
    "Deploying live Pub/Sub export subscriptions, Managed Service for Apache Kafka (KRaft, "
    "3 zones), Dataflow YAML streaming jobs (`gcloud dataflow yaml run`), or Datastream CDC "
    "streams provisions opt-in billable infrastructure. Local YAML, SMT, Schema Registry, and "
    "Break-It #9 contract validations run deterministically below."
)

APPEND_ROWS_MAX_BYTES: int = 10_485_760  # 10 MiB hard BigQuery Storage Write API cap
PUBSUB_MAX_SMTS: int = 5
PUBSUB_MAX_AI_SMTS: int = 1
PUBSUB_JS_UDF_MAX_BYTES: int = 20_480  # 20 KB
PUBSUB_JS_UDF_MAX_MS: int = 500
PUBSUB_AI_SMT_MAX_TIMEOUT_S: int = 60
KAFKA_SUPPORTED_SCHEMA_TYPES: frozenset[str] = frozenset({"AVRO", "PROTOBUF"})
PUBSUB_IMPORT_SOURCES: frozenset[str] = frozenset(
    {"aws-kinesis", "amazon-msk", "azure-event-hub", "confluent-cloud", "cloud-storage"}
)


def validate_beam_yaml(yaml_path: Path) -> dict[str, Any]:
    """Validate `05.2/beam_pipeline.yaml` structure and 1 GBps Iceberg tuning invariants."""
    doc = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or "pipeline" not in doc:
        raise ValueError("Beam YAML must define a top-level `pipeline` mapping.")
    transforms = doc["pipeline"].get("transforms", [])
    if not isinstance(transforms, list) or not transforms:
        raise ValueError("Beam YAML `pipeline.transforms` must be a non-empty list.")

    iceberg_sinks = [t for t in transforms if t.get("type") == "WriteToIceberg"]
    if len(iceberg_sinks) != 1:
        raise ValueError(f"Expected exactly 1 WriteToIceberg transform, found {len(iceberg_sinks)}.")
    sink_cfg = iceberg_sinks[0]["config"]

    errors: list[str] = []
    if sink_cfg.get("autosharding") is not False:
        errors.append("Break-It #9b: `autosharding` must be false to prevent 39-100 KB files.")
    if sink_cfg.get("distribution_mode") != "hash":
        errors.append("`distribution_mode` must be 'hash' for deterministic bucketing.")
    part_fields = sink_cfg.get("partition_fields", [])
    if "bucket(id, 64)" not in part_fields:
        errors.append("`partition_fields` must include 'bucket(id, 64)'.")
    cat_props = sink_cfg.get("catalog_properties", {})
    if cat_props.get("rest.auth.type") != "org.apache.iceberg.gcp.auth.GoogleAuthManager":
        errors.append("Use GoogleAuthManager rather than static 1-hour Bearer tokens.")
    if "header.Authorization" in cat_props:
        errors.append("Static `header.Authorization` Bearer tokens expire after 1 hour.")
    if errors:
        raise ValueError("; ".join(errors))

    return {
        "ok": True,
        "transform_count": len(transforms),
        "transform_types": [t.get("type") for t in transforms],
        "table": sink_cfg["table"],
        "autosharding": sink_cfg["autosharding"],
        "distribution_mode": sink_cfg["distribution_mode"],
        "partition_fields": part_fields,
        "triggering_frequency_seconds": sink_cfg.get("triggering_frequency_seconds"),
    }


def validate_pubsub_smt_spec(spec_path: Path) -> dict[str, Any]:
    """Validate Pub/Sub `bigquery_config` and inline JS UDF / AI Inference SMT hard limits."""
    doc = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    sub = doc["subscription"]
    bq_cfg = sub["bigquery_config"]
    if "iceberg_config" in sub:
        raise ValueError("Pub/Sub has no `iceberg_config`; use `bigquery_config` on Managed Iceberg.")
    if bq_cfg.get("use_topic_schema") and bq_cfg.get("use_table_schema"):
        raise ValueError("`use_topic_schema` and `use_table_schema` cannot both be true.")

    transforms = sub.get("message_transforms", [])
    if len(transforms) > PUBSUB_MAX_SMTS:
        raise ValueError(f"Pub/Sub allows at most {PUBSUB_MAX_SMTS} SMTs; got {len(transforms)}.")

    ai_count = 0
    js_bytes = 0
    export_region = sub.get("export_region")
    for item in transforms:
        if "javascript_udf" in item:
            js_cfg = item["javascript_udf"]
            js_path = spec_path.parent / js_cfg["code_file"]
            raw = js_path.read_bytes()
            js_bytes += len(raw)
            if len(raw) > PUBSUB_JS_UDF_MAX_BYTES:
                raise ValueError(f"JS UDF exceeds 20 KB limit ({len(raw)} bytes).")
            if int(js_cfg.get("max_execution_ms", 0)) > PUBSUB_JS_UDF_MAX_MS:
                raise ValueError("JS UDF max_execution_ms exceeds 500 ms hard limit.")
        if "ai_inference" in item:
            ai_count += 1
            ai_cfg = item["ai_inference"]
            if int(ai_cfg.get("timeout_seconds", 0)) > PUBSUB_AI_SMT_MAX_TIMEOUT_S:
                raise ValueError("AI Inference SMT timeout exceeds 60 s hard limit.")
            endpoint_uri = str(ai_cfg.get("endpoint", ""))
            endpoint_region = str(ai_cfg.get("endpoint_region", ""))
            if endpoint_region != export_region:
                raise ValueError("AI Inference SMT region must match export sink region.")
            if f"/locations/{export_region}/" not in endpoint_uri:
                raise ValueError(
                    f"AI Inference SMT endpoint URI must be co-located in /locations/{export_region}/."
                )
            for global_model in GLOBAL_ENDPOINT_MODELS:
                if f"/locations/{export_region}/publishers/google/models/{global_model}" in endpoint_uri:
                    raise ValueError(
                        f"Model {global_model!r} routes to {resolve_model_location(global_model)!r}, "
                        f"not /locations/{export_region}/; use a same-region Vertex AI endpoint "
                        f"(`projects/${{PROJECT_ID}}/locations/{export_region}/endpoints/${{VERTEX_ENDPOINT_ID}}`)."
                    )
            ref_model = str(ai_cfg.get("canonical_model_reference", "")).strip()
            ref_loc = str(ai_cfg.get("canonical_model_location", "")).strip()
            if ref_model and ref_loc and ref_loc != resolve_model_location(ref_model):
                raise ValueError(
                    f"canonical_model_location for {ref_model!r} must be "
                    f"{resolve_model_location(ref_model)!r}, got {ref_loc!r}."
                )

    if ai_count > PUBSUB_MAX_AI_SMTS:
        raise ValueError(f"Pub/Sub allows at most {PUBSUB_MAX_AI_SMTS} AI Inference SMT.")

    imports = set(doc["topic"].get("supported_import_sources", []))
    if not imports.issubset(PUBSUB_IMPORT_SOURCES):
        raise ValueError(f"Unsupported Pub/Sub import sources: {sorted(imports - PUBSUB_IMPORT_SOURCES)}")

    return {
        "ok": True,
        "smt_count": len(transforms),
        "ai_smt_count": ai_count,
        "js_udf_bytes": js_bytes,
        "import_sources": sorted(imports),
        "gcs_supports_parquet": bool(doc["gcs_subscription_contrast"]["supports_parquet_directly"]),
    }


def validate_datastream_blmt_config(
    *,
    write_mode: str,
    connection_region: str,
    dataset_region: str,
    bucket_region: str,
) -> tuple[bool, list[str]]:
    """Break-It #9a guard: Datastream `blmtConfig` requires append-only + same-region."""
    issues: list[str] = []
    if write_mode.strip().lower() != "append_only":
        issues.append(
            f"Datastream blmtConfig supports 'append_only' exclusively; got {write_mode!r}."
        )
    regions = {connection_region.strip(), dataset_region.strip(), bucket_region.strip()}
    if len(regions) != 1:
        issues.append(
            f"Datastream blmtConfig requires same region across connection/dataset/bucket; got {sorted(regions)}."
        )
    return (not issues), issues


def validate_kafka_schema_format(schema_format: str) -> tuple[bool, str]:
    """Enforce Managed Service for Apache Kafka Schema Registry support (`Avro` / `Protobuf` only)."""
    norm = schema_format.strip().upper()
    if norm in KAFKA_SUPPORTED_SCHEMA_TYPES:
        return True, f"Supported Managed Schema Registry format: {norm}."
    return (
        False,
        f"Unsupported format {schema_format!r}: Managed Schema Registry supports AVRO and PROTOBUF only (not JSON Schema).",
    )


def compute_safe_kafka_poll_records(
    max_record_bytes: int,
    *,
    safety_factor: float = 0.80,
) -> int:
    """Break-It #9c sizing: keep `StorageWrite` `AppendRows` below 10 MiB (`10,485,760` B)."""
    if max_record_bytes <= 0:
        raise ValueError("max_record_bytes must be strictly positive.")
    if not (0.1 <= safety_factor <= 1.0):
        raise ValueError("safety_factor must lie in [0.1, 1.0].")
    return max(1, math.floor((APPEND_ROWS_MAX_BYTES * safety_factor) / max_record_bytes))


def _run_opt_in_contracts(_cfg: LakehouseConfig) -> int:
    beam_res = validate_beam_yaml(LESSON_DIR / "beam_pipeline.yaml")
    smt_res = validate_pubsub_smt_spec(LESSON_DIR / "pubsub_smt_config.yaml")

    bad_ds_ok, bad_ds_issues = validate_datastream_blmt_config(
        write_mode="merge",
        connection_region="us-central1",
        dataset_region="US",
        bucket_region="us-central1",
    )
    good_ds_ok, _ = validate_datastream_blmt_config(
        write_mode="append_only",
        connection_region="us-central1",
        dataset_region="us-central1",
        bucket_region="us-central1",
    )
    json_schema_ok, json_schema_msg = validate_kafka_schema_format("JSON")
    avro_ok, _ = validate_kafka_schema_format("AVRO")
    safe_poll = compute_safe_kafka_poll_records(32_768)
    curve = small_file_planning_curve((64, 1_000, 10_000), total_gb=64.0)

    print(
        json.dumps(
            {
                "beam_pipeline_yaml": beam_res,
                "pubsub_smt_config": smt_res,
                "kafka_schema_registry": {
                    "avro_supported": avro_ok,
                    "json_schema_supported": json_schema_ok,
                    "json_schema_reason": json_schema_msg,
                },
                "break_it_9a_datastream_broken": {"ok": bad_ds_ok, "issues": bad_ds_issues},
                "break_it_9a_datastream_fixed": {"ok": good_ds_ok},
                "break_it_9b_small_file_curve_64gb": curve,
                "break_it_9c_kafka_32kib": {
                    "default_500_bytes": 500 * 32_768,
                    "append_rows_cap_bytes": APPEND_ROWS_MAX_BYTES,
                    "safe_max_poll_records": safe_poll,
                },
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for Lesson 05.2."""
    steps = (
        (
            "Pub/Sub BigQuery->Iceberg & SMTs",
            "Validate `pubsub_smt_config.yaml` (`bigquery_config`, no `iceberg_config`, `_CHANGE_TYPE` CDC, "
            "JS UDF <= 20 KB / <= 500 ms, 1 AI SMT <= 60 s, 5 import sources, GCS Text/Avro contrast).",
        ),
        (
            "Managed Kafka Connect & Schema Registry",
            "Verify KRaft 3-zone invariants, `Avro`/`Protobuf`-only Schema Registry (not JSON Schema), "
            "`BigQuerySinkConnector`, `GcsSinkConnector`, and MirrorMaker 2.0 target-as-primary rule.",
        ),
        (
            "Dataflow Managed.ICEBERG Beam YAML",
            "Parse and verify `beam_pipeline.yaml` (`autosharding: false`, `distribution_mode: hash`, "
            "`bucket(id, 64)`, `GoogleAuthManager`, ~800 KB target files at 1 GBps).",
        ),
        (
            "Datastream, CHANGE HISTORY & Change Streams",
            "Check `demo.sql` Managed Iceberg CDC table, `APPENDS`/`CHANGES` TVFs, and Silver dedup.",
        ),
        (
            "Break-It #9 Three-Part Remediation",
            "Verify `blmtConfig` append-only/same-region, `autosharding=false` small-file fix, "
            "and Kafka Connect `10 MiB` `AppendRows` `max.poll.records` cap.",
        ),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=_run_opt_in_contracts,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
