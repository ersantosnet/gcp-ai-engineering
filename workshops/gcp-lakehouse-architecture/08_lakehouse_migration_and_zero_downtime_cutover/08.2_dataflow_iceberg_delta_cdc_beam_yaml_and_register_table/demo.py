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
"""Lesson 08.2 [LIVE-OPT-IN] — Dataflow Iceberg/Delta CDC, Beam YAML & register-table (Break-It #13)."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.catalog_ops import (  # noqa: E402
    build_iceberg_rest_headers,
    validate_table_rule_path,
)
from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import REGIONAL_ICEBERG_REST_ENDPOINT, LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import iceberg_compaction_cost  # noqa: E402

LESSON_ID = "08.2"
LESSON_TITLE = "Dataflow Iceberg & Delta CDC, Beam YAML & register-table (Break-It #13)"
EXEC_TAG: ExecTag = "LIVE-OPT-IN"
SQL_PATH = LESSON_DIR / "demo.sql"
BEAM_YAML_PATH = LESSON_DIR / "beam_pipeline.yaml"

MIN_BEAM_CDC_VERSION: tuple[int, int, int] = (2, 77, 0)
MIN_DELTA_VERSION_EXCLUSIVE: tuple[int, int, int] = (1, 2, 1)
REQUIRED_DELTA_CHANGE_TYPE_MAP: dict[str, str] = {
    "insert": "INSERT",
    "delete": "DELETE",
    "update_preimage": "UPDATE_BEFORE",
    "update_postimage": "UPDATE_AFTER",
}
REQUIRED_REGISTER_ROLES: tuple[str, str] = ("roles/biglake.admin", "roles/storage.admin")


class CdcMigrationConfigError(ValueError):
    """Raised when a Dataflow CDC migration spec violates Lakehouse connector contracts."""


def _parse_semver(raw: str) -> tuple[int, int, int]:
    parts = (raw or "").strip().split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"Expected X.Y.Z semantic version, got {raw!r}.")
    return (int(parts[0]), int(parts[1]), int(parts[2]))


def build_register_table_request(
    cfg: LakehouseConfig,
    *,
    table_name: str,
    metadata_location: str,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Construct and validate a Lakehouse REST `register-table` call and `gcloud` CLI command."""
    namespace_prefix = f"{cfg.gcs_bucket}/{cfg.iceberg_namespace}"
    ok, reason = validate_table_rule_path(namespace_prefix, metadata_location)
    if not ok:
        raise ValueError(f"metadata_location violates Lakehouse table-rules: {reason}")
    if not metadata_location.endswith(".metadata.json"):
        raise ValueError("metadata_location must reference an Iceberg *.metadata.json file.")

    url = (
        f"{cfg.regional_rest_endpoint}/v1/projects/{cfg.project_id}"
        f"/catalogs/{cfg.lakehouse_catalog}/namespaces/{cfg.iceberg_namespace}/register"
    )
    cli_parts = [
        "gcloud biglake iceberg tables register",
        table_name,
        f"--catalog={cfg.lakehouse_catalog}",
        f"--namespace={cfg.iceberg_namespace}",
        f"--metadata-location={metadata_location}",
    ]
    if overwrite:
        cli_parts.append("--overwrite")
    return {
        "method": "POST",
        "url": url,
        "headers": build_iceberg_rest_headers(cfg.project_id, vended_credentials=False),
        "body": {"name": table_name, "metadata-location": metadata_location, "overwrite": overwrite},
        "required_iam_roles": list(REQUIRED_REGISTER_ROLES),
        "gcloud_command": " ".join(cli_parts),
    }


def load_and_verify_beam_yaml(yaml_path: Path = BEAM_YAML_PATH) -> dict[str, Any]:
    """Parse `08.2/beam_pipeline.yaml` and verify in-place and staged Parquet migration contracts."""
    doc = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise ValueError("Beam YAML root must be a mapping.")
    options = doc.get("options", {})
    if options.get("streaming") is not False:
        raise ValueError("IcebergAddFiles Parquet import blueprint must set streaming: false.")
    transforms = doc.get("pipeline", {}).get("transforms", [])
    by_type: dict[str, list[dict[str, Any]]] = {}
    for step in transforms:
        by_type.setdefault(str(step.get("type", "")), []).append(step)

    if not by_type.get("CreateGlobalInput"):
        raise ValueError("Missing CreateGlobalInput transform.")
    if not by_type.get("IcebergAddFiles"):
        raise ValueError("Missing IcebergAddFiles transform for zero-copy GCS registration.")
    if not by_type.get("CopyFilesToGCS"):
        raise ValueError("Missing CopyFilesToGCS transform for remote S3/Azure staging.")

    for add_step in by_type["IcebergAddFiles"]:
        cprops = add_step.get("config", {}).get("catalog_properties", {})
        if cprops.get("uri") != REGIONAL_ICEBERG_REST_ENDPOINT:
            raise ValueError(f"Expected regional us-central1 endpoint, got {cprops.get('uri')!r}.")
        if cprops.get("rest.auth.type") != "org.apache.iceberg.gcp.auth.GoogleAuthManager":
            raise ValueError("Beam YAML must use GoogleAuthManager instead of static tokens.")
        if "header.Authorization" in cprops:
            raise ValueError("Static Authorization Bearer header is disallowed (expires in 1h).")
        if not cprops.get("header.x-goog-user-project"):
            raise ValueError("Missing caller billing header header.x-goog-user-project.")
    return {
        "transform_count": len(transforms),
        "transform_types": sorted(by_type.keys()),
        "region": options.get("region"),
        "streaming": options.get("streaming"),
    }


def enforce_break_it_13_guard(spec: Mapping[str, Any]) -> None:
    """Raise `CdcMigrationConfigError` when a Break-It #13 Delta/Iceberg CDC defect is present."""
    connector = str(spec.get("connector", "")).upper()
    source_uri = str(spec.get("source_uri", "")).strip()
    streaming = bool(spec.get("streaming", False))
    beam_ver = _parse_semver(str(spec.get("beam_sdk_version", "0.0.0")))
    source_schema: Mapping[str, str] = spec.get("source_schema", {})
    target_schema: Mapping[str, str] = spec.get("target_schema", {})

    errors: list[str] = []
    if connector not in {"ICEBERG_CDC", "DELTA_LAKE_CDC"}:
        errors.append(f"Unsupported connector {connector!r}; expected ICEBERG_CDC or DELTA_LAKE_CDC.")
    if beam_ver < MIN_BEAM_CDC_VERSION:
        errors.append(
            f"Apache Beam SDK {spec.get('beam_sdk_version')} is below required 2.77.0+ for full CDC."
        )
    if connector == "DELTA_LAKE_CDC":
        if not source_uri.startswith("gs://"):
            errors.append(
                f"DELTA_LAKE_CDC rejects non-GCS URI {source_uri!r} (Amazon S3 unsupported); "
                "stage Parquet, _change_data/, and _delta_log/ to gs:// via Storage Transfer Service."
            )
        if streaming:
            errors.append("DELTA_LAKE_CDC supports batch mode only (streaming=True is unsupported).")
        if not bool(spec.get("enable_change_data_feed", False)):
            errors.append("DELTA_LAKE_CDC requires delta.enableChangeDataFeed=true on the source.")
        if bool(spec.get("use_automatic_cdf", False)):
            errors.append("Automatic Change Data Feed is not supported by DELTA_LAKE_CDC.")
        if bool(spec.get("catalog_based_source", False)):
            errors.append("Catalog-based Delta tables (such as Unity Catalog names) are unsupported.")
        delta_ver = _parse_semver(str(spec.get("delta_version", "0.0.0")))
        if delta_ver <= MIN_DELTA_VERSION_EXCLUSIVE:
            errors.append(f"Delta Lake <= 1.2.1 is unsupported (got {spec.get('delta_version')}).")
        if spec.get("change_type_map") != REQUIRED_DELTA_CHANGE_TYPE_MAP:
            errors.append("Missing or incomplete Delta CDF change_type_map for merge-on-read sink.")
    elif connector == "ICEBERG_CDC" and streaming:
        poll = int(spec.get("poll_interval_seconds", 60))
        if poll < 1:
            errors.append("ICEBERG_CDC poll_interval_seconds must be >= 1 (default 60).")

    if str(spec.get("write_mode", "")) != "merge-on-read":
        errors.append("CDC Iceberg target write_mode must be 'merge-on-read'.")
    if not spec.get("equality_columns"):
        errors.append("CDC merge-on-read requires primary-key equality_columns.")

    if dict(source_schema) != dict(target_schema):
        added = sorted(set(source_schema) - set(target_schema))
        removed = sorted(set(target_schema) - set(source_schema))
        changed = sorted(
            col
            for col in (set(source_schema) & set(target_schema))
            if source_schema[col] != target_schema[col]
        )
        errors.append(
            "Schema-evolution drift detected (neither ICEBERG_CDC nor DELTA_LAKE_CDC "
            f"auto-evolves schemas): added={added}, removed={removed}, changed={changed}. "
            "Apply explicit target ALTER TABLE DDL before resuming CDC."
        )

    if errors:
        raise CdcMigrationConfigError(" | ".join(errors))


def _run_contract_validation(cfg: LakehouseConfig) -> int:
    """Run local Beam YAML, register-table, and Break-It #13 contract checks."""
    yaml_summary = load_and_verify_beam_yaml()
    reg_req = build_register_table_request(
        cfg,
        table_name="silver_migrated_orders",
        metadata_location=(
            f"gs://{cfg.gcs_bucket}/{cfg.iceberg_namespace}"
            "/silver_migrated_orders/metadata/00001-init.metadata.json"
        ),
    )
    print(f"[PASS] Beam YAML verified: {yaml_summary}")
    print(f"[PASS] register-table endpoint: {reg_req['url']} (roles: {reg_req['required_iam_roles']})")

    broken_spec: dict[str, Any] = {
        "connector": "DELTA_LAKE_CDC",
        "source_uri": "s3://acme-legacy-lake/delta/orders",
        "streaming": True,
        "beam_sdk_version": "2.77.0",
        "delta_version": "3.2.0",
        "enable_change_data_feed": False,
        "write_mode": "merge-on-read",
        "equality_columns": ["order_id"],
        "change_type_map": REQUIRED_DELTA_CHANGE_TYPE_MAP,
        "source_schema": {"order_id": "STRING", "total_usd": "FLOAT64", "discount_usd": "FLOAT64"},
        "target_schema": {"order_id": "STRING", "total_usd": "FLOAT64"},
    }
    try:
        enforce_break_it_13_guard(broken_spec)
    except CdcMigrationConfigError as exc:
        print(f"[PASS] Break-It #13 fault rejected cleanly: {exc}")

    fixed_spec = {
        **broken_spec,
        "source_uri": f"gs://{cfg.gcs_bucket}/staging/delta/orders",
        "streaming": False,
        "enable_change_data_feed": True,
        "target_schema": dict(broken_spec["source_schema"]),
    }
    enforce_break_it_13_guard(fixed_spec)
    print("[PASS] Remediated GCS-staged batch DELTA_LAKE_CDC spec passed all checks.")

    mor = iceberg_compaction_cost(table_size_gb=500.0, update_fraction=0.08, mode="mor")
    v3_dv = iceberg_compaction_cost(table_size_gb=500.0, update_fraction=0.08, mode="v3_dv")
    print(
        f"[MODEL] 500 GB table @ 8% CDC churn -> v2 MoR delete_gb={mor['delete_file_gb']} "
        f"(USD {mor['compaction_usd']}) vs v3 DV delete_gb={v3_dv['delete_file_gb']} "
        f"(USD {v3_dv['compaction_usd']})"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 08.2 offline plan, SQL dry-run, or LIVE-OPT-IN contract validator."""
    yaml_summary = load_and_verify_beam_yaml()
    steps = (
        (
            "Zero-Copy register-table",
            "REST POST .../namespaces/{ns}/register & gcloud biglake iceberg tables register "
            "(requires roles/biglake.admin + roles/storage.admin).",
        ),
        (
            "Beam YAML Job Builder Blueprint",
            f"Validated beam_pipeline.yaml ({yaml_summary['transform_count']} transforms: "
            f"{', '.join(yaml_summary['transform_types'])}, streaming={yaml_summary['streaming']}).",
        ),
        (
            "Beam 2.77.0+ ICEBERG_CDC & DELTA_LAKE_CDC",
            "merge-on-read with equality_columns, GoogleAuthManager (zero 1h static Bearer tokens).",
        ),
        (
            "Break-It #13 Guard",
            "Rejects DELTA_LAKE_CDC on s3://, streaming=True, missing CDF, Delta <= 1.2.1, "
            "and unapplied schema-evolution drift.",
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
            "Deploying Dataflow CDC or `gcloud dataflow yaml run` requires enabling "
            "dataflow.googleapis.com and provisioning opt-in Dataflow worker compute in us-central1."
        ),
        live_runner=_run_contract_validation,
    )


if __name__ == "__main__":
    raise SystemExit(main())
