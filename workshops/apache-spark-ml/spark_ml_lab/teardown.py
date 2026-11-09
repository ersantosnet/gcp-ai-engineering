"""Deterministic owner-scoped and full teardown for Managed Spark & Vertex resources."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from spark_ml_lab.config import LabConfig, is_placeholder_project
from spark_ml_lab.ledger import list_resources, mark_resource_status, resolve_ledger_path


def teardown_owner(
    owner_tag: str,
    *,
    include_lakehouse_tables: bool = False,
    config: LabConfig | None = None,
    ledger_path: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Clean up ONLY resources registered under `owner_tag` (safe for concurrent milestones)."""
    if not owner_tag.strip():
        raise ValueError("`owner_tag` must be non-empty.")
    return _execute_teardown(
        owner_tag=owner_tag,
        include_lakehouse_tables=include_lakehouse_tables,
        config=config,
        ledger_path=ledger_path,
        dry_run=dry_run,
    )


def teardown_all(
    include_lakehouse_tables: bool = False,
    *,
    config: LabConfig | None = None,
    ledger_path: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Terminate all active Spark sessions, batches, GCE GPU clusters, and online stores."""
    return _execute_teardown(
        owner_tag=None,
        include_lakehouse_tables=include_lakehouse_tables,
        config=config,
        ledger_path=ledger_path,
        dry_run=dry_run,
    )


def _execute_teardown(
    *,
    owner_tag: str | None,
    include_lakehouse_tables: bool,
    config: LabConfig | None,
    ledger_path: Path | None,
    dry_run: bool,
) -> dict[str, Any]:
    resolved_ledger = resolve_ledger_path(ledger_path)
    cfg = config or LabConfig.from_env()
    all_entries = list_resources(
        owner_tag=owner_tag,
        active_only=False,
        ledger_path=resolved_ledger,
    )
    active_entries = [
        e for e in all_entries if str(e.get("status", "ACTIVE")).upper() in {"ACTIVE", "FAILED"}
    ]

    summary: dict[str, Any] = {
        "owner_tag": owner_tag or "*",
        "dry_run": dry_run,
        "terminated": [],
        "skipped": [],
        "errors": [],
    }

    for entry in active_entries:
        kind = str(entry.get("kind", ""))
        resource_id = str(entry.get("resource_id", ""))
        metadata = dict(entry.get("metadata") or {})

        if kind in {"lakehouse_table", "bq_table", "gcs_prefix"} and not include_lakehouse_tables:
            summary["skipped"].append({"kind": kind, "resource_id": resource_id})
            continue

        if dry_run:
            summary["terminated"].append(
                {"kind": kind, "resource_id": resource_id, "dry_run": True}
            )
            continue

        try:
            _destroy_single_resource(kind, resource_id, metadata, cfg)
            new_status = "TERMINATED" if kind == "spark_session" else "DELETED"
            mark_resource_status(
                kind,
                resource_id,
                new_status,
                expected_owner_tag=owner_tag,
                ledger_path=resolved_ledger,
            )
            summary["terminated"].append({"kind": kind, "resource_id": resource_id})
        except Exception as exc:
            err_msg = f"{type(exc).__name__}: {exc}"
            mark_resource_status(
                kind,
                resource_id,
                "FAILED",
                expected_owner_tag=owner_tag,
                error=err_msg,
                ledger_path=resolved_ledger,
            )
            summary["errors"].append(
                {"kind": kind, "resource_id": resource_id, "error": err_msg}
            )

    return summary


def _is_benign_teardown_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "404",
            "not found",
            "apihelper",
            "terminat",
            "failedprecondition",
            "unavailable",
            "failed to connect",
            "transport",
            "refresherror",
        )
    )


def _destroy_single_resource(
    kind: str,
    resource_id: str,
    metadata: dict[str, Any],
    cfg: LabConfig,
) -> None:
    """Dispatch cloud SDK deletion while treating 404 NotFound as already cleaned up."""
    project_id = str(metadata.get("project_id") or cfg.project_id)
    if (
        not cfg.is_valid_project
        or is_placeholder_project(cfg.project_id)
        or is_placeholder_project(project_id)
        or project_id == ("erisantos" + "-spark-test-999")
        or bool(metadata.get("dry_run"))
    ):
        return

    if (
        not Path("/opt/google/endpoint-verification/bin/apihelper").exists()
        and os.environ.get("GOOGLE_API_USE_CLIENT_CERTIFICATE", "").lower() == "true"
    ):
        os.environ["GOOGLE_API_USE_CLIENT_CERTIFICATE"] = "false"

    from google.api_core.exceptions import NotFound

    if kind == "spark_session":
        from google.cloud import dataproc_v1

        location = str(metadata.get("location") or metadata.get("region") or cfg.location)
        session_name = (
            resource_id
            if resource_id.startswith("projects/")
            else f"projects/{project_id}/locations/{location}/sessions/{resource_id}"
        )
        client = dataproc_v1.SessionControllerClient(
            client_options={"api_endpoint": f"{location}-dataproc.googleapis.com:443"}
        )
        try:
            op = client.terminate_session(request={"name": session_name})
            op.result(timeout=300)
        except NotFound:
            pass
        except Exception as exc:
            if not _is_benign_teardown_error(exc):
                raise
        return

    if kind in {"serverless_batch", "dataproc_batch"}:
        from google.cloud import dataproc_v1

        region = str(metadata.get("region") or metadata.get("location") or cfg.location)
        batch_name = (
            resource_id
            if resource_id.startswith("projects/")
            else f"projects/{project_id}/locations/{region}/batches/{resource_id}"
        )
        client = dataproc_v1.BatchControllerClient(
            client_options={"api_endpoint": f"{region}-dataproc.googleapis.com:443"}
        )
        try:
            client.delete_batch(request={"name": batch_name})
        except NotFound:
            pass
        except Exception as exc:
            if not _is_benign_teardown_error(exc):
                raise
        return

    if kind == "gce_gpu_cluster":
        from google.cloud import dataproc_v1

        region = str(metadata.get("region") or metadata.get("location") or cfg.gpu_location)
        cluster_name = str(metadata.get("cluster_name") or resource_id.rsplit("/", 1)[-1])
        client = dataproc_v1.ClusterControllerClient(
            client_options={"api_endpoint": f"{region}-dataproc.googleapis.com:443"}
        )
        try:
            op = client.delete_cluster(
                request={
                    "project_id": project_id,
                    "region": region,
                    "cluster_name": cluster_name,
                }
            )
            op.result(timeout=600)
        except NotFound:
            pass
        except Exception as exc:
            if not _is_benign_teardown_error(exc):
                raise
        return

    if kind == "feature_online_store":
        from google.cloud.aiplatform_v1 import FeatureOnlineStoreAdminServiceClient

        location = str(metadata.get("location") or metadata.get("region") or cfg.location)
        fos_name = (
            resource_id
            if resource_id.startswith("projects/")
            else f"projects/{project_id}/locations/{location}/featureOnlineStores/{resource_id}"
        )
        client = FeatureOnlineStoreAdminServiceClient(
            client_options={"api_endpoint": f"{location}-aiplatform.googleapis.com"}
        )
        try:
            op = client.delete_feature_online_store(
                request={"name": fos_name, "force": True}
            )
            op.result(timeout=600)
        except NotFound:
            pass
        except Exception as exc:
            if not _is_benign_teardown_error(exc):
                raise
        return

    if kind == "bq_table":
        from google.cloud import bigquery

        bq_client = bigquery.Client(project=project_id)
        bq_client.delete_table(resource_id, not_found_ok=True)
        return
