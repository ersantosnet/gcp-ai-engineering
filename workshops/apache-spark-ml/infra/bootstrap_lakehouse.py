#!/usr/bin/env python3
"""Idempotent GCP Project, Network, BigLake Iceberg & Medallion Bootstrap (`my-project-id`).

Executes non-interactive REST + SDK provisioning without `gcloud auth *` subprocesses:
  - Step 0: Dynamic sibling discovery (`~/.config/gcloud/configurations/config_default` + ADC)
  - Step 1: Idempotent target GCP project (`--project-id` / `GOOGLE_CLOUD_PROJECT`) & billing setup
  - Step 2: Batch activation of all 16 workshop APIs + regional NVIDIA L4 GPU quota discovery
  - Step 3: Custom VPC (`spark-ml-vpc`), PGA subnets, shuffle firewall, Cloud NAT, GCS buckets,
            BigLake Iceberg REST catalog (`CREDENTIAL_MODE_VENDED_CREDENTIALS`), BigQuery
            `spark_ml_workshop` dataset + `spark-lakehouse-conn` connection, and IAM bindings
  - Step 4: Public Iceberg catalog verification + multi-snapshot Iceberg v2/v3 & Delta Lake
            `UniForm` + BigQuery + GCS multimodal seeding
  - Step 5: Optional `--build-venv` (`venv-pack`) and `--execute-nb00` (`nbclient` + sanitizer)
"""

from __future__ import annotations

import argparse
import configparser
import json
import os
import struct
import sys
import time
import zlib
from contextlib import suppress
from dataclasses import replace
from pathlib import Path
from typing import Any

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from infra.build_venv_archive import build_and_upload_venv_archive  # noqa: E402
from spark_ml_lab.config import LabConfig, is_placeholder_project, mask_identifier  # noqa: E402
from spark_ml_lab.ledger import record_resource  # noqa: E402
from spark_ml_lab.preflight import GcpPreflightError, verify_gcp_preflight  # noqa: E402
from spark_ml_lab.sanitizer import sanitize_notebook_file  # noqa: E402
from spark_ml_lab.sessions import get_spark_session  # noqa: E402
from spark_ml_lab.teardown import teardown_owner  # noqa: E402

DEFAULT_PLACEHOLDER_PROJECT = "my-project-id"
CLOUD_PLATFORM_SCOPE = "https://www.googleapis.com/auth/cloud-platform"

WORKSHOP_APIS: tuple[str, ...] = (
    "serviceusage.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "iam.googleapis.com",
    "compute.googleapis.com",
    "storage.googleapis.com",
    "bigquery.googleapis.com",
    "bigquerystorage.googleapis.com",
    "bigqueryconnection.googleapis.com",
    "biglake.googleapis.com",
    "dataproc.googleapis.com",
    "aiplatform.googleapis.com",
    "dlp.googleapis.com",
    "modelarmor.googleapis.com",
    "artifactregistry.googleapis.com",
    "monitoring.googleapis.com",
    "dataplex.googleapis.com",
)

GPU_CANDIDATE_REGIONS: tuple[str, ...] = (
    "us-central1",
    "us-east4",
    "us-west1",
    "us-east1",
)


def _read_gcloud_default_config() -> tuple[str, str]:
    """Read `(sibling_project, active_account)` from `~/.config/gcloud` via stdlib `configparser`."""
    cfg_path = Path.home() / ".config" / "gcloud" / "configurations" / "config_default"
    if not cfg_path.is_file():
        return "", ""
    parser = configparser.ConfigParser()
    parser.read(cfg_path, encoding="utf-8")
    sibling_proj = parser.get("core", "project", fallback="").strip()
    account = parser.get("core", "account", fallback="").strip()
    return sibling_proj, account


def _poll_lro(
    session: Any,
    lro_url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout_seconds: int = 300,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        resp = session.get(lro_url, headers=headers, timeout=30)
        if resp.status_code >= 400:
            raise RuntimeError(f"LRO poll failed ({resp.status_code}): {resp.text[:300]}")
        payload = resp.json()
        if payload.get("done"):
            if "error" in payload:
                raise RuntimeError(f"Operation failed: {payload['error']}")
            return payload
        time.sleep(3.0)
    raise TimeoutError(f"Timed out waiting for operation {lro_url}")


def _poll_compute_op(
    session: Any,
    op_self_link: str,
    *,
    timeout_seconds: int = 300,
) -> None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        resp = session.get(op_self_link, timeout=30)
        if resp.status_code >= 400:
            raise RuntimeError(f"Compute op poll failed ({resp.status_code}): {resp.text[:300]}")
        body = resp.json()
        if body.get("status") == "DONE":
            if body.get("error"):
                raise RuntimeError(f"Compute operation error: {body['error']}")
            return
        time.sleep(2.5)
    raise TimeoutError(f"Timed out waiting for Compute operation: {op_self_link}")


def _discover_sibling_parent_and_billing(
    session: Any,
    sibling_project: str,
) -> tuple[str | None, str | None]:
    """Resolve organization/folder `parent` and `billingAccountName` from active sibling project."""
    parent: str | None = None
    billing_account: str | None = None

    if sibling_project and not is_placeholder_project(sibling_project):
        proj_resp = session.get(
            f"https://cloudresourcemanager.googleapis.com/v3/projects/{sibling_project}",
            timeout=20,
        )
        if proj_resp.status_code == 200:
            parent = proj_resp.json().get("parent")

        bill_resp = session.get(
            f"https://cloudbilling.googleapis.com/v1/projects/{sibling_project}/billingInfo",
            timeout=20,
        )
        if bill_resp.status_code == 200:
            data = bill_resp.json()
            if data.get("billingEnabled") and data.get("billingAccountName"):
                billing_account = data["billingAccountName"]

    if not billing_account:
        list_resp = session.get("https://cloudbilling.googleapis.com/v1/billingAccounts", timeout=20)
        if list_resp.status_code == 200:
            for acct in list_resp.json().get("billingAccounts", []):
                if acct.get("open") and acct.get("name"):
                    billing_account = acct["name"]
                    break

    return parent, billing_account


def _ensure_project_and_billing(
    session: Any,
    project_id: str,
    *,
    parent: str | None,
    billing_account: str | None,
) -> None:
    """Idempotently ensure `project_id` exists in `ACTIVE` state and has billing attached."""
    get_url = f"https://cloudresourcemanager.googleapis.com/v3/projects/{project_id}"
    resp = session.get(get_url, timeout=20)
    if resp.status_code == 200:
        state = resp.json().get("state")
        if state != "ACTIVE":
            raise GcpPreflightError(
                f"Target project {mask_identifier(project_id)} exists in state={state!r}."
            )
        print(f"[Step 1] Reusing existing ACTIVE project {mask_identifier(project_id)}")
    elif resp.status_code in {403, 404}:
        body: dict[str, Any] = {
            "projectId": project_id,
            "displayName": "GCP AI Eng Spark ML",
        }
        if parent:
            body["parent"] = parent
        create_resp = session.post(
            "https://cloudresourcemanager.googleapis.com/v3/projects",
            json=body,
            timeout=30,
        )
        if create_resp.status_code == 409:
            raise GcpPreflightError(
                f"Project ID {mask_identifier(project_id)} returned HTTP 409 ALREADY_EXISTS "
                "under another organization/owner. Halting per strict project safety policy."
            )
        if create_resp.status_code >= 400:
            raise GcpPreflightError(
                f"Failed creating project {mask_identifier(project_id)} "
                f"(HTTP {create_resp.status_code}): {create_resp.text[:300]}"
            )
        op_name = create_resp.json().get("name", "")
        if op_name:
            _poll_lro(session, f"https://cloudresourcemanager.googleapis.com/v3/{op_name}")
        print(f"[Step 1] Created new project {mask_identifier(project_id)}")
    else:
        raise GcpPreflightError(
            f"Unexpected HTTP {resp.status_code} inspecting project {mask_identifier(project_id)}."
        )

    if billing_account:
        bill_url = f"https://cloudbilling.googleapis.com/v1/projects/{project_id}/billingInfo"
        cur_bill = session.get(bill_url, timeout=20)
        if cur_bill.status_code == 200 and cur_bill.json().get("billingEnabled"):
            print(f"[Step 1] Billing already active on {mask_identifier(project_id)}")
        else:
            put_resp = session.put(
                bill_url,
                json={"billingAccountName": billing_account},
                timeout=30,
            )
            if put_resp.status_code >= 400:
                raise GcpPreflightError(
                    f"Failed linking billing to {mask_identifier(project_id)} "
                    f"(HTTP {put_resp.status_code}): {put_resp.text[:300]}"
                )
            print(f"[Step 1] Linked active billing account to {mask_identifier(project_id)}")


def _batch_enable_apis_and_select_gpu_region(
    session: Any,
    project_id: str,
    primary_region: str,
) -> str:
    """Batch-enable all 16 workshop APIs and discover the best regional L4 GPU location."""
    su_resp = session.post(
        f"https://serviceusage.googleapis.com/v1/projects/{project_id}/services/serviceusage.googleapis.com:enable",
        json={},
        timeout=30,
    )
    if su_resp.status_code == 200 and su_resp.json().get("name") and not su_resp.json().get("done"):
        op_name = su_resp.json()["name"]
        if op_name != "operations/noop.DONE_OPERATION":
            _poll_lro(session, f"https://serviceusage.googleapis.com/v1/{op_name}")

    batch_resp = session.post(
        f"https://serviceusage.googleapis.com/v1/projects/{project_id}/services:batchEnable",
        json={"serviceIds": list(WORKSHOP_APIS)},
        timeout=60,
    )
    if batch_resp.status_code >= 400:
        raise RuntimeError(
            f"batchEnable APIs failed (HTTP {batch_resp.status_code}): {batch_resp.text[:300]}"
        )
    op_name = batch_resp.json().get("name", "")
    if op_name and op_name != "operations/noop.DONE_OPERATION" and not batch_resp.json().get("done"):
        _poll_lro(session, f"https://serviceusage.googleapis.com/v1/{op_name}", timeout_seconds=420)
    print(f"[Step 2] Enabled all {len(WORKSHOP_APIS)} workshop APIs on {mask_identifier(project_id)}")

    ordered_candidates = [primary_region] + [
        r for r in GPU_CANDIDATE_REGIONS if r != primary_region
    ]
    for region in ordered_candidates:
        r_resp = session.get(
            f"https://compute.googleapis.com/compute/v1/projects/{project_id}/regions/{region}",
            timeout=20,
        )
        if r_resp.status_code != 200:
            continue
        for quota in r_resp.json().get("quotas", []):
            if quota.get("metric") == "NVIDIA_L4_GPUS":
                available = float(quota.get("limit", 0.0)) - float(quota.get("usage", 0.0))
                if available >= 2.0:
                    print(f"[Step 2] Selected GPU region {region} (NVIDIA_L4_GPUS available >= 2)")
                    return region
    return primary_region


def _ensure_vpc_subnets_firewall_and_nat(
    session: Any,
    project_id: str,
    *,
    vpc_name: str,
    primary_region: str,
    gpu_region: str,
) -> None:
    """Idempotently provision custom VPC, PGA subnet(s), internal shuffle firewall, and Cloud NAT."""
    base = f"https://compute.googleapis.com/compute/v1/projects/{project_id}"
    net_url = f"{base}/global/networks/{vpc_name}"
    net_resp = session.get(net_url, timeout=20)
    if net_resp.status_code == 404:
        ins = session.post(
            f"{base}/global/networks",
            json={
                "name": vpc_name,
                "autoCreateSubnetworks": False,
                "routingConfig": {"routingMode": "REGIONAL"},
            },
            timeout=30,
        )
        if ins.status_code >= 400:
            raise RuntimeError(f"VPC creation failed: {ins.text[:300]}")
        _poll_compute_op(session, ins.json()["selfLink"])
        net_self_link = session.get(net_url, timeout=20).json()["selfLink"]
    elif net_resp.status_code == 200:
        net_self_link = net_resp.json()["selfLink"]
    else:
        raise RuntimeError(f"Unexpected VPC GET ({net_resp.status_code}): {net_resp.text[:240]}")

    region_cidrs = [(primary_region, f"spark-ml-{primary_region}", "10.24.0.0/20")]
    if gpu_region != primary_region:
        region_cidrs.append((gpu_region, f"spark-ml-{gpu_region}", "10.25.0.0/20"))

    for reg, sub_name, cidr in region_cidrs:
        sub_url = f"{base}/regions/{reg}/subnetworks/{sub_name}"
        sub_resp = session.get(sub_url, timeout=20)
        if sub_resp.status_code == 404:
            op = session.post(
                f"{base}/regions/{reg}/subnetworks",
                json={
                    "name": sub_name,
                    "network": net_self_link,
                    "ipCidrRange": cidr,
                    "privateIpGoogleAccess": True,
                },
                timeout=30,
            )
            if op.status_code >= 400:
                raise RuntimeError(f"Subnet creation failed in {reg}: {op.text[:300]}")
            _poll_compute_op(session, op.json()["selfLink"])
        elif sub_resp.status_code == 200 and not sub_resp.json().get("privateIpGoogleAccess"):
            op = session.post(
                f"{sub_url}/setPrivateIpGoogleAccess",
                json={"privateIpGoogleAccess": True},
                timeout=30,
            )
            if op.status_code < 400:
                _poll_compute_op(session, op.json()["selfLink"])

        router_name = f"{vpc_name}-router-{reg}"
        router_url = f"{base}/regions/{reg}/routers/{router_name}"
        r_resp = session.get(router_url, timeout=20)
        nat_cfg = {
            "name": f"{vpc_name}-nat-{reg}",
            "natIpAllocateOption": "AUTO_ONLY",
            "sourceSubnetworkIpRangesToNat": "ALL_SUBNETWORKS_ALL_IP_RANGES",
        }
        if r_resp.status_code == 404:
            op = session.post(
                f"{base}/regions/{reg}/routers",
                json={"name": router_name, "network": net_self_link, "nats": [nat_cfg]},
                timeout=30,
            )
            if op.status_code >= 400:
                raise RuntimeError(f"Cloud Router/NAT creation failed in {reg}: {op.text[:300]}")
            _poll_compute_op(session, op.json()["selfLink"])

    fw_name = f"{vpc_name}-allow-internal-shuffle"
    fw_resp = session.get(f"{base}/global/firewalls/{fw_name}", timeout=20)
    if fw_resp.status_code == 404:
        op = session.post(
            f"{base}/global/firewalls",
            json={
                "name": fw_name,
                "network": net_self_link,
                "direction": "INGRESS",
                "priority": 1000,
                "sourceRanges": [c for _, _, c in region_cidrs],
                "allowed": [
                    {"IPProtocol": "tcp", "ports": ["0-65535"]},
                    {"IPProtocol": "udp", "ports": ["0-65535"]},
                    {"IPProtocol": "icmp"},
                ],
            },
            timeout=30,
        )
        if op.status_code >= 400:
            raise RuntimeError(f"Firewall creation failed: {op.text[:300]}")
        _poll_compute_op(session, op.json()["selfLink"])
    print(f"[Step 3] Verified VPC {vpc_name}, PGA subnet(s), shuffle firewall, and Cloud NAT")


def _ensure_buckets_biglake_bq_and_iam(
    session: Any,
    cfg: LabConfig,
    *,
    active_account: str,
    create_service_account: bool,
) -> str | None:
    """Provision GCS buckets, BigLake Iceberg catalog, BQ dataset/Spark connection, and IAM."""
    from google.api_core.exceptions import Conflict, NotFound
    from google.cloud import bigquery, storage

    storage_client = storage.Client(project=cfg.project_id)
    for bkt_name in (cfg.gcs_staging_bucket, cfg.gcs_lakehouse_bucket):
        bkt = storage_client.bucket(bkt_name)
        if not bkt.exists():
            bkt.iam_configuration.uniform_bucket_level_access_enabled = True
            bkt.iam_configuration.public_access_prevention = "enforced"
            storage_client.create_bucket(bkt, location=cfg.location)

    # Provision BigLake GCS-bucket-backed Iceberg REST Catalog
    cat_headers = {"x-goog-user-project": cfg.project_id}
    cat_base = (
        f"https://biglake.googleapis.com/iceberg/v1/restcatalog/extensions"
        f"/projects/{cfg.project_id}/catalogs"
    )
    cat_get = session.get(f"{cat_base}/{cfg.gcs_lakehouse_bucket}", headers=cat_headers, timeout=20)
    if cat_get.status_code == 404:
        for payload in (
            {
                "catalog-type": "gcs-bucket",
                "credential-mode": "credential-mode-vended-credentials",
            },
            {
                "catalog_type": "CATALOG_TYPE_GCS_BUCKET",
                "credential_mode": "CREDENTIAL_MODE_VENDED_CREDENTIALS",
            },
        ):
            cat_post = session.post(
                cat_base,
                params={"iceberg-catalog-id": cfg.gcs_lakehouse_bucket},
                headers=cat_headers,
                json=payload,
                timeout=30,
            )
            if cat_post.status_code in {200, 201, 409}:
                break

    # Provision BigQuery dataset (`US`) and Spark Stored Procedure Connection
    bq_client = bigquery.Client(project=cfg.project_id)
    ds_ref = bigquery.Dataset(f"{cfg.project_id}.{cfg.bq_dataset}")
    ds_ref.location = cfg.bq_location
    try:
        bq_client.get_dataset(ds_ref)
    except NotFound:
        try:
            bq_client.create_dataset(ds_ref, exists_ok=True)
        except Conflict:
            pass

    conn_parent = f"projects/{cfg.project_id}/locations/{cfg.bq_location}"
    conn_url = f"https://bigqueryconnection.googleapis.com/v1/{conn_parent}/connections/{cfg.bq_spark_connection}"
    conn_resp = session.get(conn_url, headers=cat_headers, timeout=20)
    if conn_resp.status_code == 404:
        conn_resp = session.post(
            f"https://bigqueryconnection.googleapis.com/v1/{conn_parent}/connections",
            params={"connectionId": cfg.bq_spark_connection},
            headers=cat_headers,
            json={"friendlyName": "Spark Lakehouse Connection", "spark": {}},
            timeout=30,
        )
    bq_conn_sa = ""
    if conn_resp.status_code in {200, 201}:
        bq_conn_sa = conn_resp.json().get("spark", {}).get("serviceAccountId", "")

    workload_sa_email: str | None = cfg.spark_service_account
    if create_service_account:
        sa_id = "spark-workload-sa"
        sa_email = f"{sa_id}@{cfg.project_id}.iam.gserviceaccount.com"
        sa_get = session.get(
            f"https://iam.googleapis.com/v1/projects/{cfg.project_id}/serviceAccounts/{sa_email}",
            timeout=20,
        )
        if sa_get.status_code == 404:
            session.post(
                f"https://iam.googleapis.com/v1/projects/{cfg.project_id}/serviceAccounts",
                json={
                    "accountId": sa_id,
                    "serviceAccount": {"displayName": "Apache Spark ML Workload SA"},
                },
                timeout=30,
            )
        workload_sa_email = sa_email

    # Bind required IAM roles idempotently via Resource Manager v3 getIamPolicy / setIamPolicy
    proj_meta = session.get(
        f"https://cloudresourcemanager.googleapis.com/v3/projects/{cfg.project_id}",
        timeout=20,
    )
    proj_number = ""
    if proj_meta.status_code == 200:
        proj_number = proj_meta.json().get("name", "").removeprefix("projects/")

    desired_bindings: list[tuple[str, str]] = []
    if active_account:
        member_prefix = (
            "serviceAccount"
            if active_account.endswith(".gserviceaccount.com")
            else "user"
        )
        principal = f"{member_prefix}:{active_account}"
        for role in (
            "roles/mcp.toolUser",
            "roles/biglake.admin",
            "roles/dataproc.editor",
            "roles/bigquery.admin",
            "roles/storage.objectAdmin",
            "roles/aiplatform.user",
            "roles/dlp.user",
            "roles/modelarmor.admin",
        ):
            desired_bindings.append((role, principal))

    if proj_number:
        compute_sa = f"serviceAccount:{proj_number}-compute@developer.gserviceaccount.com"
        for role in (
            "roles/dataproc.worker",
            "roles/biglake.admin",
            "roles/bigquery.jobUser",
            "roles/bigquery.dataEditor",
            "roles/storage.objectAdmin",
            "roles/aiplatform.user",
            "roles/dlp.user",
            "roles/modelarmor.user",
        ):
            desired_bindings.append((role, compute_sa))

    if bq_conn_sa:
        conn_member = f"serviceAccount:{bq_conn_sa}"
        for role in ("roles/biglake.admin", "roles/storage.objectAdmin", "roles/bigquery.dataEditor"):
            desired_bindings.append((role, conn_member))

    if workload_sa_email:
        w_member = f"serviceAccount:{workload_sa_email}"
        for role in (
            "roles/dataproc.worker",
            "roles/biglake.admin",
            "roles/bigquery.jobUser",
            "roles/bigquery.dataEditor",
            "roles/bigquery.connectionUser",
            "roles/storage.objectAdmin",
            "roles/aiplatform.user",
            "roles/dlp.user",
            "roles/modelarmor.user",
            "roles/mcp.toolUser",
        ):
            desired_bindings.append((role, w_member))

    if desired_bindings:
        iam_get = session.post(
            f"https://cloudresourcemanager.googleapis.com/v3/projects/{cfg.project_id}:getIamPolicy",
            json={},
            timeout=20,
        )
        if iam_get.status_code == 200:
            policy = iam_get.json()
            bindings: list[dict[str, Any]] = policy.setdefault("bindings", [])
            by_role = {b["role"]: set(b.get("members", [])) for b in bindings if "role" in b}
            changed = False
            for role, member in desired_bindings:
                if member not in by_role.setdefault(role, set()):
                    by_role[role].add(member)
                    changed = True
            if changed:
                policy["bindings"] = [
                    {"role": r, "members": sorted(m)} for r, m in sorted(by_role.items()) if m
                ]
                session.post(
                    f"https://cloudresourcemanager.googleapis.com/v3/projects/{cfg.project_id}:setIamPolicy",
                    json={"policy": policy},
                    timeout=30,
                )

    print(
        f"[Step 3] Provisioned buckets, BigLake catalog, BigQuery dataset '{cfg.bq_dataset}', "
        f"Spark connection '{cfg.bq_spark_connection}', and IAM on {cfg.masked_project_id}"
    )
    return workload_sa_email


def _write_local_dotenv(cfg: LabConfig) -> Path:
    """Write gitignored `workshops/apache-spark-ml/.env` (or `DOTENV_PATH`) with resolved config."""
    dotenv_override = os.environ.get("DOTENV_PATH", "").strip()
    env_path = Path(dotenv_override).expanduser() if dotenv_override else (WORKSHOP_DIR / ".env")
    env_path.parent.mkdir(parents=True, exist_ok=True)
    content = (
        "# Auto-generated local configuration (gitignored — NEVER commit)\n"
        f"GOOGLE_CLOUD_PROJECT={cfg.project_id}\n"
        f"GOOGLE_CLOUD_LOCATION={cfg.location}\n"
        f"GOOGLE_CLOUD_GPU_LOCATION={cfg.gpu_location}\n"
        f"BQ_LOCATION={cfg.bq_location}\n"
        f"SPARK_VPC={cfg.vpc_name}\n"
        f"SPARK_SUBNET={cfg.spark_subnet}\n"
        f"GCS_STAGING_BUCKET={cfg.gcs_staging_bucket}\n"
        f"GCS_LAKEHOUSE_BUCKET={cfg.gcs_lakehouse_bucket}\n"
        f"BQ_DATASET={cfg.bq_dataset}\n"
        f"BIGLAKE_CATALOG={cfg.biglake_catalog}\n"
        f"BQ_SPARK_CONNECTION={cfg.bq_spark_connection}\n"
        f"SPARK_SERVICE_ACCOUNT={cfg.spark_service_account or ''}\n"
        f"VENV_ARCHIVE_GCS_URI={cfg.venv_archive_gcs_uri or ''}\n"
        "GOOGLE_GENAI_USE_VERTEXAI=TRUE\n"
        f"GEMINI_MODEL={cfg.gemini_model}\n"
        f"GEMINI_LITE_MODEL={cfg.gemini_lite_model}\n"
        f"GEMINI_PRO_MODEL={cfg.gemini_pro_model}\n"
        f"EMBEDDING_MODEL={cfg.embedding_model}\n"
    )
    env_path.write_text(content, encoding="utf-8")
    return env_path


def _make_sample_png_bytes(r: int, g: int, b: int, size: int = 32) -> bytes:
    """Generate a valid synthetic RGB PNG image in stdlib for GCS multimodal assets."""
    raw_rows = b"".join(b"\x00" + bytes([r, g, b]) * size for _ in range(size))

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)

    ihdr = struct.pack("!IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw_rows))
        + _chunk(b"IEND", b"")
    )


def _seed_multimodal_gcs_assets(cfg: LabConfig) -> None:
    """Upload sample retail product PNGs and unstructured JSONL tickets to lakehouse GCS."""
    from google.cloud import storage

    client = storage.Client(project=cfg.project_id)
    bucket = client.bucket(cfg.gcs_lakehouse_bucket)
    palette = [
        ("sku_001.png", 36, 113, 163),
        ("sku_002.png", 40, 180, 99),
        ("sku_003.png", 211, 84, 0),
        ("sku_004.png", 125, 60, 152),
    ]
    for name, r, g, b in palette:
        blob = bucket.blob(f"multimodal/images/{name}")
        blob.upload_from_string(_make_sample_png_bytes(r, g, b), content_type="image/png")

    tickets = [
        {
            "ticket_id": f"tkt-{idx:04d}",
            "sku_id": f"sku_{(idx % 4) + 1:03d}",
            "channel": "mobile" if idx % 2 == 0 else "web",
            "payload": {
                "severity": "high" if idx % 5 == 0 else "normal",
                "summary": f"Order latency inquiry #{idx} for regional fulfillment warehouse.",
                "image_uri": f"gs://{cfg.gcs_lakehouse_bucket}/multimodal/images/sku_{(idx % 4) + 1:03d}.png",
            },
        }
        for idx in range(1, 41)
    ]
    jsonl_body = "\n".join(json.dumps(row) for row in tickets) + "\n"
    bucket.blob("multimodal/support_tickets.jsonl").upload_from_string(
        jsonl_body, content_type="application/jsonl"
    )
    record_resource(
        kind="gcs_prefix",
        resource_id=f"gs://{cfg.gcs_lakehouse_bucket}/multimodal/",
        owner_tag="bootstrap",
        metadata={"project_id": cfg.project_id},
    )


def _seed_lakehouse_tables_via_spark(session: Any, cfg: LabConfig) -> None:
    """Verify public Iceberg catalogs and seed multi-snapshot writable `project_lakehouse` tables."""
    headers = {
        "x-goog-user-project": cfg.project_id,
        "X-Iceberg-Access-Delegation": "vended-credentials",
    }
    for wh in ("gs://lakehouse-public-data", "gs://biglake-public-nyc-taxi-iceberg"):
        r = session.get(
            "https://biglake.googleapis.com/iceberg/v1/restcatalog/v1/config",
            params={"warehouse": wh},
            headers=headers,
            timeout=20,
        )
        if r.status_code >= 400:
            raise GcpPreflightError(
                f"Public Iceberg REST catalog check failed for {wh} (HTTP {r.status_code}): "
                f"{r.text[:240]}"
            )

    _seed_multimodal_gcs_assets(cfg)

    spark = get_spark_session(
        "bootstrap-lakehouse-medallion",
        session_key="bootstrap-medallion",
        runtime_version="3.0",
        owner_tag="bootstrap_session",
        config=cfg,
    )
    try:
        cat = cfg.biglake_catalog
        for ns in ("bronze", "silver", "gold"):
            spark.sql(f"CREATE NAMESPACE IF NOT EXISTS `{cat}`.{ns}")

        # 1. Multi-snapshot Iceberg v2 table from public_lakehouse.ml_datasets.penguins
        penguins_df = spark.read.format("iceberg").load("`public_lakehouse`.ml_datasets.penguins")
        (
            penguins_df.limit(200)
            .writeTo(f"`{cat}`.silver.penguins_curated")
            .using("iceberg")
            .tableProperty("format-version", "2")
            .createOrReplace()
        )
        (
            penguins_df.filter("body_mass_g IS NOT NULL")
            .limit(120)
            .writeTo(f"`{cat}`.silver.penguins_curated")
            .using("iceberg")
            .append()
        )
        record_resource(
            kind="lakehouse_table",
            resource_id=f"{cat}.silver.penguins_curated",
            owner_tag="bootstrap",
            metadata={"project_id": cfg.project_id, "format": "iceberg-v2"},
        )

        # 2. Multi-snapshot Bikeshare & NYC Taxi Iceberg tables
        bike_df = (
            spark.read.format("iceberg")
            .load("`public_lakehouse`.austin_bikeshare.bikeshare_trips")
            .limit(25000)
        )
        (
            bike_df.writeTo(f"`{cat}`.silver.bikeshare_trips")
            .using("iceberg")
            .tableProperty("format-version", "2")
            .createOrReplace()
        )
        bike_df.limit(1000).writeTo(f"`{cat}`.silver.bikeshare_trips").using("iceberg").append()
        record_resource(
            kind="lakehouse_table",
            resource_id=f"{cat}.silver.bikeshare_trips",
            owner_tag="bootstrap",
            metadata={"project_id": cfg.project_id, "format": "iceberg-v2"},
        )

        taxi_df = (
            spark.read.format("iceberg")
            .load("`nyc_taxi_iceberg`.public_data.nyc_taxicab")
            .limit(50000)
        )
        (
            taxi_df.writeTo(f"`{cat}`.silver.nyc_taxi_sample")
            .using("iceberg")
            .tableProperty("format-version", "2")
            .createOrReplace()
        )
        record_resource(
            kind="lakehouse_table",
            resource_id=f"{cat}.silver.nyc_taxi_sample",
            owner_tag="bootstrap",
            metadata={"project_id": cfg.project_id, "format": "iceberg-v2"},
        )

        # 3. Seed e-commerce, fraud, and census tables from bigquery-public-data
        bq_seeds = (
            (
                "bigquery-public-data.thelook_ecommerce.order_items",
                "ecommerce_orders",
                50000,
            ),
            (
                "bigquery-public-data.ml_datasets.ulb_fraud_detection",
                "fraud_transactions",
                50000,
            ),
            (
                "bigquery-public-data.ml_datasets.census_adult_income",
                "census_income",
                32561,
            ),
        )
        for src_table, dest_name, row_cap in bq_seeds:
            bdf = (
                spark.read.format("bigquery")
                .option("table", src_table)
                .load()
                .limit(row_cap)
            )
            (
                bdf.writeTo(f"`{cat}`.silver.{dest_name}")
                .using("iceberg")
                .tableProperty("format-version", "2")
                .createOrReplace()
            )
            record_resource(
                kind="lakehouse_table",
                resource_id=f"{cat}.silver.{dest_name}",
                owner_tag="bootstrap",
                metadata={"project_id": cfg.project_id, "source": src_table},
            )

        # 4. Gold aggregated feature snapshot (Iceberg v3 with v2 fallback) + Delta CDF + BigQuery
        orders_df = spark.read.format("iceberg").load(f"`{cat}`.silver.ecommerce_orders")
        gold_df = (
            orders_df.groupBy("user_id", "status")
            .count()
            .withColumnRenamed("count", "order_item_count")
        )
        try:
            (
                gold_df.writeTo(f"`{cat}`.gold.customer_order_features")
                .using("iceberg")
                .tableProperty("format-version", "3")
                .createOrReplace()
            )
            gold_fmt = "iceberg-v3"
        except Exception:
            (
                gold_df.writeTo(f"`{cat}`.gold.customer_order_features")
                .using("iceberg")
                .tableProperty("format-version", "2")
                .createOrReplace()
            )
            gold_fmt = "iceberg-v2"
        record_resource(
            kind="lakehouse_table",
            resource_id=f"{cat}.gold.customer_order_features",
            owner_tag="bootstrap",
            metadata={"project_id": cfg.project_id, "format": gold_fmt},
        )

        delta_path = f"gs://{cfg.gcs_lakehouse_bucket}/delta/customer_order_features_cdf"
        try:
            (
                gold_df.limit(5000)
                .write.format("delta")
                .mode("overwrite")
                .option("overwriteSchema", "true")
                .option("delta.enableChangeDataFeed", "true")
                .option("delta.columnMapping.mode", "name")
                .option("delta.universalFormat.enabledFormats", "iceberg")
                .save(delta_path)
            )
            record_resource(
                kind="gcs_prefix",
                resource_id=delta_path,
                owner_tag="bootstrap",
                metadata={"project_id": cfg.project_id, "format": "delta-uniform-cdf"},
            )
        except Exception as delta_exc:
            print(f"[Step 4] Note: Delta UniForm seed skipped on default runtime ({delta_exc})")

        (
            gold_df.write.format("bigquery")
            .option("table", f"{cfg.project_id}.{cfg.bq_dataset}.customer_order_features")
            .option("temporaryGcsBucket", cfg.gcs_staging_bucket)
            .option("writeMethod", "direct")
            .mode("overwrite")
            .save()
        )
        record_resource(
            kind="bq_table",
            resource_id=f"{cfg.project_id}.{cfg.bq_dataset}.customer_order_features",
            owner_tag="bootstrap",
            metadata={"project_id": cfg.project_id},
        )
        print(f"[Step 4] Seeded multi-snapshot Iceberg & BigQuery tables in {cfg.masked_project_id}")
    finally:
        with suppress(Exception):
            spark.stop()
        teardown_owner("bootstrap_session", config=cfg)


def execute_and_sanitize_nb00(cfg: LabConfig) -> Path:
    """Execute `00_setup_and_cloud_lakehouse_compass.ipynb` live via `nbclient` and sanitize outputs."""
    import nbclient
    import nbformat

    nb_path = WORKSHOP_DIR / "00_setup_and_cloud_lakehouse_compass.ipynb"
    if not nb_path.is_file():
        raise FileNotFoundError(f"Setup notebook not found: {nb_path}")

    nb = nbformat.read(nb_path, as_version=4)
    client = nbclient.NotebookClient(
        nb,
        timeout=900,
        kernel_name="python3",
        resources={"metadata": {"path": str(WORKSHOP_DIR)}},
    )
    try:
        client.execute()
    finally:
        teardown_owner("00_setup", config=cfg)

    nbformat.write(nb, nb_path)
    sanitize_notebook_file(nb_path, project_id=cfg.project_id)
    print(f"[Step 5] Executed and sanitized {nb_path.name} on {cfg.masked_project_id}")
    return nb_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Provision GCP Lakehouse infrastructure and seed multi-snapshot tables."
    )
    parser.add_argument(
        "--project-id",
        type=str,
        default="",
        help="Target GCP project ID (defaults to GOOGLE_CLOUD_PROJECT / .env; uses my-project-id in --dry-run).",
    )
    parser.add_argument(
        "--provision-project",
        action="store_true",
        help="Run Step 0-3 sibling discovery, project/billing setup, APIs, VPC/PGA/NAT, and IAM.",
    )
    parser.add_argument(
        "--create-service-account",
        action="store_true",
        help="Opt-in creation of spark-workload-sa (default: use active ADC principal).",
    )
    parser.add_argument(
        "--skip-seed",
        action="store_true",
        help="Skip Managed Spark multi-snapshot table seeding.",
    )
    parser.add_argument(
        "--build-venv",
        action="store_true",
        help="Build and upload the Python 3.12 venv-pack archive to GCS staging.",
    )
    parser.add_argument(
        "--execute-nb00",
        action="store_true",
        help="Execute 00_setup_and_cloud_lakehouse_compass.ipynb live and sanitize cell outputs.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate configuration and print planned actions without cloud mutations.",
    )
    args = parser.parse_args(argv)

    dotenv_override = os.environ.get("DOTENV_PATH", "").strip()
    env_path = Path(dotenv_override) if dotenv_override else None
    base_cfg = LabConfig.from_env(env_path=env_path)
    target_project = args.project_id.strip() or (
        base_cfg.project_id if base_cfg.is_valid_project else ""
    )

    if args.dry_run:
        preview_proj = target_project or DEFAULT_PLACEHOLDER_PROJECT
        print(
            f"[DRY-RUN] bootstrap_lakehouse target={mask_identifier(preview_proj)} "
            f"provision_project={args.provision_project} "
            f"create_sa={args.create_service_account} "
            f"build_venv={args.build_venv} execute_nb00={args.execute_nb00}"
        )
        return 0

    if is_placeholder_project(target_project) or not LabConfig(project_id=target_project).is_valid_project:
        print(
            "ERROR: Missing or placeholder GCP project ID. Pass --project-id <project-id> "
            "or set GOOGLE_CLOUD_PROJECT in workshops/apache-spark-ml/.env.",
            file=sys.stderr,
        )
        return 1

    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    sibling_proj, active_account = _read_gcloud_default_config()
    creds, adc_proj = google.auth.default(scopes=[CLOUD_PLATFORM_SCOPE])
    auth_session = AuthorizedSession(creds)

    effective_sibling = sibling_proj or (adc_proj or "")
    gpu_region = base_cfg.gpu_location
    workload_sa: str | None = base_cfg.spark_service_account

    if args.provision_project:
        parent, billing_acct = _discover_sibling_parent_and_billing(
            auth_session, effective_sibling
        )
        _ensure_project_and_billing(
            auth_session,
            target_project,
            parent=parent,
            billing_account=billing_acct,
        )
        gpu_region = _batch_enable_apis_and_select_gpu_region(
            auth_session,
            target_project,
            base_cfg.location,
        )
        _ensure_vpc_subnets_firewall_and_nat(
            auth_session,
            target_project,
            vpc_name=base_cfg.vpc_name,
            primary_region=base_cfg.location,
            gpu_region=gpu_region,
        )

    cfg = LabConfig(
        project_id=target_project,
        location=base_cfg.location,
        gpu_location=gpu_region,
        bq_location=base_cfg.bq_location,
        vpc_name=base_cfg.vpc_name,
        spark_subnet=f"spark-ml-{base_cfg.location}",
        gpu_subnet=f"spark-ml-{gpu_region}",
        gcs_staging_bucket=f"{target_project}-spark-staging",
        gcs_lakehouse_bucket=f"{target_project}-lakehouse",
        bq_dataset=base_cfg.bq_dataset,
        biglake_catalog=base_cfg.biglake_catalog,
        bq_spark_connection=base_cfg.bq_spark_connection,
        spark_service_account=workload_sa,
        venv_archive_gcs_uri=base_cfg.venv_archive_gcs_uri,
    )

    if args.provision_project:
        workload_sa = _ensure_buckets_biglake_bq_and_iam(
            auth_session,
            cfg,
            active_account=active_account,
            create_service_account=args.create_service_account,
        )
        cfg = replace(cfg, spark_service_account=workload_sa)
        _write_local_dotenv(cfg)
    else:
        cfg = verify_gcp_preflight(
            env_path=env_path,
            environ={**os.environ, "GOOGLE_CLOUD_PROJECT": target_project},
            check_live_apis=True,
        )

    if not args.skip_seed:
        _seed_lakehouse_tables_via_spark(auth_session, cfg)

    if args.build_venv:
        venv_uri = build_and_upload_venv_archive(cfg, update_dotenv=True)
        cfg = replace(cfg, venv_archive_gcs_uri=venv_uri)

    if args.execute_nb00:
        execute_and_sanitize_nb00(cfg)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
