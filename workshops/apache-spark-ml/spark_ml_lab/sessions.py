"""Managed Service for Apache Spark Connect session builder (`ManagedSparkSession`)."""

from __future__ import annotations

import ipaddress
import os
import re
import uuid
from collections.abc import Mapping, MutableMapping
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from spark_ml_lab.config import LabConfig
from spark_ml_lab.ledger import record_resource
from spark_ml_lab.preflight import GcpPreflightError, verify_gcp_preflight

BIGLAKE_ICEBERG_REST_URI = "https://biglake.googleapis.com/iceberg/v1/restcatalog"
PUBLIC_LAKEHOUSE_WAREHOUSE = "gs://lakehouse-public-data"
NYC_TAXI_ICEBERG_WAREHOUSE = "gs://biglake-public-nyc-taxi-iceberg"
SUPPORTED_SERVERLESS_RUNTIMES: frozenset[str] = frozenset({"3.0", "2.3", "2.2"})
MIN_SESSION_TTL_SECONDS = 60
MAX_SESSION_TTL_SECONDS = 3600
_DEPRECATED_RUNTIME_ENGINE_KEY = ("spark.dataproc." + "runtimeEngine").lower()
_SESSION_ID_CLEAN_RE = re.compile(r"[^a-z0-9-]+")

_MTLS_ENV_KEYS = (
    "GOOGLE_API_USE_CLIENT_CERTIFICATE",
    "GOOGLE_API_USE_MTLS_ENDPOINT",
    "CLOUDSDK_CONTEXT_AWARE_USE_CLIENT_CERTIFICATE",
)


def _parse_nonstandard_ipv4(host: str) -> ipaddress.IPv4Address | None:
    """Parse decimal, hex, octal, or 2/3-part `inet_aton`-style IPv4 literals."""
    if not host or any(ch in host for ch in "+-_ "):
        return None
    parts = host.split(".")
    if not (1 <= len(parts) <= 4):
        return None
    nums: list[int] = []
    for part in parts:
        if not part:
            return None
        try:
            if part.startswith(("0x", "0X")):
                val = int(part, 16)
            elif part.startswith(("0o", "0O")):
                oct_body = part[2:]
                if not oct_body or any(ch not in "01234567" for ch in oct_body):
                    return None
                val = int(oct_body, 8)
            elif len(part) > 1 and part.startswith("0"):
                if any(ch not in "01234567" for ch in part):
                    return None
                val = int(part, 8)
            elif part.isdigit():
                val = int(part, 10)
            else:
                return None
        except ValueError:
            return None
        if val < 0:
            return None
        nums.append(val)

    if len(nums) == 1 and nums[0] <= 0xFFFFFFFF:
        packed = nums[0]
    elif len(nums) == 2 and nums[0] <= 0xFF and nums[1] <= 0xFFFFFF:
        packed = (nums[0] << 24) | nums[1]
    elif len(nums) == 3 and nums[0] <= 0xFF and nums[1] <= 0xFF and nums[2] <= 0xFFFF:
        packed = (nums[0] << 24) | (nums[1] << 16) | nums[2]
    elif len(nums) == 4 and all(x <= 0xFF for x in nums):
        packed = (nums[0] << 24) | (nums[1] << 16) | (nums[2] << 8) | nums[3]
    else:
        return None
    return ipaddress.IPv4Address(packed)


def is_forbidden_spark_remote(raw_val: str) -> bool:
    """Return True if `raw_val` targets a local, loopback, unspecified, or non-cloud Spark URI."""
    cleaned = re.sub(r"[\s\x00-\x1f\x7f]+", "", str(raw_val).strip().lower())
    if not cleaned:
        return False
    if cleaned.startswith("loc" + "al") or cleaned.startswith(
        ("spark://", "mesos://", "k8s://", "yarn")
    ):
        return True
    if not cleaned.startswith("sc://"):
        return False
    if cleaned.startswith(("sc://127.", "sc://0.0.0.0")):
        return True
    authority = (
        cleaned.removeprefix("sc://")
        .split("/", 1)[0]
        .split("?", 1)[0]
        .split("#", 1)[0]
        .split(";", 1)[0]
    )
    host_part = authority.rsplit("@", 1)[-1]
    if (
        host_part.startswith(("[::]", "[::1]", "[::ffff:127."))
        or host_part.startswith("[0:0:0:0:0:0:0:1]")
        or host_part.startswith("[0:0:0:0:0:0:0:0]")
    ):
        return True
    candidate_host = ""
    if host_part.startswith("[") and "]" in host_part:
        candidate_host = host_part[1 : host_part.index("]")]
    else:
        try:
            candidate_host = urlsplit(f"sc://{authority}").hostname or ""
        except ValueError:
            candidate_host = host_part.split(":", 1)[0]
    norm_host = candidate_host.rstrip(".")
    if norm_host in {"localhost", "localhost.localdomain"} or norm_host.endswith(".localhost"):
        return True
    host_no_zone = norm_host.split("%", 1)[0]
    ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address | None = None
    try:
        ip_obj = ipaddress.ip_address(host_no_zone)
    except ValueError:
        ip_obj = _parse_nonstandard_ipv4(host_no_zone)
    if ip_obj is None:
        return False
    if ip_obj.is_loopback or ip_obj.is_unspecified:
        return True
    if isinstance(ip_obj, ipaddress.IPv6Address):
        for v4 in (ip_obj.ipv4_mapped, ip_obj.sixtofour):
            if v4 is not None and (v4.is_loopback or v4.is_unspecified):
                return True
        if ip_obj.teredo is not None:
            for v4 in ip_obj.teredo:
                if v4 is not None and (v4.is_loopback or v4.is_unspecified):
                    return True
        ip_int = int(ip_obj)
        # RFC 4291 IPv4-compatible IPv6 (::w.x.y.z) and RFC 2765 SIIT (::ffff:0:w.x.y.z)
        if ((ip_int >> 32) == 0 and ip_int > 1) or ((ip_int >> 32) == 0xFFFF0000):
            v4_compat = ipaddress.IPv4Address(ip_int & 0xFFFFFFFF)
            if v4_compat.is_loopback or v4_compat.is_unspecified:
                return True
    return False


def validate_venv_archive_uri(venv_archive_gcs_uri: str) -> str:
    """Validate a Cloud Storage `venv-pack` archive URI and normalize `#environment`."""
    candidate = str(venv_archive_gcs_uri).strip()
    if not candidate.startswith("gs://"):
        raise ValueError(
            f"Invalid venv_archive_gcs_uri={venv_archive_gcs_uri!r}. Expected a Cloud Storage "
            "`gs://<bucket>/<archive>.tar.gz` URI."
        )
    base_uri, sep, fragment = candidate.partition("#")
    bucket, slash, blob = base_uri.removeprefix("gs://").partition("/")
    if not bucket or not slash or not blob:
        raise ValueError(
            f"Invalid venv_archive_gcs_uri={venv_archive_gcs_uri!r}. Expected both bucket "
            "and object path (`gs://<bucket>/<archive>.tar.gz`)."
        )
    env_tag = fragment.strip() if sep else "environment"
    if not env_tag:
        raise ValueError(
            f"Invalid venv_archive_gcs_uri={venv_archive_gcs_uri!r}. Archive tag after '#' "
            "must be non-empty (expected '#environment')."
        )
    return f"{base_uri}#{env_tag}"


def validate_session_ttl(ttl_seconds: int) -> int:
    """Validate bounded FinOps session TTL (`60..3600` seconds)."""
    ttl_int = int(ttl_seconds)
    if not (MIN_SESSION_TTL_SECONDS <= ttl_int <= MAX_SESSION_TTL_SECONDS):
        raise ValueError(
            f"Invalid ManagedSparkSession ttl_seconds={ttl_seconds!r}; "
            f"expected between {MIN_SESSION_TTL_SECONDS} and {MAX_SESSION_TTL_SECONDS}."
        )
    return ttl_int


def preserve_cloudtop_mtls_env(
    environ: MutableMapping[str, str] | None = None,
) -> dict[str, str]:
    """Snapshot and preserve Cloudtop mTLS / Context-Aware Access env vars intact."""
    target = os.environ if environ is None else environ
    preserved: dict[str, str] = {}
    for key in _MTLS_ENV_KEYS:
        if key in target:
            preserved[key] = target[key]
    return preserved


def _iceberg_rest_catalog_props(
    catalog_alias: str,
    warehouse_uri: str,
    billing_project_id: str,
) -> dict[str, str]:
    prefix = f"spark.sql.catalog.{catalog_alias}"
    return {
        prefix: "org.apache.iceberg.spark.SparkCatalog",
        f"{prefix}.type": "rest",
        f"{prefix}.uri": BIGLAKE_ICEBERG_REST_URI,
        f"{prefix}.warehouse": warehouse_uri,
        f"{prefix}.header.x-goog-user-project": billing_project_id,
        f"{prefix}.header.X-Iceberg-Access-Delegation": "vended-credentials",
        f"{prefix}.rest.auth.type": "org.apache.iceberg.gcp.auth.GoogleAuthManager",
        f"{prefix}.io-impl": "org.apache.iceberg.gcp.gcs.GCSFileIO",
    }


def build_spark_properties(
    config: LabConfig,
    app_name: str = "spark-ml-workshop",
    *,
    runtime_version: str | None = None,
    enable_lightning_nqe: bool = False,
    enable_l4_gpu: bool = False,
    disable_dynamic_allocation: bool = False,
    extra_conf: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Construct pure Managed Spark session/batch properties (zero local fallback)."""
    effective_runtime = (
        ("2.3" if enable_lightning_nqe else "3.0")
        if runtime_version is None
        else str(runtime_version).strip()
    )
    if effective_runtime not in SUPPORTED_SERVERLESS_RUNTIMES:
        raise ValueError(
            f"Unsupported Managed Spark Serverless runtime_version={runtime_version!r}; "
            f"expected one of {sorted(SUPPORTED_SERVERLESS_RUNTIMES)}."
        )
    if enable_lightning_nqe and effective_runtime != "2.3":
        raise ValueError(
            "Managed Spark Serverless Lightning Engine NQE requires runtime_version='2.3' "
            f"(got {effective_runtime!r})."
        )

    props: dict[str, str] = {
        "spark.app.name": app_name,
        "spark.sql.extensions": "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
        "spark.datasource.bigquery.temporaryGcsBucket": config.gcs_staging_bucket,
        "spark.datasource.bigquery.parentProject": config.project_id,
        "spark.sql.adaptive.enabled": "true",
        "spark.sql.adaptive.coalescePartitions.enabled": "true",
        "spark.sql.adaptive.skewJoin.enabled": "true",
        "spark.python.worker.reuse": "true",
    }

    # Pre-configure both zero-cost Google Public Iceberg REST Catalogs + writable project_lakehouse
    props.update(
        _iceberg_rest_catalog_props(
            "public_lakehouse",
            PUBLIC_LAKEHOUSE_WAREHOUSE,
            config.project_id,
        )
    )
    props.update(
        _iceberg_rest_catalog_props(
            "nyc_taxi_iceberg",
            NYC_TAXI_ICEBERG_WAREHOUSE,
            config.project_id,
        )
    )
    props.update(
        _iceberg_rest_catalog_props(
            config.biglake_catalog,
            config.lakehouse_warehouse_uri,
            config.project_id,
        )
    )

    if enable_lightning_nqe:
        props["dataproc.tier"] = "premium"
        props["spark.dataproc.engine"] = "lightningEngine"
        props["spark.dataproc.lightningEngine.runtime"] = "native"

    if enable_l4_gpu or disable_dynamic_allocation:
        props["spark.dynamicAllocation.enabled"] = "false"

    if enable_l4_gpu:
        props["spark.dataproc.executor.compute.tier"] = "premium"
        props["spark.dataproc.executor.disk.tier"] = "premium"
        props["spark.dataproc.executor.resource.accelerator.type"] = "l4"
        props["spark.executor.resource.gpu.amount"] = "1"
        props["spark.task.resource.gpu.amount"] = "1"

    def _strip_dataproc_prefix(raw_key: str) -> str:
        low = raw_key.strip().lower()
        if ":" in low:
            tail = low.rsplit(":", 1)[-1].strip()
            if tail.startswith(("spark.", "dataproc.")):
                return tail
        return low.removeprefix("spark:")

    extra_keys_norm = {
        _strip_dataproc_prefix(str(k)) for k in (extra_conf or {})
    }
    if config.venv_archive_gcs_uri and "spark.archives" not in extra_keys_norm:
        props["spark.archives"] = validate_venv_archive_uri(config.venv_archive_gcs_uri)

    if extra_conf:
        for key, val in extra_conf.items():
            s_key = str(key).strip()
            s_key_lower = s_key.lower()
            s_key_bare_lower = _strip_dataproc_prefix(s_key)
            raw_val = str(val).strip().lower()
            if s_key_bare_lower == "spark.master" or s_key_lower.endswith(":spark.master"):
                raise ValueError(
                    "Client-side non-cloud Spark master overrides are strictly forbidden."
                )
            if (
                s_key_bare_lower == "spark.remote" or s_key_lower.endswith(":spark.remote")
            ) and is_forbidden_spark_remote(raw_val):
                raise ValueError(
                    "Client-side local Spark Connect remote overrides are strictly forbidden."
                )
            if s_key_bare_lower == _DEPRECATED_RUNTIME_ENGINE_KEY.lower():
                raise ValueError(
                    "Deprecated runtime engine property key is forbidden; use "
                    "enable_lightning_nqe=True (spark.dataproc.lightningEngine.runtime='native')."
                )
            if (
                (enable_l4_gpu or disable_dynamic_allocation)
                and s_key_bare_lower == "spark.dynamicallocation.enabled"
                and raw_val != "false"
            ):
                raise ValueError(
                    "spark.dynamicAllocation.enabled must remain 'false' when L4 GPUs or "
                    "disable_dynamic_allocation=True are active."
                )
            if (
                s_key_bare_lower == "spark.dataproc.lightningengine.runtime"
                and raw_val == "velox"
            ):
                raise ValueError(
                    "Invalid spark.dataproc.lightningEngine.runtime='velox'; use 'native'."
                )
            if s_key_bare_lower == "spark.archives":
                s_key = "spark.archives"
                val = validate_venv_archive_uri(str(val))
            elif s_key_bare_lower == "spark.pyspark.python":
                s_key = "spark.pyspark.python"
            elif s_key_bare_lower == "spark.dynamicallocation.enabled":
                s_key = "spark.dynamicAllocation.enabled"
                if raw_val in {"true", "false"}:
                    val = raw_val
            elif ":" in s_key_lower and s_key_bare_lower.startswith(("spark.", "dataproc.")):
                s_key = s_key.rsplit(":", 1)[-1].strip()
            if enable_lightning_nqe:
                if (
                    s_key_bare_lower in {"dataproc.tier", "spark.dataproc.tier"}
                    and raw_val != "premium"
                ):
                    raise ValueError(
                        f"{s_key} must be 'premium' when enable_lightning_nqe=True "
                        f"(got {val!r})."
                    )
                if s_key_bare_lower == "spark.dataproc.engine" and raw_val != "lightningengine":
                    raise ValueError(
                        "spark.dataproc.engine must be 'lightningEngine' when "
                        f"enable_lightning_nqe=True (got {val!r})."
                    )
                if (
                    s_key_bare_lower == "spark.dataproc.lightningengine.runtime"
                    and raw_val != "native"
                ):
                    raise ValueError(
                        "spark.dataproc.lightningEngine.runtime must be 'native' when "
                        f"enable_lightning_nqe=True (got {val!r})."
                    )
            props[s_key] = str(val)

    if "spark.archives" in props:
        arch_alias = props["spark.archives"].partition("#")[2].strip() or "environment"
        props.setdefault("spark.pyspark.python", f"./{arch_alias}/bin/python")

    if enable_lightning_nqe:
        props["dataproc.tier"] = "premium"
        props["spark.dataproc.engine"] = "lightningEngine"
        props["spark.dataproc.lightningEngine.runtime"] = "native"
        if "spark.dataproc.tier" in props:
            props["spark.dataproc.tier"] = "premium"

    if enable_l4_gpu or disable_dynamic_allocation:
        props["spark.dynamicAllocation.enabled"] = "false"

    return props


def _normalize_session_id(app_name: str, session_key: str | None) -> str:
    raw = (session_key or f"{app_name}-{uuid.uuid4().hex[:8]}").lower()
    cleaned = _SESSION_ID_CLEAN_RE.sub("-", raw).strip("-")
    if not cleaned or not cleaned[0].isalpha():
        cleaned = f"s-{cleaned}"
    cleaned = cleaned[:58].rstrip("-")
    if len(cleaned) < 4:
        cleaned = f"{cleaned}-{uuid.uuid4().hex[:4]}"
    return cleaned


def _resolve_spark_connect_builder() -> Any:
    """Import `ManagedSparkSession` with fallback to `DataprocSparkSession`."""
    try:
        from google.cloud.managed_spark_connect import ManagedSparkSession

        return ManagedSparkSession.builder
    except ImportError:
        pass
    try:
        from google.cloud.dataproc_spark_connect import DataprocSparkSession

        return DataprocSparkSession.builder
    except ImportError as exc:
        raise ImportError(
            "Neither `google-cloud-spark-connect` (`ManagedSparkSession`) nor "
            "`dataproc-spark-connect` (`DataprocSparkSession`) is installed. "
            "Run `uv sync --directory workshops/apache-spark-ml`."
        ) from exc


def get_spark_session(
    app_name: str,
    *,
    session_key: str | None = None,
    runtime_version: str | None = None,
    enable_lightning_nqe: bool = False,
    enable_l4_gpu: bool = False,
    disable_dynamic_allocation: bool = False,
    owner_tag: str = "default",
    ttl_seconds: int = 3600,
    extra_conf: Mapping[str, str] | None = None,
    config: LabConfig | None = None,
    ledger_path: Path | None = None,
) -> Any:
    """Provision or attach to a remote Managed Spark Connect session on Google Cloud."""
    ttl_int = validate_session_ttl(ttl_seconds)

    cfg = config or verify_gcp_preflight(require_gpu=enable_l4_gpu)
    if not cfg.is_valid_project:
        raise GcpPreflightError(
            "GOOGLE_CLOUD_PROJECT is missing, invalid, or set to a template placeholder "
            f"({cfg.project_id!r}). Configure a valid GCP project ID before launching Spark."
        )
    mtls_snapshot = preserve_cloudtop_mtls_env()
    has_apihelper = Path("/opt/google/endpoint-verification/bin/apihelper").exists()
    if (
        not has_apihelper
        and os.environ.get("GOOGLE_API_USE_CLIENT_CERTIFICATE", "").lower() == "true"
    ):
        os.environ["GOOGLE_API_USE_CLIENT_CERTIFICATE"] = "false"

    effective_runtime = (
        ("2.3" if enable_lightning_nqe else "3.0")
        if runtime_version is None
        else str(runtime_version).strip()
    )
    props = build_spark_properties(
        cfg,
        app_name=app_name,
        runtime_version=effective_runtime,
        enable_lightning_nqe=enable_lightning_nqe,
        enable_l4_gpu=enable_l4_gpu,
        disable_dynamic_allocation=disable_dynamic_allocation,
        extra_conf=extra_conf,
    )

    target_region = cfg.gpu_location if enable_l4_gpu else cfg.location
    subnet_uri = cfg.subnetwork_uri_for_region(target_region)
    session_id = _normalize_session_id(app_name, session_key)

    from google.cloud.dataproc_v1 import Session

    session_cfg = Session()
    lbls = getattr(session_cfg, "labels", None)
    if isinstance(lbls, MutableMapping):
        lbls["workshop"] = "apache-spark-ml"
        clean_owner = re.sub(r"[^a-z0-9_-]+", "-", str(owner_tag).lower()).strip("-")[:63]
        if clean_owner:
            lbls["owner"] = clean_owner
    session_cfg.runtime_config.version = effective_runtime
    for k, v in props.items():
        session_cfg.runtime_config.properties[k] = v

    exec_cfg = session_cfg.environment_config.execution_config
    exec_cfg.subnetwork_uri = subnet_uri
    exec_cfg.staging_bucket = cfg.gcs_staging_bucket
    exec_cfg.ttl = {"seconds": ttl_int}
    if cfg.spark_service_account:
        exec_cfg.service_account = cfg.spark_service_account

    builder = _resolve_spark_connect_builder()
    builder = builder.projectId(cfg.project_id).location(target_region)
    if hasattr(builder, "sessionConfig"):
        builder = builder.sessionConfig(session_cfg)
    elif hasattr(builder, "dataprocSessionConfig"):
        builder = builder.dataprocSessionConfig(session_cfg)

    if session_key:
        if hasattr(builder, "sessionId"):
            builder = builder.sessionId(session_id)
        elif hasattr(builder, "dataprocSessionId"):
            builder = builder.dataprocSessionId(session_id)

    spark = builder.getOrCreate()

    # Restore mTLS env if any SDK mutated os.environ during session handshake
    for k, v in mtls_snapshot.items():
        if k == "GOOGLE_API_USE_CLIENT_CERTIFICATE" and not has_apihelper and v.lower() == "true":
            continue
        os.environ[k] = v

    actual_name = (
        getattr(spark, "_session_name", None)
        or getattr(spark, "session_id", None)
        or f"projects/{cfg.project_id}/locations/{target_region}/sessions/{session_id}"
    )
    record_resource(
        kind="spark_session",
        resource_id=str(actual_name),
        owner_tag=owner_tag,
        metadata={
            "app_name": app_name,
            "project_id": cfg.project_id,
            "location": target_region,
            "runtime_version": effective_runtime,
            "subnetwork_uri": subnet_uri,
            "ttl_seconds": ttl_int,
        },
        ledger_path=ledger_path,
    )
    return spark
