"""`spark_ml_lab` — Zero-fallback Google Cloud + Open Lakehouse runtime package."""

from __future__ import annotations

from spark_ml_lab.batches import (
    build_gce_gpu_cluster_spec,
    build_serverless_batch_spec,
    delete_gce_gpu_cluster,
    ensure_gce_gpu_cluster,
    sanitize_batch_id,
    submit_serverless_batch,
    validate_batch_id,
)
from spark_ml_lab.config import (
    WORKSHOP_ROOT,
    LabConfig,
    is_placeholder_project,
    load_dotenv_file,
    mask_identifier,
)
from spark_ml_lab.ledger import (
    DEFAULT_LEDGER_PATH,
    clear_ledger,
    list_resources,
    mark_resource_status,
    record_resource,
    remove_resource,
    resolve_ledger_path,
)
from spark_ml_lab.plots import configure_plot_style, plot_metric_comparison, save_figure
from spark_ml_lab.preflight import GcpPreflightError, verify_gcp_preflight
from spark_ml_lab.sanitizer import sanitize_notebook_file, sanitize_text
from spark_ml_lab.sessions import (
    BIGLAKE_ICEBERG_REST_URI,
    NYC_TAXI_ICEBERG_WAREHOUSE,
    PUBLIC_LAKEHOUSE_WAREHOUSE,
    build_spark_properties,
    get_spark_session,
    preserve_cloudtop_mtls_env,
)
from spark_ml_lab.teardown import teardown_all, teardown_owner

__all__ = [
    "BIGLAKE_ICEBERG_REST_URI",
    "DEFAULT_LEDGER_PATH",
    "NYC_TAXI_ICEBERG_WAREHOUSE",
    "PUBLIC_LAKEHOUSE_WAREHOUSE",
    "WORKSHOP_ROOT",
    "GcpPreflightError",
    "LabConfig",
    "build_gce_gpu_cluster_spec",
    "build_serverless_batch_spec",
    "build_spark_properties",
    "clear_ledger",
    "configure_plot_style",
    "delete_gce_gpu_cluster",
    "ensure_gce_gpu_cluster",
    "get_spark_session",
    "is_placeholder_project",
    "list_resources",
    "load_dotenv_file",
    "mark_resource_status",
    "mask_identifier",
    "plot_metric_comparison",
    "preserve_cloudtop_mtls_env",
    "record_resource",
    "remove_resource",
    "resolve_ledger_path",
    "sanitize_batch_id",
    "sanitize_notebook_file",
    "sanitize_text",
    "save_figure",
    "submit_serverless_batch",
    "teardown_all",
    "teardown_owner",
    "validate_batch_id",
    "verify_gcp_preflight",
]
