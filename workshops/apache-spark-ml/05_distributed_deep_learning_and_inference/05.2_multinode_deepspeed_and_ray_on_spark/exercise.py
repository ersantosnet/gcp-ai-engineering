"""Lesson 05.2 Exercise — Multi-Node DeepSpeed ZeRO-2 & RayDP on 3.0-ml-ubuntu24 GCE L4 GPUs.

Complete the TODO blocks below to:
1. Build a DeepSpeed ZeRO Stage 2 configuration dictionary for BF16 L4 GPU training.
2. Build an auto-expiring 3.0-ml-ubuntu24 GCE L4 GPU cluster spec (--max-idle=30m / 1800s,
   --no-address / internal_ip_only=True) with deterministic delete_gce_gpu_cluster teardown.
3. Instantiate DeepspeedTorchDistributor from pyspark.ml.deepspeed.deepspeed_distributor
   with camelCase localMode=False and useGpu=True, plus a RayDP (raydp) actor mesh spec.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from spark_ml_lab import LabConfig  # noqa: E402

if TYPE_CHECKING:
    from pyspark.ml.deepspeed.deepspeed_distributor import DeepspeedTorchDistributor


def build_deepspeed_zero2_config(
    train_batch_size: int = 64,
    micro_batch_per_gpu: int = 16,
    num_gpus: int = 2,
    learning_rate: float = 2e-4,
) -> dict[str, Any]:
    """TODO 1: Build a DeepSpeed ZeRO Stage 2 configuration dict for BF16 L4 GPUs."""
    raise NotImplementedError(
        "TODO 1: Return a DeepSpeed config dict with zero_optimization.stage=2, "
        "bf16.enabled=True, overlap_comm=True, reduce_scatter=True, and contiguous_gradients=True."
    )


def build_ephemeral_l4_cluster_spec(
    cfg: LabConfig,
    cluster_name: str = "spark-ml-05-2-l4-deepspeed",
    num_workers: int = 2,
) -> dict[str, Any]:
    """TODO 2: Build a 3.0-ml-ubuntu24 GCE L4 cluster spec with max_idle_seconds=1800 and internal_ip_only=True."""
    raise NotImplementedError(
        "TODO 2: Call build_gce_gpu_cluster_spec(cluster_name, cfg, image_version='3.0-ml-ubuntu24', "
        "machine_type='g2-standard-8', max_idle_seconds=1800) (--max-idle=30m, --no-address / internal_ip_only=True), "
        "paired with ensure_gce_gpu_cluster / delete_gce_gpu_cluster."
    )


def create_cloud_deepspeed_distributor(
    num_gpus: int = 2,
    nnodes: int = 1,
    deepspeed_config: dict[str, Any] | None = None,
) -> DeepspeedTorchDistributor | dict[str, Any]:
    """TODO 3: Instantiate DeepspeedTorchDistributor(numGpus=..., nnodes=..., localMode=False, useGpu=True)."""
    raise NotImplementedError(
        "TODO 3: Import DeepspeedTorchDistributor from pyspark.ml.deepspeed.deepspeed_distributor "
        "and instantiate it with camelCase localMode=False, useGpu=True, and deepspeedConfig=zero2_cfg."
    )


def build_raydp_actor_mesh_spec(
    num_executors: int = 2,
    executor_cores: int = 4,
    executor_memory: str = "16G",
) -> dict[str, Any]:
    """TODO 4: Return a RayDP (raydp.init_spark) zero-copy /dev/shm Arrow Plasma actor mesh configuration."""
    raise NotImplementedError(
        "TODO 4: Return the RayDP (raydp) actor mesh configuration dictionary targeting /dev/shm."
    )


def main() -> int:
    cfg = LabConfig.from_env()
    zero2_cfg = build_deepspeed_zero2_config(num_gpus=2)
    build_ephemeral_l4_cluster_spec(cfg)
    create_cloud_deepspeed_distributor(num_gpus=2, nnodes=1, deepspeed_config=zero2_cfg)
    build_raydp_actor_mesh_spec(num_executors=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
