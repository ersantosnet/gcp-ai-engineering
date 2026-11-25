#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Standalone TheLook 2-table BigQuery copy and Knowledge Catalog aspect seeder.

Creates two 500-row, 7-day-expiring slices inside `<project>.adk_workshop`:
  - `thelook_orders_copy` (tagged `INTERNAL` in Knowledge Catalog)
  - `thelook_users_copy` (tagged `RESTRICTED_PII` in Knowledge Catalog)

Public tables under `bigquery-public-data.thelook_ecommerce` are read-only and
externally owned, so custom project-owned Knowledge Catalog aspects must be
attached to project-owned copied tables. Both copied tables are recorded in
`adk_lab.ledger` as `kind="bq_table"` so `infra/teardown.py` cleans them up cleanly.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_SLUG = "google-adk-intermediate"
INFRA_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = INFRA_DIR.parent
SHARED_DIR = WORKSHOP_DIR.parent / "google-adk-shared"
OWNER_TAG = "intermediate_seed_thelook"

PLACEHOLDER_PROJECTS: frozenset[str] = frozenset(
    {
        "",
        "my-project",
        "my-project-id",
        "my-gcp-project-id",
        "my_project_id",
        "your-project",
        "your-project-id",
        "your-gcp-project-id",
        "your_project_id",
        "project-id",
        "example-project",
        "example-project-id",
        "placeholder-project",
        "redacted-project",
        "[your-project-id]",
        "<your-project-id>",
        "todo",
        "changeme",
        "replace-me",
    }
)

TABLE_SPECS: tuple[dict[str, str], ...] = (
    {
        "source_table": "bigquery-public-data.thelook_ecommerce.orders",
        "target_table": "thelook_orders_copy",
        "classification": "INTERNAL",
        "pii_columns": "",
    },
    {
        "source_table": "bigquery-public-data.thelook_ecommerce.users",
        "target_table": "thelook_users_copy",
        "classification": "RESTRICTED_PII",
        "pii_columns": "email,first_name,last_name",
    },
)


def _is_placeholder_project(project_id: str) -> bool:
    cleaned = project_id.strip()
    if not cleaned or cleaned.lower() in PLACEHOLDER_PROJECTS:
        return True
    return (cleaned.startswith("[") and cleaned.endswith("]")) or (
        cleaned.startswith("<") and cleaned.endswith(">")
    )


def _mask_project_id(project_id: str) -> str:
    cleaned = project_id.strip()
    if _is_placeholder_project(cleaned):
        return "my-project-id"
    if len(cleaned) <= 6:
        return "***"
    return f"{cleaned[:3]}***{cleaned[-2:]}"


def _resolve_project(project_arg: str) -> str:
    project_id = project_arg.strip() or os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
    if not project_id:
        env_file = WORKSHOP_DIR / ".env"
        if env_file.is_file():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or "=" not in stripped:
                    continue
                key, raw_val = stripped.removeprefix("export ").split("=", 1)
                val = raw_val.strip().strip('"').strip("'")
                if key.strip() == "GOOGLE_CLOUD_PROJECT" and not _is_placeholder_project(val):
                    project_id = val
                    break
    return project_id or "my-project-id"


def build_seed_plan(
    project_id: str,
    *,
    dataset_id: str = "adk_workshop",
    bq_location: str = "US",
    aspect_location: str = "global",
    aspect_type_id: str = "adk-data-sensitivity",
    row_limit: int = 500,
    expiration_days: int = 7,
) -> dict[str, Any]:
    """Build a deterministic dry-run seeding plan with zero cloud calls."""
    masked = _mask_project_id(project_id)
    tables = [
        {
            "source_table": spec["source_table"],
            "target_table": f"{masked}.{dataset_id}.{spec['target_table']}",
            "ledger_kind": "bq_table",
            "row_limit": row_limit,
            "expiration_days": expiration_days,
            "knowledge_catalog_aspect": {
                "aspect_type": f"projects/{masked}/locations/{aspect_location}/aspectTypes/{aspect_type_id}",
                "classification": spec["classification"],
                "pii_columns": spec["pii_columns"],
            },
        }
        for spec in TABLE_SPECS
    ]
    return {
        "workshop": WORKSHOP_SLUG,
        "mode": "dry-run",
        "project_masked": masked,
        "dataset_id": dataset_id,
        "bq_location": bq_location,
        "aspect_location": aspect_location,
        "aspect_type_id": aspect_type_id,
        "owner_tag": OWNER_TAG,
        "tables": tables,
    }


def copy_thelook_tables(
    project_id: str,
    *,
    dataset_id: str = "adk_workshop",
    bq_location: str = "US",
    row_limit: int = 500,
    expiration_days: int = 7,
    ledger_path: Path | None = None,
) -> list[str]:
    """Copy two bounded TheLook slices into `<project>.<dataset_id>` and record in `adk_lab.ledger`."""
    from google.cloud import bigquery

    if SHARED_DIR.is_dir() and str(SHARED_DIR) not in sys.path:
        sys.path.append(str(SHARED_DIR))
    from adk_lab.ledger import record_resource

    client = bigquery.Client(project=project_id, location=bq_location)
    created: list[str] = []
    for spec in TABLE_SPECS:
        target_fqn = f"{project_id}.{dataset_id}.{spec['target_table']}"
        sql = (
            f"CREATE OR REPLACE TABLE `{target_fqn}` "
            f"OPTIONS(expiration_timestamp=TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL {int(expiration_days)} DAY)) AS "
            f"SELECT * FROM `{spec['source_table']}` LIMIT {int(row_limit)}"
        )
        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
        client.query(sql, job_config=cfg).result()
        record_resource(
            kind="bq_table",
            resource_id=target_fqn,
            owner_tag=OWNER_TAG,
            workshop=WORKSHOP_SLUG,
            metadata={
                "project_id": project_id,
                "dataset_id": dataset_id,
                "table_id": spec["target_table"],
                "classification": spec["classification"],
            },
            ledger_path=ledger_path,
        )
        created.append(target_fqn)
    return created


def attach_sensitivity_aspects(
    project_id: str,
    *,
    dataset_id: str = "adk_workshop",
    bq_location: str = "us",
    aspect_location: str = "global",
    aspect_type_id: str = "adk-data-sensitivity",
) -> list[str]:
    """Attach the Knowledge Catalog `adk-data-sensitivity` aspect to both copied tables."""
    import time
    from google.api_core import exceptions as gcp_exceptions
    from google.cloud import dataplex_v1
    from google.protobuf import field_mask_pb2, struct_pb2

    client = dataplex_v1.CatalogServiceClient()
    aspect_type_full = f"projects/{project_id}/locations/{aspect_location}/aspectTypes/{aspect_type_id}"
    aspect_key = f"{project_id}.{aspect_location}.{aspect_type_id}"
    updated: list[str] = []

    for spec in TABLE_SPECS:
        table_name = spec["target_table"]
        entry_name = (
            f"projects/{project_id}/locations/{bq_location.lower()}/entryGroups/@bigquery/entries/"
            f"bigquery.googleapis.com/projects/{project_id}/datasets/{dataset_id}/tables/{table_name}"
        )
        data = struct_pb2.Struct()
        data.update(
            {
                "classification": spec["classification"],
                "pii_columns": spec["pii_columns"],
            }
        )
        entry = dataplex_v1.Entry(
            name=entry_name,
            aspects={
                aspect_key: dataplex_v1.Aspect(
                    aspect_type=aspect_type_full,
                    data=data,
                )
            },
        )
        request = dataplex_v1.UpdateEntryRequest(
            entry=entry,
            update_mask=field_mask_pb2.FieldMask(paths=["aspects"]),
            allow_missing=False,
        )
        for attempt in range(1, 7):
            try:
                client.update_entry(request=request)
                break
            except (gcp_exceptions.NotFound, gcp_exceptions.PermissionDenied) as exc:
                # Newly created BigQuery tables sync asynchronously to Dataplex @bigquery entries.
                if attempt == 6 or (
                    isinstance(exc, gcp_exceptions.PermissionDenied)
                    and "ENTRY_NOT_FOUND" not in str(exc)
                    and "may not exist" not in str(exc)
                ):
                    raise
                time.sleep(10)
        updated.append(f"{dataset_id}.{table_name}:{spec['classification']}")
    return updated


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Seed copied TheLook BigQuery tables and Knowledge Catalog sensitivity aspects."
    )
    parser.add_argument(
        "--project-id",
        default="",
        help="Target GCP project ID (defaults to GOOGLE_CLOUD_PROJECT).",
    )
    parser.add_argument(
        "--dataset-id",
        default=os.environ.get("BQ_WORKSHOP_DATASET", "adk_workshop"),
        help="Target BigQuery dataset (default: adk_workshop).",
    )
    parser.add_argument(
        "--bq-location",
        default=os.environ.get("BQ_LOCATION", "US"),
        help="BigQuery dataset location (default: US).",
    )
    parser.add_argument(
        "--aspect-location",
        default=os.environ.get("ASPECT_TYPE_LOCATION", "global"),
        help="Knowledge Catalog aspect type location (default: global).",
    )
    parser.add_argument(
        "--aspect-type-id",
        default=os.environ.get("ASPECT_TYPE_ID", "adk-data-sensitivity"),
        help="Knowledge Catalog aspect type ID (default: adk-data-sensitivity).",
    )
    parser.add_argument(
        "--row-limit",
        type=int,
        default=500,
        help="Number of rows to copy per TheLook table (default: 500).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned table copy and aspect attachment steps without cloud calls.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Execute BigQuery table copies, record in adk_lab.ledger, and attach Knowledge Catalog aspects.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    project_id = _resolve_project(args.project_id)
    if args.dry_run or not args.apply:
        plan = build_seed_plan(
            project_id,
            dataset_id=args.dataset_id,
            bq_location=args.bq_location,
            aspect_location=args.aspect_location,
            aspect_type_id=args.aspect_type_id,
            row_limit=args.row_limit,
        )
        print(f"[DRY-RUN] {WORKSHOP_SLUG} TheLook seed plan (zero cloud calls):")
        print(json.dumps(plan, indent=2))
        return 0

    if _is_placeholder_project(project_id):
        print(
            "ERROR: Missing or placeholder GOOGLE_CLOUD_PROJECT. "
            "Export GOOGLE_CLOUD_PROJECT or pass --project-id.",
            file=sys.stderr,
        )
        return 2

    created = copy_thelook_tables(
        project_id,
        dataset_id=args.dataset_id,
        bq_location=args.bq_location,
        row_limit=args.row_limit,
    )
    attached = attach_sensitivity_aspects(
        project_id,
        dataset_id=args.dataset_id,
        bq_location=args.bq_location,
        aspect_location=args.aspect_location,
        aspect_type_id=args.aspect_type_id,
    )
    masked = _mask_project_id(project_id)
    print(
        json.dumps(
            {
                "workshop": WORKSHOP_SLUG,
                "mode": "apply",
                "project_masked": masked,
                "tables_created_count": len(created),
                "aspects_attached": attached,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
