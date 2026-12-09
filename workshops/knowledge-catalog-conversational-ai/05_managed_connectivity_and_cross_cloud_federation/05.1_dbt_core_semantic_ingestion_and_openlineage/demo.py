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
"""Lesson 05.1: dbt Core semantic extraction -> Knowledge Catalog metadataJobs JSONL & OpenLineage v1."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parent.parent
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import build_bigquery_entry_name  # noqa: E402
from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402

DBT_SAMPLE_DIR: Path = WORKSHOP_ROOT / "data" / "dbt_sample"
DEMO_SQL_PATH: Path = LESSON_DIR / "demo.sql"

# Conservative < 5 MB UTF-8 cap matching Data Lineage ProcessOpenLineageRunEvent request limit.
OPENLINEAGE_MAX_BYTES: int = 5_000_000
OPENLINEAGE_SCHEMA_URL: str = (
    "https://openlineage.io/spec/1-0-5/OpenLineage.json#/definitions/RunEvent"
)
OPENLINEAGE_SCHEMA_FACET_URL: str = (
    "https://openlineage.io/spec/facets/1-0-0/SchemaDatasetFacet.json"
)
OPENLINEAGE_PRODUCER: str = "https://github.com/ersantosnet/gcp-ai-engineering/kc-ai-dbt-extractor"
DEFAULT_DRY_RUN_PROJECT: str = "example-kc-project"


def load_dbt_artifacts(
    dbt_dir: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load `manifest.json` and `catalog.json` from `data/dbt_sample/`."""
    base = Path(dbt_dir) if dbt_dir is not None else DBT_SAMPLE_DIR
    manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    catalog = json.loads((base / "catalog.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not isinstance(catalog, dict):
        raise ValueError("dbt manifest.json and catalog.json must deserialize to JSON objects.")
    return manifest, catalog


def merge_dbt_manifest_and_catalog(
    manifest: Mapping[str, Any],
    catalog: Mapping[str, Any],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Merge dbt manifest model nodes with optional catalog physical stats without zero-filling gaps."""
    manifest_nodes = manifest.get("nodes", {})
    catalog_nodes = catalog.get("nodes", {})
    merged: list[dict[str, Any]] = []
    missing_from_catalog: list[str] = []

    for unique_id, node in sorted(manifest_nodes.items()):
        if node.get("resource_type") != "model":
            continue
        cat_node = catalog_nodes.get(unique_id)
        has_catalog = isinstance(cat_node, Mapping)
        if not has_catalog:
            missing_from_catalog.append(str(node.get("name", unique_id)))

        cat_cols = cat_node.get("columns", {}) if has_catalog else {}
        merged_cols: list[dict[str, Any]] = []
        for col_name, col_meta in node.get("columns", {}).items():
            cat_col = cat_cols.get(col_name, {})
            merged_cols.append(
                {
                    "name": str(col_meta.get("name", col_name)),
                    "data_type": str(cat_col.get("type") or col_meta.get("data_type") or "STRING"),
                    "description": str(col_meta.get("description", "")),
                    "ordinal_index": cat_col.get("index"),
                }
            )

        num_rows: int | None = None
        table_type: str | None = None
        if has_catalog:
            stats = cat_node.get("stats", {})
            raw_rows = stats.get("num_rows", {}).get("value")
            if isinstance(raw_rows, int):
                num_rows = raw_rows
            raw_type = cat_node.get("metadata", {}).get("type")
            if raw_type:
                table_type = str(raw_type)

        merged.append(
            {
                "unique_id": unique_id,
                "name": str(node["name"]),
                "schema": str(node["schema"]),
                "alias": str(node.get("alias", node["name"])),
                "description": str(node.get("description", "")),
                "tags": [str(t) for t in node.get("tags", [])],
                "meta": dict(node.get("meta", {})),
                "depends_on": [str(d) for d in node.get("depends_on", {}).get("nodes", [])],
                "columns": merged_cols,
                "has_catalog_snapshot": has_catalog,
                "physical_table_type": table_type,
                "num_rows": num_rows,
            }
        )
    return merged, missing_from_catalog


def _attach_relevant_metrics(
    model: Mapping[str, Any],
    metrics: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Return MetricFlow metric definitions whose referenced filter/description matches this model."""
    col_names = {c["name"] for c in model.get("columns", [])}
    matched: list[dict[str, Any]] = []
    for metric_id, spec in sorted(metrics.items()):
        desc = str(spec.get("description", ""))
        filt = str(spec.get("filter", ""))
        haystack = f"{desc} {filt}"
        if any(col in haystack for col in col_names):
            matched.append(
                {
                    "unique_id": metric_id,
                    "name": str(spec["name"]),
                    "label": str(spec.get("label", spec["name"])),
                    "type": str(spec.get("type", "simple")),
                    "description": desc,
                    "filter": filt,
                }
            )
    return matched


def build_metadata_import_items(
    merged_models: Sequence[Mapping[str, Any]],
    metrics: Mapping[str, Any],
    *,
    project_id: str,
    bq_location: str = "US",
    aspect_location: str = "us-central1",
) -> list[dict[str, Any]]:
    """Build Knowledge Catalog `ImportItem` JSONL records enriching `@bigquery` entries."""
    items: list[dict[str, Any]] = []
    product_aspect_key = f"{project_id}.{aspect_location}.official-data-product-spec"
    schema_aspect_key = f"{project_id}.{aspect_location}.dbt-model-schema-doc"
    metric_aspect_key = f"{project_id}.{aspect_location}.dbt-metricflow-spec"

    for model in merged_models:
        dataset = str(model["schema"])
        table = str(model["alias"])
        entry_name = build_bigquery_entry_name(project_id, bq_location, dataset, table)
        fqn = f"bigquery:{project_id}.{dataset}.{table}"
        meta = model.get("meta", {})

        aspects: dict[str, Any] = {
            product_aspect_key: {
                "aspectType": (
                    f"projects/{project_id}/locations/{aspect_location}"
                    "/aspectTypes/official-data-product-spec"
                ),
                "data": {
                    "owner": str(meta.get("owner", "unassigned")),
                    "tier": str(meta.get("tier", "SILVER")),
                    "is_certified": bool(meta.get("is_certified", False)),
                    "refresh_cadence": str(meta.get("refresh_cadence", "DAILY")),
                    "dbt_tags": list(model.get("tags", [])),
                },
            },
            schema_aspect_key: {
                "aspectType": (
                    f"projects/{project_id}/locations/{aspect_location}"
                    "/aspectTypes/dbt-model-schema-doc"
                ),
                "data": {
                    "dbt_unique_id": str(model["unique_id"]),
                    "has_catalog_snapshot": bool(model["has_catalog_snapshot"]),
                    "physical_table_type": model.get("physical_table_type"),
                    "num_rows": model.get("num_rows"),
                    "documented_columns": list(model.get("columns", [])),
                },
            },
        }
        model_metrics = _attach_relevant_metrics(model, metrics)
        if model_metrics:
            aspects[metric_aspect_key] = {
                "aspectType": (
                    f"projects/{project_id}/locations/{aspect_location}"
                    "/aspectTypes/dbt-metricflow-spec"
                ),
                "data": {"metrics": model_metrics},
            }

        items.append(
            {
                "entry": {
                    "name": entry_name,
                    "entryType": "projects/dataplex-types/locations/global/entryTypes/bigquery-table",
                    "fullyQualifiedName": fqn,
                    "entrySource": {
                        "resource": (
                            f"//bigquery.googleapis.com/projects/{project_id}"
                            f"/datasets/{dataset}/tables/{table}"
                        ),
                        "system": "BIGQUERY",
                        "platform": "GCP",
                        "displayName": str(model["name"]),
                        "description": str(model.get("description", "")),
                    },
                    "aspects": aspects,
                },
                "aspectKeys": sorted(aspects.keys()),
                "updateMask": ["aspects", "entrySource.description"],
            }
        )
    return items


def serialize_import_jsonl(items: Sequence[Mapping[str, Any]]) -> str:
    """Serialize `ImportItem` dicts into deterministic single-line-per-item JSONL."""
    if not items:
        raise ValueError("Refusing to emit empty metadataJobs JSONL payload.")
    return "\n".join(json.dumps(item, sort_keys=True, separators=(",", ":")) for item in items) + "\n"


def build_metadata_job_spec(
    *,
    project_id: str,
    bq_location: str,
    aspect_location: str,
    gcs_bucket: str,
    object_path: str = "metadata_imports/dbt_import.jsonl",
) -> dict[str, Any]:
    """Build an enrichment-safe `MetadataJob` (`IMPORT`) specification (`entry_sync_mode=NONE`)."""
    loc = bq_location.lower()
    return {
        "type": "IMPORT",
        "importSpec": {
            "sourceStorageUri": f"gs://{gcs_bucket}/{object_path}",
            "entrySyncMode": "NONE",
            "aspectSyncMode": "INCREMENTAL",
            "logLevel": "INFO",
            "scope": {
                "entryGroups": [f"projects/{project_id}/locations/{loc}/entryGroups/@bigquery"],
                "entryTypes": ["projects/dataplex-types/locations/global/entryTypes/bigquery-table"],
                "aspectTypes": [
                    f"projects/{project_id}/locations/{aspect_location}/aspectTypes/official-data-product-spec",
                    f"projects/{project_id}/locations/{aspect_location}/aspectTypes/dbt-model-schema-doc",
                    f"projects/{project_id}/locations/{aspect_location}/aspectTypes/dbt-metricflow-spec",
                ],
            },
        },
    }


def enforce_openlineage_payload_cap(
    event: Mapping[str, Any],
    *,
    max_bytes: int = OPENLINEAGE_MAX_BYTES,
) -> int:
    """Return compact UTF-8 size of an OpenLineage `RunEvent` and fail if `>= max_bytes`."""
    payload = json.dumps(event, sort_keys=True, separators=(",", ":")).encode("utf-8")
    size = len(payload)
    if size >= max_bytes:
        raise ValueError(
            f"OpenLineage RunEvent size ({size:,} bytes) meets or exceeds the "
            f"{max_bytes:,}-byte (< 5 MB) ProcessOpenLineageRunEvent cap."
        )
    return size


def build_openlineage_run_events(
    merged_models: Sequence[Mapping[str, Any]],
    sources: Mapping[str, Any],
    *,
    project_id: str,
    dbt_project_name: str,
    event_time: str | None = None,
) -> list[dict[str, Any]]:
    """Build one OpenLineage v1 `COMPLETE` `RunEvent` per dbt model with upstream dependencies."""
    ts = event_time or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: UP017
    model_by_id = {str(m["unique_id"]): m for m in merged_models}
    events: list[dict[str, Any]] = []

    for model in merged_models:
        inputs: list[dict[str, Any]] = []
        for dep_id in model.get("depends_on", []):
            if dep_id in sources:
                src = sources[dep_id]
                ds_name = f"{project_id}.{src['schema']}.{src['name']}".lower()
                inputs.append({"namespace": "bigquery", "name": ds_name, "facets": {}})
            elif dep_id in model_by_id:
                up = model_by_id[dep_id]
                ds_name = f"{project_id}.{up['schema']}.{up['alias']}".lower()
                inputs.append({"namespace": "bigquery", "name": ds_name, "facets": {}})

        out_name = f"{project_id}.{model['schema']}.{model['alias']}".lower()
        schema_fields = [
            {
                "name": str(col["name"]),
                "type": str(col["data_type"]),
                "description": str(col.get("description", "")),
            }
            for col in model.get("columns", [])
        ]
        deterministic_seed = f"{dbt_project_name}:{model['unique_id']}:{project_id}"
        run_uuid = str(uuid.UUID(hashlib.sha256(deterministic_seed.encode("utf-8")).hexdigest()[:32]))

        event: dict[str, Any] = {
            "eventType": "COMPLETE",
            "eventTime": ts,
            "run": {"runId": run_uuid, "facets": {}},
            "job": {
                "namespace": f"dbt://{dbt_project_name}",
                "name": f"run.{model['name']}",
                "facets": {},
            },
            "inputs": inputs,
            "outputs": [
                {
                    "namespace": "bigquery",
                    "name": out_name,
                    "facets": {
                        "schema": {
                            "_producer": OPENLINEAGE_PRODUCER,
                            "_schemaURL": OPENLINEAGE_SCHEMA_FACET_URL,
                            "fields": schema_fields,
                        }
                    },
                }
            ],
            "producer": OPENLINEAGE_PRODUCER,
            "schemaURL": OPENLINEAGE_SCHEMA_URL,
        }
        enforce_openlineage_payload_cap(event)
        events.append(event)
    return events


def verify_demo_sql_guardrails(sql_path: Path | None = None) -> tuple[str, int]:
    """Validate `demo.sql` using `kc_ai_lab.sql_guard.validate_sql_guardrails` (read-only)."""
    target = Path(sql_path) if sql_path is not None else DEMO_SQL_PATH
    sql_text = target.read_text(encoding="utf-8")
    result = validate_sql_guardrails(sql_text, readonly_only=True)
    if not result.ok:
        raise ValueError(f"demo.sql failed SQL guardrails: {result.errors}")
    return sql_text, len(sql_text.encode("utf-8"))


def run_live_bigquery_verification(cfg: KcAiConfig, sql_text: str) -> list[dict[str, Any]]:
    """Run dry-run + bounded read-only BigQuery check of dbt-synced fact models."""
    from google.cloud import bigquery

    rendered = sql_text.replace("`kc_ai_workshop.", f"`{cfg.project_id}.{cfg.bq_dataset}.")
    client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
    dry_job = client.query(
        rendered,
        job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False),
    )
    est_bytes = int(dry_job.total_bytes_processed or 0)
    if est_bytes > cfg.max_bytes_billed:
        raise ValueError(
            f"Estimated scan ({est_bytes:,} B) exceeds max_bytes_billed ({cfg.max_bytes_billed:,} B)."
        )
    job = client.query(
        rendered,
        job_config=bigquery.QueryJobConfig(
            maximum_bytes_billed=cfg.max_bytes_billed,
            labels={"workshop": "kc-ai", "lesson": "05-1-dbt-sync"},
        ),
    )
    return [dict(row.items()) for row in job.result(timeout=60)]


def build_plan(project_label: str, bq_location: str, resource_region: str) -> list[str]:
    """Return ordered human-readable execution steps for Lesson 05.1."""
    return [
        "1. Parse local data/dbt_sample/manifest.json & catalog.json (plus MetricFlow metrics).",
        "2. Merge declared model schemas with physical catalog stats and flag partial coverage gaps.",
        f"3. Build Knowledge Catalog ImportItem JSONL targeting @bigquery ({project_label}, {bq_location.lower()}) with custom aspects in {resource_region}.",
        "4. Build per-model OpenLineage v1 COMPLETE RunEvent payloads and verify UTF-8 size < 5,000,000 bytes.",
        "5. Validate demo.sql with kc_ai_lab.sql_guard (read-only) and, in live mode, verify synced BigQuery fact tables.",
    ]


def run_extraction(
    *,
    project_id: str,
    bq_location: str = "US",
    aspect_location: str = "us-central1",
    gcs_bucket: str | None = None,
    dbt_dir: Path | None = None,
) -> dict[str, Any]:
    """Execute complete deterministic local dbt extraction and return structured summary."""
    manifest, catalog = load_dbt_artifacts(dbt_dir)
    merged_models, missing_catalog = merge_dbt_manifest_and_catalog(manifest, catalog)
    metrics = manifest.get("metrics", {})
    sources = manifest.get("sources", {})
    dbt_project = str(manifest.get("metadata", {}).get("project_name", "dbt_project"))

    import_items = build_metadata_import_items(
        merged_models,
        metrics,
        project_id=project_id,
        bq_location=bq_location,
        aspect_location=aspect_location,
    )
    jsonl_text = serialize_import_jsonl(import_items)
    bucket = gcs_bucket or f"{project_id}-kc-ai-workshop"
    job_spec = build_metadata_job_spec(
        project_id=project_id,
        bq_location=bq_location,
        aspect_location=aspect_location,
        gcs_bucket=bucket,
    )
    ol_events = build_openlineage_run_events(
        merged_models,
        sources,
        project_id=project_id,
        dbt_project_name=dbt_project,
        event_time="2026-12-06T00:00:00Z",
    )
    ol_sizes = [enforce_openlineage_payload_cap(ev) for ev in ol_events]
    sql_text, sql_bytes = verify_demo_sql_guardrails()
    coverage = (len(merged_models) - len(missing_catalog)) / max(1, len(merged_models))

    return {
        "dbt_project": dbt_project,
        "dbt_version": str(manifest.get("metadata", {}).get("dbt_version", "unknown")),
        "merged_models": merged_models,
        "missing_from_catalog": missing_catalog,
        "catalog_coverage": round(coverage, 4),
        "metric_count": len(metrics),
        "import_items": import_items,
        "jsonl_text": jsonl_text,
        "jsonl_bytes": len(jsonl_text.encode("utf-8")),
        "metadata_job_spec": job_spec,
        "openlineage_events": ol_events,
        "openlineage_event_bytes": ol_sizes,
        "max_openlineage_bytes": max(ol_sizes, default=0),
        "sql_text": sql_text,
        "sql_bytes": sql_bytes,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 05.1: dbt Core semantic ingestion & OpenLineage v1 extractor."
    )
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print ordered execution steps without calling cloud APIs.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run local dbt extraction, JSONL/OpenLineage checks, and SQL guardrails offline.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan:
        cfg = load_config()
        label = cfg.masked_project_id if cfg.is_valid_project else "<your-project-id>"
        print(f"[05.1][plan] project={label} bq_location={cfg.bq_location}")
        for step in build_plan(label, cfg.bq_location, cfg.resource_region):
            print(f"  {step}")
        return 0

    if args.dry_run:
        cfg = load_config()
        proj = cfg.project_id if cfg.is_valid_project else DEFAULT_DRY_RUN_PROJECT
        summary = run_extraction(
            project_id=proj,
            bq_location=cfg.bq_location,
            aspect_location=cfg.resource_region,
            gcs_bucket=cfg.effective_bucket or f"{proj}-kc-ai-workshop",
        )
        print(
            f"[05.1][dry-run] dbt_project={summary['dbt_project']} v{summary['dbt_version']} "
            f"| models={len(summary['merged_models'])} "
            f"| catalog_coverage={summary['catalog_coverage']:.0%} "
            f"(missing={summary['missing_from_catalog']})"
        )
        print(
            f"[05.1][dry-run] metadataJobs JSONL: {len(summary['import_items'])} ImportItems, "
            f"{summary['jsonl_bytes']:,} bytes | entrySyncMode="
            f"{summary['metadata_job_spec']['importSpec']['entrySyncMode']} "
            f"| aspectSyncMode={summary['metadata_job_spec']['importSpec']['aspectSyncMode']}"
        )
        print(
            f"[05.1][dry-run] OpenLineage v1: {len(summary['openlineage_events'])} RunEvents, "
            f"max={summary['max_openlineage_bytes']:,} B (< {OPENLINEAGE_MAX_BYTES:,} B cap)"
        )
        print(f"[05.1][dry-run] demo.sql guardrails passed ({summary['sql_bytes']:,} bytes)")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True)
    summary = run_extraction(
        project_id=cfg.project_id,
        bq_location=cfg.bq_location,
        aspect_location=cfg.resource_region,
        gcs_bucket=cfg.effective_bucket,
    )
    rows = run_live_bigquery_verification(cfg, summary["sql_text"])
    print(
        f"[05.1][live] project={cfg.masked_project_id} | verified {len(rows)} BigQuery dbt models "
        f"| JSONL={summary['jsonl_bytes']:,} B | OL events={len(summary['openlineage_events'])}"
    )
    for row in rows:
        print(f"  {row['dbt_model_name']}: rows={row['total_rows']} active={row['active_rows']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
