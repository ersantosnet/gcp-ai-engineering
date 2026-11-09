"""Serverless Spark Batch & Auto-Expiring GCE L4 GPU Cluster Helpers (`3.0-ml-ubuntu24`)."""

from __future__ import annotations

import re
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from spark_ml_lab.config import LabConfig
from spark_ml_lab.ledger import mark_resource_status, record_resource
from spark_ml_lab.preflight import GcpPreflightError, verify_gcp_preflight
from spark_ml_lab.sessions import (
    build_spark_properties,
    is_forbidden_spark_remote,
    validate_venv_archive_uri,
)

BATCH_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,61}[a-z0-9]$")
DWS_ALLOCATION_TIMEOUT_RE = re.compile(r"^[0-9]+s$")
MIN_DWS_ALLOCATION_SECONDS = 60
MAX_DWS_ALLOCATION_SECONDS = 7200
MIN_BATCH_TTL_SECONDS = 60
MAX_BATCH_TTL_SECONDS = 14400
MIN_CLUSTER_IDLE_SECONDS = 60
MAX_CLUSTER_IDLE_SECONDS = 1800
DEFAULT_GCE_GPU_IMAGE = "3.0-ml-ubuntu24"
DEFAULT_GCE_GPU_MACHINE = "g2-standard-8"

_DWS_TIMEOUT_KEYS: frozenset[str] = frozenset({
    "spark.dataproc.driver.provisioning.allocationTimeout",
    "spark.dataproc.executor.provisioning.allocationTimeout",
    "dataproc.dws.allocationTimeout",
})
_DWS_TIMEOUT_CANONICAL: dict[str, str] = {k.lower(): k for k in _DWS_TIMEOUT_KEYS}

__all__ = [
    "BATCH_ID_RE",
    "DEFAULT_GCE_GPU_IMAGE",
    "DEFAULT_GCE_GPU_MACHINE",
    "DWS_ALLOCATION_TIMEOUT_RE",
    "MAX_BATCH_TTL_SECONDS",
    "MAX_CLUSTER_IDLE_SECONDS",
    "MAX_DWS_ALLOCATION_SECONDS",
    "MIN_BATCH_TTL_SECONDS",
    "MIN_CLUSTER_IDLE_SECONDS",
    "MIN_DWS_ALLOCATION_SECONDS",
    "build_gce_gpu_cluster_spec",
    "build_serverless_batch_spec",
    "delete_gce_gpu_cluster",
    "ensure_gce_gpu_cluster",
    "sanitize_batch_id",
    "submit_serverless_batch",
    "validate_allocation_timeout",
    "validate_batch_id",
    "validate_venv_archive_uri",
]


def validate_batch_id(batch_id: str) -> str:
    """Validate that `batch_id` obeys Dataproc Serverless hyphenated naming rules."""
    candidate = batch_id.strip()
    if "_" in candidate or not BATCH_ID_RE.match(candidate):
        raise ValueError(
            f"Invalid Dataproc Serverless batch_id={batch_id!r}. Must match "
            "`^[a-z0-9][a-z0-9-]{2,61}[a-z0-9]$` (lowercase letters, digits, hyphens only; "
            "no underscores)."
        )
    return candidate


def validate_allocation_timeout(dws_allocation_timeout: str) -> str:
    """Validate DWS Flex Start `allocationTimeout` (`^[0-9]+s$` within `60s..7200s`)."""
    candidate = str(dws_allocation_timeout).strip()
    if not DWS_ALLOCATION_TIMEOUT_RE.match(candidate):
        raise ValueError(
            f"Invalid DWS allocationTimeout={dws_allocation_timeout!r}. Must match "
            "`^[0-9]+s$` (for example, '1800s')."
        )
    seconds = int(candidate[:-1])
    if not (MIN_DWS_ALLOCATION_SECONDS <= seconds <= MAX_DWS_ALLOCATION_SECONDS):
        raise ValueError(
            f"Invalid DWS allocationTimeout={dws_allocation_timeout!r}. Expected between "
            f"{MIN_DWS_ALLOCATION_SECONDS}s and {MAX_DWS_ALLOCATION_SECONDS}s."
        )
    return candidate


def sanitize_batch_id(prefix: str) -> str:
    """Build a compliant hyphenated Dataproc `batch_id` with an 8-char random suffix."""
    cleaned = re.sub(r"[^a-z0-9-]+", "-", prefix.lower()).strip("-")
    if not cleaned:
        cleaned = "spark-ml-batch"
    cleaned = cleaned[:50].rstrip("-")
    candidate = f"{cleaned}-{uuid.uuid4().hex[:8]}"
    return validate_batch_id(candidate)


def build_serverless_batch_spec(
    main_python_file_uri: str,
    batch_id: str,
    config: LabConfig,
    *,
    args: Sequence[str] = (),
    py_file_uris: Sequence[str] = (),
    jar_file_uris: Sequence[str] = (),
    runtime_version: str | None = None,
    enable_lightning_nqe: bool = False,
    enable_l4_gpu: bool = False,
    disable_dynamic_allocation: bool = False,
    enable_dws_flex_start: bool = False,
    dws_allocation_timeout: str = "1800s",
    venv_archive_gcs_uri: str | None = None,
    extra_properties: Mapping[str, str] | None = None,
    ttl_seconds: int = 3600,
) -> dict[str, Any]:
    """Construct a pure Dataproc Serverless `Batch` specification dictionary."""
    validated_id = validate_batch_id(batch_id)
    if not main_python_file_uri.strip():
        raise ValueError("`main_python_file_uri` must be non-empty.")

    ttl_int = int(ttl_seconds)
    if not (MIN_BATCH_TTL_SECONDS <= ttl_int <= MAX_BATCH_TTL_SECONDS):
        raise ValueError(
            f"Invalid Serverless Batch ttl_seconds={ttl_seconds!r}; "
            f"expected between {MIN_BATCH_TTL_SECONDS} and {MAX_BATCH_TTL_SECONDS}."
        )

    validated_dws_timeout = validate_allocation_timeout(dws_allocation_timeout)
    merged_extra: dict[str, str] = {}
    has_explicit_py = False
    for raw_k, raw_v in (extra_properties or {}).items():
        clean_k = str(raw_k).strip()
        clean_v = str(raw_v).strip()
        clean_k_bare = clean_k.lower()
        if ":" in clean_k_bare:
            tail = clean_k_bare.rsplit(":", 1)[-1].strip()
            if tail.startswith(("spark.", "dataproc.")):
                clean_k_bare = tail
                clean_k = clean_k.rsplit(":", 1)[-1].strip()
        if clean_k_bare == "spark.pyspark.python":
            has_explicit_py = True
        if clean_k_bare in _DWS_TIMEOUT_CANONICAL:
            clean_k = _DWS_TIMEOUT_CANONICAL[clean_k_bare]
            clean_v = validate_allocation_timeout(clean_v)
        merged_extra[clean_k] = clean_v

    raw_explicit_archive = (venv_archive_gcs_uri or "").strip()
    archive_uri = raw_explicit_archive or (config.venv_archive_gcs_uri or "").strip()
    tagged_archive = validate_venv_archive_uri(archive_uri) if archive_uri else ""

    effective_runtime = (
        ("2.3" if enable_lightning_nqe else "3.0")
        if runtime_version is None
        else str(runtime_version).strip()
    )

    props = build_spark_properties(
        config,
        app_name=validated_id,
        runtime_version=effective_runtime,
        enable_lightning_nqe=enable_lightning_nqe,
        enable_l4_gpu=enable_l4_gpu,
        disable_dynamic_allocation=disable_dynamic_allocation or enable_l4_gpu,
        extra_conf=merged_extra,
    )

    archive_uris: list[str] = []
    prop_archive = props.pop("spark.archives", None)
    effective_archive = (
        validate_venv_archive_uri(raw_explicit_archive)
        if raw_explicit_archive
        else (prop_archive or tagged_archive)
    )
    if effective_archive:
        archive_uris.append(effective_archive)
        arch_alias = effective_archive.partition("#")[2].strip() or "environment"
        if not has_explicit_py:
            props["spark.pyspark.python"] = f"./{arch_alias}/bin/python"
        else:
            props.setdefault("spark.pyspark.python", f"./{arch_alias}/bin/python")

    if enable_dws_flex_start or enable_l4_gpu:
        props.setdefault(
            "spark.dataproc.driver.provisioning.allocationTimeout",
            validated_dws_timeout,
        )
        props.setdefault(
            "spark.dataproc.executor.provisioning.allocationTimeout",
            validated_dws_timeout,
        )
        if enable_dws_flex_start:
            props.setdefault("spark.dataproc.executor.provisioning.mode", "queue")

    target_region = config.gpu_location if enable_l4_gpu else config.location
    subnet_uri = config.subnetwork_uri_for_region(target_region)

    exec_cfg: dict[str, Any] = {
        "subnetwork_uri": subnet_uri,
        "staging_bucket": config.gcs_staging_bucket,
        "ttl": f"{ttl_int}s",
    }
    if config.spark_service_account:
        exec_cfg["service_account"] = config.spark_service_account

    pyspark_batch: dict[str, Any] = {
        "main_python_file_uri": main_python_file_uri,
    }
    if args:
        pyspark_batch["args"] = [str(a) for a in args]
    if py_file_uris:
        pyspark_batch["python_file_uris"] = [str(u) for u in py_file_uris]
    if jar_file_uris:
        pyspark_batch["jar_file_uris"] = [str(u) for u in jar_file_uris]
    if archive_uris:
        pyspark_batch["archive_uris"] = archive_uris

    return {
        "batch_id": validated_id,
        "region": target_region,
        "batch": {
            "pyspark_batch": pyspark_batch,
            "runtime_config": {
                "version": effective_runtime,
                "properties": props,
            },
            "environment_config": {
                "execution_config": exec_cfg,
            },
            "labels": {
                "workshop": "apache-spark-ml",
            },
        },
    }


def _upload_script_if_local(local_or_gcs_path: str, batch_id: str, config: LabConfig) -> str:
    if local_or_gcs_path.startswith("gs://"):
        return local_or_gcs_path
    script_path = Path(local_or_gcs_path).expanduser().resolve()
    if not script_path.is_file():
        raise FileNotFoundError(f"Local PySpark script not found: {script_path}")

    from google.cloud import storage

    client = storage.Client(project=config.project_id)
    bucket = client.bucket(config.gcs_staging_bucket)
    blob_name = f"batches/{batch_id}/{script_path.name}"
    blob = bucket.blob(blob_name)
    blob.upload_from_filename(str(script_path))
    return f"gs://{config.gcs_staging_bucket}/{blob_name}"


def submit_serverless_batch(
    main_python_file_uri: str,
    *,
    batch_id: str | None = None,
    args: Sequence[str] = (),
    py_file_uris: Sequence[str] = (),
    jar_file_uris: Sequence[str] = (),
    runtime_version: str | None = None,
    enable_lightning_nqe: bool = False,
    enable_l4_gpu: bool = False,
    disable_dynamic_allocation: bool = False,
    enable_dws_flex_start: bool = False,
    dws_allocation_timeout: str = "1800s",
    venv_archive_gcs_uri: str | None = None,
    extra_properties: Mapping[str, str] | None = None,
    ttl_seconds: int = 3600,
    owner_tag: str = "default",
    wait: bool = True,
    timeout_seconds: int = 1800,
    config: LabConfig | None = None,
    ledger_path: Path | None = None,
) -> Any:
    """Submit a PySpark batch workload to Managed Service for Apache Spark Serverless."""
    cfg = config or verify_gcp_preflight(require_gpu=enable_l4_gpu)
    if not cfg.is_valid_project:
        raise GcpPreflightError(
            "GOOGLE_CLOUD_PROJECT is missing, invalid, or set to a template placeholder "
            f"({cfg.project_id!r}). Configure a valid GCP project ID first."
        )
    effective_batch_id = (
        validate_batch_id(batch_id) if batch_id else sanitize_batch_id("spark-ml")
    )
    resolved_main_uri = _upload_script_if_local(main_python_file_uri, effective_batch_id, cfg)

    spec = build_serverless_batch_spec(
        resolved_main_uri,
        effective_batch_id,
        cfg,
        args=args,
        py_file_uris=py_file_uris,
        jar_file_uris=jar_file_uris,
        runtime_version=runtime_version,
        enable_lightning_nqe=enable_lightning_nqe,
        enable_l4_gpu=enable_l4_gpu,
        disable_dynamic_allocation=disable_dynamic_allocation,
        enable_dws_flex_start=enable_dws_flex_start,
        dws_allocation_timeout=dws_allocation_timeout,
        venv_archive_gcs_uri=venv_archive_gcs_uri,
        extra_properties=extra_properties,
        ttl_seconds=ttl_seconds,
    )
    region = spec["region"]
    parent = f"projects/{cfg.project_id}/locations/{region}"
    resource_name = f"{parent}/batches/{effective_batch_id}"

    from google.cloud import dataproc_v1

    client = dataproc_v1.BatchControllerClient(
        client_options={"api_endpoint": f"{region}-dataproc.googleapis.com:443"}
    )
    operation = client.create_batch(
        request={
            "parent": parent,
            "batch_id": effective_batch_id,
            "batch": spec["batch"],
        }
    )
    record_resource(
        kind="serverless_batch",
        resource_id=resource_name,
        owner_tag=owner_tag,
        metadata={
            "batch_id": effective_batch_id,
            "project_id": cfg.project_id,
            "region": region,
            "runtime_version": spec["batch"]["runtime_config"]["version"],
            "enable_l4_gpu": enable_l4_gpu,
        },
        ledger_path=ledger_path,
    )

    if not wait:
        return operation

    result = operation.result(timeout=timeout_seconds)
    mark_resource_status(
        "serverless_batch",
        resource_name,
        "COMPLETED",
        expected_owner_tag=owner_tag,
        ledger_path=ledger_path,
    )
    return result


def build_gce_gpu_cluster_spec(
    cluster_name: str,
    config: LabConfig,
    *,
    num_workers: int = 2,
    machine_type: str = DEFAULT_GCE_GPU_MACHINE,
    image_version: str = DEFAULT_GCE_GPU_IMAGE,
    max_idle_seconds: int = 1800,
    extra_properties: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build an auto-expiring `3.0-ml-ubuntu24` GCE L4 GPU cluster config (`--no-address`)."""
    clean_name = validate_batch_id(cluster_name)
    clean_image = str(image_version).strip()
    if "-ml-" not in clean_image.lower():
        raise ValueError(
            f"Invalid GCE GPU cluster image_version={image_version!r}; must use an ML GPU image "
            "containing '-ml-' (for example, '3.0-ml-ubuntu24')."
        )
    idle_int = int(max_idle_seconds)
    if not (MIN_CLUSTER_IDLE_SECONDS <= idle_int <= MAX_CLUSTER_IDLE_SECONDS):
        raise ValueError(
            f"Invalid GCE GPU cluster max_idle_seconds={max_idle_seconds!r}; "
            f"expected between {MIN_CLUSTER_IDLE_SECONDS} and {MAX_CLUSTER_IDLE_SECONDS}."
        )

    region = config.gpu_location
    subnet_uri = config.subnetwork_uri_for_region(region)

    software_props: dict[str, str] = {
        "spark:spark.dynamicAllocation.enabled": "false",
        "spark:spark.sql.adaptive.enabled": "true",
        "spark:spark.datasource.bigquery.temporaryGcsBucket": config.gcs_staging_bucket,
    }
    for k, v in (extra_properties or {}).items():
        s_key = str(k).strip()
        s_key_lower = s_key.lower()
        s_key_bare_lower = (
            s_key_lower.rsplit(":", 1)[-1].strip()
            if ":" in s_key_lower
            and s_key_lower.rsplit(":", 1)[-1].strip().startswith(("spark.", "dataproc."))
            else s_key_lower.removeprefix("spark:")
        )
        prefixed = (
            f"spark:{s_key.rsplit(':', 1)[-1].strip()}"
            if s_key_bare_lower.startswith("spark.")
            else (s_key if ":" in s_key else f"spark:{s_key}")
        )
        raw_val = str(v).strip().lower()
        if s_key_lower in {"spark.master", "spark:spark.master"} or prefixed.lower().endswith(
            ":spark.master"
        ):
            raise ValueError(
                "Overriding spark.master on GCE GPU clusters is strictly forbidden."
            )
        if (
            s_key_bare_lower == "spark.remote"
            or s_key_lower.endswith(":spark.remote")
            or prefixed.lower().endswith(":spark.remote")
        ) and is_forbidden_spark_remote(raw_val):
            raise ValueError(
                "Client-side local Spark Connect remote overrides on GCE GPU clusters are strictly forbidden."
            )
        if prefixed.lower() == "spark:spark.dynamicallocation.enabled":
            if raw_val != "false":
                raise ValueError(
                    "spark:spark.dynamicAllocation.enabled must remain 'false' on GCE L4 GPU clusters."
                )
            continue
        software_props[prefixed] = str(v)
    software_props["spark:spark.dynamicAllocation.enabled"] = "false"

    gce_cfg: dict[str, Any] = {
        "subnetwork_uri": subnet_uri,
        "internal_ip_only": True,
        "service_account_scopes": ["https://www.googleapis.com/auth/cloud-platform"],
    }
    if config.spark_service_account:
        gce_cfg["service_account"] = config.spark_service_account

    return {
        "project_id": config.project_id,
        "region": region,
        "cluster_name": clean_name,
        "cluster": {
            "project_id": config.project_id,
            "cluster_name": clean_name,
            "labels": {"workshop": "apache-spark-ml", "gpu_runtime": "l4"},
            "config": {
                "config_bucket": config.gcs_staging_bucket,
                "temp_bucket": config.gcs_staging_bucket,
                "gce_cluster_config": gce_cfg,
                "master_config": {
                    "num_instances": 1,
                    "machine_type_uri": machine_type,
                    "disk_config": {
                        "boot_disk_type": "pd-balanced",
                        "boot_disk_size_gb": 200,
                    },
                },
                "worker_config": {
                    "num_instances": max(2, int(num_workers)),
                    "machine_type_uri": machine_type,
                    "disk_config": {
                        "boot_disk_type": "pd-balanced",
                        "boot_disk_size_gb": 200,
                    },
                },
                "software_config": {
                    "image_version": clean_image,
                    "properties": software_props,
                },
                "lifecycle_config": {
                    "idle_delete_ttl": f"{idle_int}s",
                },
                "endpoint_config": {
                    "enable_http_port_access": True,
                },
            },
        },
    }


def ensure_gce_gpu_cluster(
    cluster_name: str = "spark-ml-l4-gpu",
    *,
    num_workers: int = 2,
    machine_type: str = DEFAULT_GCE_GPU_MACHINE,
    image_version: str = DEFAULT_GCE_GPU_IMAGE,
    max_idle_seconds: int = 1800,
    owner_tag: str = "05_2_deepspeed",
    extra_properties: Mapping[str, str] | None = None,
    timeout_seconds: int = 1200,
    config: LabConfig | None = None,
    ledger_path: Path | None = None,
) -> Any:
    """Idempotently create or reuse an auto-expiring `3.0-ml-ubuntu24` GCE L4 GPU cluster."""
    cfg = config or verify_gcp_preflight(require_gpu=True)
    if not cfg.is_valid_project:
        raise GcpPreflightError(
            "GOOGLE_CLOUD_PROJECT is missing, invalid, or set to a template placeholder "
            f"({cfg.project_id!r}). Configure a valid GCP project ID first."
        )
    spec = build_gce_gpu_cluster_spec(
        cluster_name,
        cfg,
        num_workers=num_workers,
        machine_type=machine_type,
        image_version=image_version,
        max_idle_seconds=max_idle_seconds,
        extra_properties=extra_properties,
    )
    region = spec["region"]
    clean_name = spec["cluster_name"]
    resource_id = f"projects/{cfg.project_id}/regions/{region}/clusters/{clean_name}"

    from google.api_core.exceptions import NotFound
    from google.cloud import dataproc_v1

    client = dataproc_v1.ClusterControllerClient(
        client_options={"api_endpoint": f"{region}-dataproc.googleapis.com:443"}
    )
    try:
        existing = client.get_cluster(
            request={
                "project_id": cfg.project_id,
                "region": region,
                "cluster_name": clean_name,
            }
        )
        state_name = existing.status.state.name
        if state_name in {"RUNNING", "CREATING", "UPDATING"}:
            record_resource(
                kind="gce_gpu_cluster",
                resource_id=resource_id,
                owner_tag=owner_tag,
                metadata={
                    "cluster_name": clean_name,
                    "project_id": cfg.project_id,
                    "region": region,
                    "image_version": spec["cluster"]["config"]["software_config"]["image_version"],
                    "max_idle_seconds": int(max_idle_seconds),
                },
                ledger_path=ledger_path,
            )
            return existing
    except NotFound:
        pass

    op = client.create_cluster(
        request={
            "project_id": cfg.project_id,
            "region": region,
            "cluster": spec["cluster"],
        }
    )
    record_resource(
        kind="gce_gpu_cluster",
        resource_id=resource_id,
        owner_tag=owner_tag,
        metadata={
            "cluster_name": clean_name,
            "project_id": cfg.project_id,
            "region": region,
            "image_version": spec["cluster"]["config"]["software_config"]["image_version"],
            "max_idle_seconds": int(max_idle_seconds),
        },
        ledger_path=ledger_path,
    )
    return op.result(timeout=timeout_seconds)


def delete_gce_gpu_cluster(
    cluster_name: str,
    *,
    region: str | None = None,
    owner_tag: str | None = None,
    timeout_seconds: int = 900,
    config: LabConfig | None = None,
    ledger_path: Path | None = None,
) -> bool:
    """Delete an ephemeral GCE GPU cluster immediately after lesson capture."""
    cfg = config or verify_gcp_preflight(require_gpu=False)
    if not cfg.is_valid_project:
        raise GcpPreflightError(
            "GOOGLE_CLOUD_PROJECT is missing, invalid, or set to a template placeholder "
            f"({cfg.project_id!r}). Configure a valid GCP project ID first."
        )
    target_region = (region or cfg.gpu_location).strip()
    clean_name = validate_batch_id(cluster_name)
    resource_id = f"projects/{cfg.project_id}/regions/{target_region}/clusters/{clean_name}"

    from google.api_core.exceptions import NotFound
    from google.cloud import dataproc_v1

    client = dataproc_v1.ClusterControllerClient(
        client_options={"api_endpoint": f"{target_region}-dataproc.googleapis.com:443"}
    )
    try:
        op = client.delete_cluster(
            request={
                "project_id": cfg.project_id,
                "region": target_region,
                "cluster_name": clean_name,
            }
        )
        op.result(timeout=timeout_seconds)
    except NotFound:
        pass

    mark_resource_status(
        "gce_gpu_cluster",
        resource_id,
        "DELETED",
        expected_owner_tag=owner_tag,
        ledger_path=ledger_path,
    )
    return True
