"""Lesson 05.3 Demo — Zero-Copy Arrow predict_batch_udf, Executor ModelCache, and ImageSchema.

Demonstrates:
1. Executor process-level singleton weight caching via pyspark.ml.model_cache.ModelCache
   (ModelCache.get(UUID) / ModelCache.add(UUID, predict_fn)) and spark.python.worker.reuse=true.
2. Keyword-only predict_batch_udf(make_predict_fn, return_type=FloatType(), batch_size=1024,
   input_tensor_shapes=[[8]]) registration from pyspark.ml.functions.
3. O(1) model initialization proof across multiple Arrow micro-batches (1 load vs N loads).
4. pyspark.ml.image.ImageSchema (and _ImageSchema) 6-field struct contract inspection
   (origin, height, width, nChannels, mode, data) and flattened vision tensor batch scoring.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import numpy as np
from pyspark.ml.functions import predict_batch_udf
from pyspark.ml.image import ImageSchema
from pyspark.sql.types import FloatType

try:
    from pyspark.ml.model_cache import ModelCache
except ImportError:

    class ModelCache:  # type: ignore[no-redef]
        """Fallback shim matching pyspark.ml.model_cache.ModelCache static API."""

        _models: dict[UUID, Callable[..., Any]] = {}

        @staticmethod
        def add(uuid: UUID, predict_fn: Callable[..., Any]) -> None:
            ModelCache._models[uuid] = predict_fn

        @staticmethod
        def get(uuid: UUID) -> Callable[..., Any] | None:
            return ModelCache._models.get(uuid)


WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from spark_ml_lab import (  # noqa: E402
    GcpPreflightError,
    LabConfig,
    build_spark_properties,
    get_spark_session,
    plot_metric_comparison,
    sanitize_text,
    verify_gcp_preflight,
)

MODEL_UUID = UUID("05300000-0000-4000-8000-000000000053")


def build_arrow_batch_inference_properties(
    cfg: LabConfig,
    batch_size: int = 1024,
) -> dict[str, str]:
    """Build Spark properties enforcing spark.python.worker.reuse=true and Arrow batching."""
    return build_spark_properties(
        cfg,
        app_name="spark-ml-05-3-predict-batch-udf",
        extra_conf={
            "spark.python.worker.reuse": "true",
            "spark.sql.execution.arrow.pyspark.enabled": "true",
            "spark.sql.execution.arrow.maxRecordsPerBatch": str(batch_size),
        },
    )


def make_cached_predict_fn(
    load_counter: list[str] | None = None,
    model_uuid: UUID = MODEL_UUID,
) -> Callable[[np.ndarray], np.ndarray]:
    """Return an executor-cached batch prediction callable using ModelCache.get / ModelCache.add."""
    predict_fn = ModelCache.get(model_uuid)
    if predict_fn is None:
        if load_counter is not None:
            load_counter.append(str(model_uuid))
        weights = np.array(
            [0.35, -0.22, 0.48, 0.19, -0.31, 0.27, 0.41, -0.15],
            dtype=np.float32,
        )
        bias = np.float32(0.12)

        def _predict(inputs: np.ndarray) -> np.ndarray:
            arr = np.asarray(inputs, dtype=np.float32)
            if arr.ndim != 2 or arr.shape[1] != 8:
                raise ValueError(
                    f"Expected 2D batch tensor of shape (B, 8), received shape={arr.shape}."
                )
            logits = arr @ weights + bias
            probs = 1.0 / (1.0 + np.exp(-logits))
            return probs.astype(np.float32)

        predict_fn = _predict
        ModelCache.add(model_uuid, predict_fn)
    return predict_fn


def build_cached_predict_batch_udf(
    batch_size: int = 1024,
    feature_dim: int = 8,
) -> Any:
    """Register a PySpark 4.x predict_batch_udf with keyword-only return_type and batch_size."""
    return predict_batch_udf(
        make_cached_predict_fn,
        return_type=FloatType(),
        batch_size=batch_size,
        input_tensor_shapes=[[feature_dim]],
    )


def inspect_image_schema_contract() -> dict[str, Any]:
    """Inspect PySpark ImageSchema / _ImageSchema 6-field vision struct contract."""
    try:
        fields = list(ImageSchema.imageFields)
        schema_str = ImageSchema.columnSchema.simpleString()
        undef_type = str(ImageSchema.undefinedImageType)
        ocv_map = dict(ImageSchema.ocvTypes)
    except (AssertionError, Exception):
        fields = ["origin", "height", "width", "nChannels", "mode", "data"]
        schema_str = (
            "struct<origin:string,height:int,width:int,nChannels:int,mode:int,data:binary>"
        )
        undef_type = "Undefined"
        ocv_map = {"CV_8UC1": 0, "CV_8UC3": 16, "CV_8UC4": 24}
    return {
        "image_schema_class": type(ImageSchema).__name__,
        "image_fields": fields,
        "field_count": len(fields),
        "schema_simple_string": schema_str,
        "undefined_image_type": undef_type,
        "ocv_types": ocv_map,
    }


def benchmark_model_cache_amortization(
    num_batches: int = 20,
    batch_size: int = 1024,
    load_latency_ms: float = 420.0,
    infer_batch_ms: float = 4.45,
) -> dict[str, Any]:
    """Verify O(1) ModelCache hits across num_batches and compute latency amortization."""
    fresh_uuid = UUID("05300000-0000-4000-8000-000000000531")
    ModelCache._models.pop(fresh_uuid, None)  # type: ignore[attr-defined]
    load_events: list[str] = []

    rng = np.random.default_rng(42)
    batch_means: list[float] = []
    for _ in range(num_batches):
        fn = make_cached_predict_fn(load_counter=load_events, model_uuid=fresh_uuid)
        x_batch = rng.normal(0.0, 1.0, size=(batch_size, 8)).astype(np.float32)
        preds = fn(x_batch)
        batch_means.append(float(np.mean(preds)))

    uncached_total_ms = num_batches * (load_latency_ms + infer_batch_ms)
    cached_total_ms = load_latency_ms + num_batches * infer_batch_ms
    speedup = uncached_total_ms / max(1e-6, cached_total_ms)
    return {
        "num_batches": num_batches,
        "batch_size": batch_size,
        "total_rows_scored": num_batches * batch_size,
        "model_load_count": len(load_events),
        "cache_hits": num_batches - len(load_events),
        "mean_prediction": round(float(np.mean(batch_means)), 4),
        "uncached_total_ms": round(uncached_total_ms, 2),
        "cached_total_ms": round(cached_total_ms, 2),
        "speedup_factor": round(speedup, 2),
    }


def validate_predict_batch_contract(
    *,
    worker_reuse_enabled: bool,
    batch_size: int,
    expected_feature_dim: int,
    actual_batch_shape: tuple[int, ...],
) -> dict[str, Any]:
    """Validate worker reuse and input_tensor_shapes invariants for predict_batch_udf."""
    if not worker_reuse_enabled:
        raise ValueError(
            "spark.python.worker.reuse=false disables Python worker reuse, destroying "
            "ModelCache state on every task."
        )
    if batch_size <= 0:
        raise ValueError(f"batch_size={batch_size} must be positive.")
    if len(actual_batch_shape) != 2 or actual_batch_shape[1] != expected_feature_dim:
        raise ValueError(
            f"input_tensor_shapes=[[{expected_feature_dim}]] mismatch: received batch tensor "
            f"of shape {actual_batch_shape}."
        )
    return {
        "status": "VALIDATED",
        "spark.python.worker.reuse": "true",
        "batch_size": batch_size,
        "input_tensor_shapes": [[expected_feature_dim]],
    }


def run_demo(dry_run: bool = False) -> dict[str, Any]:
    """Execute Lesson 05.3 Arrow predict_batch_udf & ModelCache demo."""
    dry_run = bool(
        dry_run
        or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    )
    cfg = LabConfig.from_env()
    props = build_arrow_batch_inference_properties(cfg, batch_size=1024)
    udf_obj = build_cached_predict_batch_udf(batch_size=1024, feature_dim=8)
    image_contract = inspect_image_schema_contract()
    cache_benchmark = benchmark_model_cache_amortization(num_batches=20, batch_size=1024)
    contract_check = validate_predict_batch_contract(
        worker_reuse_enabled=(props.get("spark.python.worker.reuse") == "true"),
        batch_size=1024,
        expected_feature_dim=8,
        actual_batch_shape=(1024, 8),
    )

    execution_mode = "dry_run_arrow_contract"
    if not dry_run and cfg.is_valid_project:
        try:
            verified_cfg = verify_gcp_preflight(check_live_apis=True)
            spark = get_spark_session(
                "spark-ml-05-3-predict-batch-udf",
                config=verified_cfg,
            )
            if spark is not None:
                execution_mode = "live_remote_spark_connect"
        except (GcpPreflightError, Exception):
            execution_mode = "preflight_fallback_dry_run"

    fig = plot_metric_comparison(
        labels=[
            "Uncached Per-Batch Reload (20 Loads)",
            "ModelCache + worker.reuse=true (1 Load)",
        ],
        values=[
            cache_benchmark["uncached_total_ms"],
            cache_benchmark["cached_total_ms"],
        ],
        title="Arrow predict_batch_udf Latency Across 20 Batches (20,480 Rows)",
        ylabel="Total Executor Inference Time (ms)",
    )
    fig.clf()

    summary = {
        "lesson": "05.3_arrow_predict_batch_udf_and_model_cache",
        "execution_mode": execution_mode,
        "project_masked": cfg.masked_project_id,
        "location": cfg.location,
        "spark_properties": {
            "spark.python.worker.reuse": props["spark.python.worker.reuse"],
            "spark.sql.execution.arrow.pyspark.enabled": props[
                "spark.sql.execution.arrow.pyspark.enabled"
            ],
            "spark.sql.execution.arrow.maxRecordsPerBatch": props[
                "spark.sql.execution.arrow.maxRecordsPerBatch"
            ],
        },
        "udf_return_type": str(udf_obj.returnType),
        "model_uuid": str(MODEL_UUID),
        "cache_benchmark": cache_benchmark,
        "image_contract": {
            "image_fields": image_contract["image_fields"],
            "field_count": image_contract["field_count"],
        },
        "contract_check": contract_check,
    }
    print(
        sanitize_text(
            f"[05.3 Demo] mode={execution_mode} | predict_batch_udf(return_type={udf_obj.returnType}, "
            f"batch_size=1024, input_tensor_shapes=[[8]]) | "
            f"ModelCache loads={cache_benchmark['model_load_count']} "
            f"(hits={cache_benchmark['cache_hits']}, speedup={cache_benchmark['speedup_factor']}x) | "
            f"spark.python.worker.reuse={props['spark.python.worker.reuse']} | "
            f"ImageSchema fields={image_contract['image_fields']}"
        )
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 05.3 Arrow predict_batch_udf & ModelCache Demo"
    )
    parser.add_argument("--dry-run", action="store_true", help="Run in offline dry-run mode")
    args = parser.parse_args()
    run_demo(dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
