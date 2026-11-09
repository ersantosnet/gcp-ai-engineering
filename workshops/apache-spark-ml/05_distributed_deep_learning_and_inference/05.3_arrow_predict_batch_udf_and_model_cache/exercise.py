"""Lesson 05.3 Exercise — Zero-Copy Arrow predict_batch_udf, ModelCache & ImageSchema.

Complete the TODO blocks below to:
1. Build Spark properties enforcing spark.python.worker.reuse=true and Arrow batching.
2. Implement make_cached_predict_fn() using pyspark.ml.model_cache.ModelCache and a UUID key
   so model weights are loaded O(1) once per persistent Python worker process.
3. Register a PySpark 4.x predict_batch_udf with keyword-only return_type=FloatType(),
   batch_size=1024, and input_tensor_shapes=[[8]], and inspect ImageSchema.imageFields.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from spark_ml_lab import LabConfig  # noqa: E402

MODEL_UUID = UUID("05300000-0000-4000-8000-000000000053")


def build_arrow_batch_inference_properties(
    cfg: LabConfig,
    batch_size: int = 1024,
) -> dict[str, str]:
    """TODO 1: Return Spark properties with spark.python.worker.reuse=true and Arrow maxRecordsPerBatch."""
    raise NotImplementedError(
        "TODO 1: Call build_spark_properties(cfg, extra_conf=...) with "
        "spark.python.worker.reuse='true' and spark.sql.execution.arrow.maxRecordsPerBatch."
    )


def make_cached_predict_fn(
    load_counter: list[str] | None = None,
    model_uuid: UUID = MODEL_UUID,
) -> Callable[..., Any]:
    """TODO 2: Look up model_uuid in pyspark.ml.model_cache.ModelCache or load once and call ModelCache.add."""
    raise NotImplementedError(
        "TODO 2: Check ModelCache.get(model_uuid); on miss, build the NumPy batch prediction callable "
        "and register it with ModelCache.add(model_uuid, predict_fn)."
    )


def build_cached_predict_batch_udf(
    batch_size: int = 1024,
    feature_dim: int = 8,
) -> Any:
    """TODO 3: Register predict_batch_udf with keyword-only return_type=FloatType() and batch_size."""
    raise NotImplementedError(
        "TODO 3: Call predict_batch_udf(make_cached_predict_fn, return_type=FloatType(), "
        "batch_size=batch_size, input_tensor_shapes=[[feature_dim]])."
    )


def inspect_image_schema_contract() -> dict[str, Any]:
    """TODO 4: Inspect pyspark.ml.image.ImageSchema.imageFields and ImageSchema.columnSchema."""
    raise NotImplementedError(
        "TODO 4: Return a dict summarizing ImageSchema.imageFields ('origin', 'height', 'width', "
        "'nChannels', 'mode', 'data') and ImageSchema.columnSchema."
    )


def main() -> int:
    cfg = LabConfig.from_env()
    build_arrow_batch_inference_properties(cfg, batch_size=1024)
    make_cached_predict_fn()
    build_cached_predict_batch_udf(batch_size=1024, feature_dim=8)
    inspect_image_schema_contract()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
