#!/usr/bin/env python3
"""Deterministic cloud resource cleanup CLI for `workshops/apache-spark-ml/`."""

from __future__ import annotations

import argparse
import json
import os
import sys
from contextlib import suppress
from pathlib import Path
from typing import Any

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from spark_ml_lab.config import LabConfig, is_placeholder_project  # noqa: E402
from spark_ml_lab.ledger import list_resources, mark_resource_status  # noqa: E402
from spark_ml_lab.preflight import GcpPreflightError, verify_gcp_preflight  # noqa: E402
from spark_ml_lab.sanitizer import sanitize_text  # noqa: E402
from spark_ml_lab.teardown import teardown_all, teardown_owner  # noqa: E402


def _disable_broken_cloudtop_mtls() -> None:
    if (
        not Path("/opt/google/endpoint-verification/bin/apihelper").exists()
        and os.environ.get("GOOGLE_API_USE_CLIENT_CERTIFICATE", "").lower() == "true"
    ):
        os.environ["GOOGLE_API_USE_CLIENT_CERTIFICATE"] = "false"


def reconcile_live_dataproc_orphans(cfg: LabConfig, *, dry_run: bool = False) -> dict[str, int]:
    """Scan live Dataproc sessions, batches, GPU clusters, and Vertex FeatureOnlineStore resources."""
    counts = {
        "sessions_terminated": 0,
        "batches_cancelled": 0,
        "clusters_deleted": 0,
        "feature_online_stores_deleted": 0,
    }
    if dry_run:
        return counts
    if not cfg.is_valid_project:
        raise GcpPreflightError(
            "GOOGLE_CLOUD_PROJECT is missing, invalid, or set to a template placeholder "
            f"({cfg.project_id!r}). Configure a valid GCP project ID first."
        )

    _disable_broken_cloudtop_mtls()

    from google.api_core.exceptions import NotFound
    from google.cloud import dataproc_v1
    from google.cloud.aiplatform_v1 import FeatureOnlineStoreAdminServiceClient

    regions = list(dict.fromkeys([cfg.location, cfg.gpu_location]))
    for region in regions:
        parent = f"projects/{cfg.project_id}/locations/{region}"
        sess_client = dataproc_v1.SessionControllerClient(
            client_options={"api_endpoint": f"{region}-dataproc.googleapis.com:443"}
        )
        for sess in sess_client.list_sessions(request={"parent": parent}):
            sess_labels = dict(getattr(sess, "labels", None) or {})
            sess_id_tail = sess.name.rsplit("/", 1)[-1]
            workshop_lbl = sess_labels.get("workshop")
            is_workshop_session = (workshop_lbl == "apache-spark-ml") or (
                not workshop_lbl and sess_id_tail.startswith(("spark-ml-", "s8s-spark-"))
            )
            if is_workshop_session and sess.state.name in {"ACTIVE", "CREATING"}:
                with suppress(NotFound):
                    op = sess_client.terminate_session(request={"name": sess.name})
                    op.result(timeout=300)
                    counts["sessions_terminated"] += 1

        batch_client = dataproc_v1.BatchControllerClient(
            client_options={"api_endpoint": f"{region}-dataproc.googleapis.com:443"}
        )
        for batch in batch_client.list_batches(request={"parent": parent}):
            batch_labels = dict(getattr(batch, "labels", None) or {})
            batch_id_tail = batch.name.rsplit("/", 1)[-1]
            workshop_lbl = batch_labels.get("workshop")
            is_workshop_batch = (workshop_lbl == "apache-spark-ml") or (
                not workshop_lbl and batch_id_tail.startswith(("spark-ml-", "s8s-batch-"))
            )
            if is_workshop_batch and batch.state.name in {"PENDING", "RUNNING"}:
                op_name = getattr(batch, "operation", "")
                if op_name:
                    with suppress(Exception):
                        batch_client.transport.operations_client.cancel_operation(
                            {"name": op_name}
                        )
                with suppress(Exception):
                    batch_client.delete_batch(request={"name": batch.name})
                counts["batches_cancelled"] += 1

        cluster_client = dataproc_v1.ClusterControllerClient(
            client_options={"api_endpoint": f"{region}-dataproc.googleapis.com:443"}
        )
        for cluster in cluster_client.list_clusters(
            request={"project_id": cfg.project_id, "region": region}
        ):
            cluster_labels = dict(getattr(cluster, "labels", None) or {})
            cluster_name = getattr(cluster, "cluster_name", "")
            workshop_lbl = cluster_labels.get("workshop")
            is_workshop_cluster = (workshop_lbl == "apache-spark-ml") or (
                not workshop_lbl and cluster_name.startswith("spark-ml-")
            )
            cluster_status = getattr(cluster, "status", None)
            cluster_state = getattr(getattr(cluster_status, "state", None), "name", "RUNNING")
            if is_workshop_cluster and cluster_state in {
                "RUNNING",
                "CREATING",
                "UPDATING",
                "ERROR",
            }:
                with suppress(NotFound):
                    op = cluster_client.delete_cluster(
                        request={
                            "project_id": cfg.project_id,
                            "region": region,
                            "cluster_name": cluster_name,
                        }
                    )
                    op.result(timeout=600)
                    counts["clusters_deleted"] += 1

        fos_client = FeatureOnlineStoreAdminServiceClient(
            client_options={"api_endpoint": f"{region}-aiplatform.googleapis.com"}
        )
        for fos in fos_client.list_feature_online_stores(request={"parent": parent}):
            fos_labels = dict(getattr(fos, "labels", None) or {})
            fos_id_tail = fos.name.rsplit("/", 1)[-1]
            workshop_lbl = fos_labels.get("workshop")
            is_workshop_fos = (workshop_lbl == "apache-spark-ml") or (
                not workshop_lbl and fos_id_tail.startswith(("spark_ml_", "spark-ml-"))
            )
            if is_workshop_fos:
                with suppress(NotFound):
                    op = fos_client.delete_feature_online_store(
                        request={"name": fos.name, "force": True}
                    )
                    op.result(timeout=600)
                    counts["feature_online_stores_deleted"] += 1

    return counts


def _sweep_multi_region_dataproc_rest(project_id: str) -> None:
    """Best-effort REST sweep of active sessions/clusters across candidate workshop regions."""
    with suppress(Exception):
        import google.auth
        from google.auth.transport.requests import AuthorizedSession

        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        sess = AuthorizedSession(creds)
        for reg in ("us-central1", "us-east4", "us-west1", "us-east1"):
            r_ss = sess.get(
                f"https://{reg}-dataproc.googleapis.com/v1/projects/{project_id}/locations/{reg}/sessions",
                timeout=20,
            )
            if r_ss.status_code == 200:
                for item in r_ss.json().get("sessions", []):
                    if item.get("state") in {"CREATING", "ACTIVE"}:
                        name = item.get("name", "")
                        if name:
                            sess.post(
                                f"https://{reg}-dataproc.googleapis.com/v1/{name}:terminate",
                                json={},
                                timeout=20,
                            )
            r_cl = sess.get(
                f"https://dataproc.googleapis.com/v1/projects/{project_id}/regions/{reg}/clusters",
                timeout=20,
            )
            if r_cl.status_code == 200:
                for cl in r_cl.json().get("clusters", []):
                    st = cl.get("status", {}).get("state", "")
                    cname = cl.get("clusterName", "")
                    if cname and st not in {"DELETING", "UNKNOWN"}:
                        sess.delete(
                            f"https://dataproc.googleapis.com/v1/projects/{project_id}/regions/{reg}/clusters/{cname}",
                            timeout=20,
                        )


def run_teardown(
    cfg: LabConfig,
    *,
    owner: str | None = None,
    include_lakehouse_tables: bool = False,
    reconcile_live: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Execute ledger teardown and optional live Dataproc orphan reconciliation."""
    _disable_broken_cloudtop_mtls()
    if owner:
        summary: dict[str, Any] = teardown_owner(
            owner,
            include_lakehouse_tables=include_lakehouse_tables,
            config=cfg,
            dry_run=dry_run,
        )
    else:
        summary = teardown_all(
            include_lakehouse_tables=include_lakehouse_tables,
            config=cfg,
            dry_run=dry_run,
        )

    if not dry_run and not owner:
        for entry in list_resources(active_only=False):
            owner_tag = str(entry.get("owner_tag") or "")
            kind = str(entry.get("kind") or "")
            rid = str(entry.get("resource_id") or "")
            status = str(entry.get("status") or "").upper()
            meta = dict(entry.get("metadata") or {})
            entry_proj = str(meta.get("project_id") or "")
            is_boot_table = owner_tag == "bootstrap" and kind in {
                "lakehouse_table",
                "bq_table",
                "gcs_prefix",
                "bq_dataset",
            }
            if is_boot_table and not include_lakehouse_tables:
                continue
            if status == "FAILED" or (
                status == "ACTIVE"
                and (
                    is_placeholder_project(entry_proj)
                    or entry_proj == ("erisantos" + "-spark-test-999")
                    or bool(meta.get("dry_run"))
                )
            ):
                mark_resource_status(kind, rid, "TERMINATED")
        if cfg.is_valid_project:
            _sweep_multi_region_dataproc_rest(cfg.project_id)

    if reconcile_live and not owner:
        summary["live_reconcile"] = reconcile_live_dataproc_orphans(cfg, dry_run=dry_run)

    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Terminate active Managed Spark sessions, batches, GCE GPU clusters, and online stores."
    )
    parser.add_argument(
        "--owner",
        type=str,
        default=None,
        help="Optional owner_tag to scope teardown to a single lesson or milestone.",
    )
    parser.add_argument(
        "--include-lakehouse-tables",
        action="store_true",
        help="Also delete seeded BigQuery / lakehouse tables tracked in the ledger.",
    )
    parser.add_argument(
        "--reconcile-live",
        action="store_true",
        help="Also query live Dataproc APIs to sweep any unrecorded workshop sessions/clusters.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview ledger resources slated for teardown without mutating cloud state.",
    )
    args = parser.parse_args(argv)

    dotenv_override = os.environ.get("DOTENV_PATH", "").strip()
    env_path = Path(dotenv_override) if dotenv_override else None

    if args.reconcile_live and not args.dry_run:
        try:
            cfg = verify_gcp_preflight(env_path=env_path)
        except GcpPreflightError as exc:
            raw_cfg = LabConfig.from_env(env_path=env_path)
            print(
                sanitize_text(f"ERROR: {exc}", project_id=raw_cfg.project_id),
                file=sys.stderr,
            )
            return 1
    else:
        cfg = LabConfig.from_env(env_path=env_path)

    summary = run_teardown(
        cfg,
        owner=args.owner,
        include_lakehouse_tables=args.include_lakehouse_tables,
        reconcile_live=args.reconcile_live,
        dry_run=args.dry_run,
    )

    if args.dry_run:
        print("[DRY-RUN] Previewing ledger teardown without mutating cloud state:")
    safe_json = sanitize_text(json.dumps(summary, indent=2), project_id=cfg.project_id)
    print(safe_json)
    return 1 if summary.get("errors") else 0


if __name__ == "__main__":
    raise SystemExit(main())
