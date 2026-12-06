#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Deterministic reverse-order resource teardown CLI for the Lakehouse workshop.

Tears down ledger-tracked resources (Regional Model Armor templates, Cloud DLP v2
templates, Knowledge Catalog entries/scans/products/domains, Lakehouse Iceberg REST
tables/namespaces/catalogs, BigQuery objects, and GCS objects/prefixes) via
``lakehouse_lab.teardown``, removes deleted entries from the ledger, and emits both
a sanitized JSON summary and a trailing plain-text line ``remaining_active: <N>``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

WORKSHOP_DIR: Path = Path(__file__).resolve().parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

DEFAULT_PLACEHOLDER_PROJECT: str = "my-project-id"


def _disable_broken_cloudtop_mtls() -> None:
    """Disable client-certificate mTLS when the Endpoint Verification helper is absent."""
    if not Path("/opt/google/endpoint-verification/bin/apihelper").exists():
        if os.environ.get("GOOGLE_API_USE_CLIENT_CERTIFICATE", "").strip().lower() != "false":
            os.environ["GOOGLE_API_USE_CLIENT_CERTIFICATE"] = "false"


def _build_teardown_config(
    *,
    project: str | None,
    region: str | None,
    bq_location: str | None,
    owner_tag: str | None,
    require_live_auth: bool,
) -> Any:
    from lakehouse_lab.config import (
        DEFAULT_BQ_CONNECTION,
        DEFAULT_BQ_DATASET,
        DEFAULT_BQ_LOCATION,
        DEFAULT_DLP_TEMPLATE_ID,
        DEFAULT_ICEBERG_NAMESPACE,
        DEFAULT_LAKEHOUSE_CATALOG,
        DEFAULT_MODEL_ARMOR_TEMPLATE_ID,
        DEFAULT_RESOURCE_REGION,
        LakehouseConfig,
        load_dotenv_file,
    )
    from lakehouse_lab.preflight import verify_gcp_preflight

    dotenv_override = os.environ.get("DOTENV_PATH", "").strip()
    env_path = Path(dotenv_override) if dotenv_override else None
    dotenv_vals = load_dotenv_file(env_path=env_path)

    merged_env = dict(os.environ)
    if isinstance(dotenv_vals, dict):
        for key, val in dotenv_vals.items():
            if key not in merged_env or not merged_env[key].strip():
                merged_env[key] = str(val)

    if project:
        merged_env["GOOGLE_CLOUD_PROJECT"] = project.strip()
        merged_env["GCP_PROJECT_ID"] = project.strip()
    if region:
        merged_env["GOOGLE_CLOUD_REGION"] = region.strip()
    if bq_location:
        merged_env["BQ_LOCATION"] = bq_location.strip()

    if require_live_auth:
        cfg = verify_gcp_preflight(
            env_path=env_path,
            environ=merged_env,
            check_live_apis=False,
        )
    else:
        raw_proj = (
            project
            or merged_env.get("GOOGLE_CLOUD_PROJECT")
            or merged_env.get("GCP_PROJECT_ID")
            or DEFAULT_PLACEHOLDER_PROJECT
        ).strip() or DEFAULT_PLACEHOLDER_PROJECT
        cfg = LakehouseConfig(
            project_id=raw_proj,
            region=(
                region or merged_env.get("GOOGLE_CLOUD_REGION") or DEFAULT_RESOURCE_REGION
            ).strip(),
            bq_location=(
                bq_location or merged_env.get("BQ_LOCATION") or DEFAULT_BQ_LOCATION
            ).strip(),
            bq_dataset=(merged_env.get("BQ_DATASET") or DEFAULT_BQ_DATASET).strip(),
            bq_connection=(merged_env.get("BQ_CONNECTION") or DEFAULT_BQ_CONNECTION).strip(),
            lakehouse_catalog=(
                merged_env.get("LAKEHOUSE_CATALOG") or DEFAULT_LAKEHOUSE_CATALOG
            ).strip(),
            iceberg_namespace=(
                merged_env.get("ICEBERG_NAMESPACE") or DEFAULT_ICEBERG_NAMESPACE
            ).strip(),
            gcs_bucket=(merged_env.get("GCS_BUCKET") or "").strip(),
            dlp_template_id=(
                merged_env.get("DLP_TEMPLATE_ID") or DEFAULT_DLP_TEMPLATE_ID
            ).strip(),
            model_armor_template_id=(
                merged_env.get("MODEL_ARMOR_TEMPLATE_ID") or DEFAULT_MODEL_ARMOR_TEMPLATE_ID
            ).strip(),
            owner_tag=owner_tag or "workshop",
        )

    return replace(
        cfg,
        region=region.strip() if region else cfg.region,
        bq_location=bq_location.strip() if bq_location else cfg.bq_location,
        owner_tag=owner_tag or cfg.owner_tag,
    )


_PENDING_STATUSES: frozenset[str] = frozenset({"ACTIVE", "FAILED"})


def _get_teardown_priority_map() -> dict[str, int]:
    """Return reverse-order teardown priorities matching `lakehouse_lab.teardown`."""
    from lakehouse_lab.teardown import _TEARDOWN_PRIORITY

    merged = dict(_TEARDOWN_PRIORITY)
    merged.setdefault("dataplex_entry_group", 24)
    merged.setdefault("dataplex_aspect_type", 26)
    return merged


def _teardown_sort_key(
    entry: Mapping[str, Any],
    priority_map: Mapping[str, int],
) -> tuple[int, int, str]:
    """Order by `_TEARDOWN_PRIORITY`, deeper child paths before parents, then resource ID."""
    kind = str(entry.get("kind", "")).strip().lower()
    res_id = str(entry.get("resource_id", "")).strip()
    return (priority_map.get(kind, 99), -res_id.count("/"), res_id)


def _read_active_without_creating_lock(
    ledger_path: Path,
    *,
    owner_tag: str | None,
) -> list[dict[str, Any]]:
    """Read pending (`ACTIVE` or `FAILED`) entries sorted for teardown without creating locks."""
    if not ledger_path.is_file():
        return []
    try:
        data = json.loads(ledger_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    resources = data.get("resources", []) if isinstance(data, dict) else []
    results: list[dict[str, Any]] = []
    for entry in resources:
        if not isinstance(entry, dict):
            continue
        if str(entry.get("status", "")).strip().upper() not in _PENDING_STATUSES:
            continue
        if owner_tag is not None and entry.get("owner_tag") != owner_tag:
            continue
        results.append(entry)
    priority_map = _get_teardown_priority_map()
    results.sort(key=lambda rec: _teardown_sort_key(rec, priority_map))
    return results


def _list_pending_resources(
    *,
    owner_tag: str | None,
    ledger_path: Path,
) -> list[dict[str, Any]]:
    """Return all `ACTIVE` and `FAILED` ledger entries for `owner_tag` (or all owners)."""
    from lakehouse_lab.ledger import list_resources

    entries = list_resources(owner_tag=owner_tag, ledger_path=ledger_path)
    return [
        entry
        for entry in entries
        if str(entry.get("status", "")).strip().upper() in _PENDING_STATUSES
    ]


def run_teardown(
    *,
    project: str | None = None,
    region: str | None = None,
    bq_location: str | None = None,
    owner_tag: str | None = None,
    teardown_all_owners: bool = False,
    dry_run: bool = False,
    ledger_path: Path | None = None,
    clients: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Run owner-scoped or full reverse-order ledger teardown (or dry-run preview)."""
    _disable_broken_cloudtop_mtls()
    from lakehouse_lab.config import mask_identifier
    from lakehouse_lab.ledger import (
        mark_resource_status,
        remove_resource,
        resolve_ledger_path,
    )
    from lakehouse_lab.teardown import teardown_all, teardown_owner

    resolved_ledger = resolve_ledger_path(ledger_path)
    scoped_owner = owner_tag.strip() if (owner_tag and not teardown_all_owners) else None
    scope = "owner" if scoped_owner else "all"

    if dry_run:
        cfg = _build_teardown_config(
            project=project,
            region=region,
            bq_location=bq_location,
            owner_tag=scoped_owner,
            require_live_auth=False,
        )
        pending = _read_active_without_creating_lock(resolved_ledger, owner_tag=scoped_owner)
        planned = [f"{r.get('kind', '')}:{r.get('resource_id', '')}" for r in pending]
        return {
            "dry_run": True,
            "scope": scope,
            "project_masked": mask_identifier(cfg.project_id),
            "region": cfg.region,
            "owner_tag": scoped_owner or "all",
            "planned": planned,
            "deleted": [],
            "failed": [],
            "remaining_active": len(pending),
            "ledger_path": resolved_ledger.name,
        }

    existing_pending = _list_pending_resources(owner_tag=scoped_owner, ledger_path=resolved_ledger)
    require_auth = bool(existing_pending) and not bool(clients)
    cfg = _build_teardown_config(
        project=project,
        region=region,
        bq_location=bq_location,
        owner_tag=scoped_owner,
        require_live_auth=require_auth,
    )

    # Re-queue FAILED entries so retry runs attempt deletion again even if a caller
    # invokes a teardown implementation that selects only ACTIVE status rows.
    for entry in existing_pending:
        if str(entry.get("status", "")).strip().upper() == "FAILED":
            mark_resource_status(
                str(entry.get("kind", "")),
                str(entry.get("resource_id", "")),
                "ACTIVE",
                expected_owner_tag=scoped_owner,
                ledger_path=resolved_ledger,
            )

    if scoped_owner:
        report = teardown_owner(
            cfg,
            scoped_owner,
            dry_run=False,
            ledger_path=resolved_ledger,
            clients=clients,
        )
    else:
        report = teardown_all(
            cfg,
            dry_run=False,
            ledger_path=resolved_ledger,
            clients=clients,
        )

    # Remove successfully deleted entries from the ledger cleanly while preserving failures.
    for entry_key in report.deleted:
        kind, sep, res_id = entry_key.partition(":")
        if sep and kind and res_id:
            remove_resource(kind, res_id, ledger_path=resolved_ledger)

    remaining = len(_list_pending_resources(owner_tag=scoped_owner, ledger_path=resolved_ledger))
    report_dict = asdict(report)
    return {
        "dry_run": False,
        "scope": scope,
        "project_masked": mask_identifier(cfg.project_id),
        "region": cfg.region,
        "owner_tag": report_dict.get("owner_tag", scoped_owner or "all"),
        "planned": report_dict.get("planned", []),
        "deleted": report_dict.get("deleted", []),
        "failed": report_dict.get("failed", []),
        "remaining_active": remaining,
        "ledger_path": resolved_ledger.name,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Teardown ledger-tracked Lakehouse workshop resources in reverse order."
    )
    parser.add_argument(
        "--project",
        "--project-id",
        dest="project",
        type=str,
        default=None,
        help="Target Google Cloud project ID (overrides GOOGLE_CLOUD_PROJECT).",
    )
    parser.add_argument(
        "--owner",
        "--owner-tag",
        dest="owner_tag",
        type=str,
        default=None,
        help="Scope teardown to active resources recorded under a specific ledger owner_tag.",
    )
    parser.add_argument(
        "--all",
        dest="teardown_all_owners",
        action="store_true",
        help="Teardown all active ledger-tracked resources across every owner and remove them from the ledger.",
    )
    parser.add_argument(
        "--region",
        type=str,
        default=None,
        help="Regional endpoint location for Lakehouse, DLP v2, and Model Armor cleanup (default: us-central1).",
    )
    parser.add_argument(
        "--bq-location",
        type=str,
        default=None,
        help="BigQuery location for writable workshop resources (default: us-central1).",
    )
    parser.add_argument(
        "--ledger-path",
        type=Path,
        default=None,
        help="Optional override path for the lakehouse_lab JSON resource ledger.",
    )
    parser.add_argument(
        "--json",
        dest="emit_json",
        action="store_true",
        default=True,
        help="Emit structured sanitized JSON summary alongside the trailing remaining_active line.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview ledger resources slated for teardown without deleting resources or mutating the ledger.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning `0` when zero failures occurred, else `1` (or `2` on preflight error)."""
    args = _build_parser().parse_args(list(argv) if argv is not None else None)
    _disable_broken_cloudtop_mtls()

    from lakehouse_lab.config import load_dotenv_file
    from lakehouse_lab.preflight import LakehousePreflightError
    from lakehouse_lab.sanitizer import sanitize_text

    dotenv_override = os.environ.get("DOTENV_PATH", "").strip()
    dotenv_vals = load_dotenv_file(env_path=Path(dotenv_override) if dotenv_override else None)
    dotenv_proj = (
        dotenv_vals.get("GOOGLE_CLOUD_PROJECT") if isinstance(dotenv_vals, dict) else None
    )
    effective_project_id = (
        args.project
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
        or os.environ.get("GCP_PROJECT_ID")
        or dotenv_proj
        or None
    )

    try:
        summary = run_teardown(
            project=args.project,
            region=args.region,
            bq_location=args.bq_location,
            owner_tag=args.owner_tag,
            teardown_all_owners=args.teardown_all_owners,
            dry_run=args.dry_run,
            ledger_path=args.ledger_path,
        )
    except LakehousePreflightError as exc:
        print(
            sanitize_text(f"PREFLIGHT ERROR: {exc}", project_id=effective_project_id),
            file=sys.stderr,
        )
        if getattr(exc, "hint", ""):
            print(f"Hint: {exc.hint}", file=sys.stderr)
        return int(getattr(exc, "exit_code", 2))

    raw_json = json.dumps(summary, indent=2)
    print(sanitize_text(raw_json, project_id=effective_project_id))
    print(f"remaining_active: {summary['remaining_active']}")
    return 1 if summary.get("failed") else 0


if __name__ == "__main__":
    raise SystemExit(main())
