"""Lesson 05.1 Exercise — PyTorch DistributedDataParallel (DDP) with TorchDistributor on Serverless L4 GPUs.

Complete the TODO blocks below to:
1. Build gang-scheduled Serverless Spark L4 GPU properties with dynamic allocation disabled.
2. Instantiate TorchDistributor with local_mode=False and use_gpu=True.
3. Implement the gang-scheduled PyTorch DDP worker training function and barrier validator.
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
    from pyspark.ml.torch.distributor import TorchDistributor


def build_l4_gpu_ddp_spark_properties(
    cfg: LabConfig,
    num_workers: int = 2,
) -> dict[str, str]:
    """TODO 1: Build gang-scheduled L4 GPU Spark properties for TorchDistributor DDP."""
    raise NotImplementedError(
        "TODO 1: Call build_spark_properties(cfg, runtime_version='2.3', enable_l4_gpu=True, "
        "disable_dynamic_allocation=True, extra_conf=...) with spark.executor.resource.gpu.amount='1' "
        "and spark.task.resource.gpu.amount='1'."
    )


def create_cloud_torch_distributor(
    num_processes: int = 2,
) -> TorchDistributor | dict[str, Any]:
    """TODO 2: Instantiate TorchDistributor(num_processes=num_processes, local_mode=False, use_gpu=True)."""
    raise NotImplementedError(
        "TODO 2: Import TorchDistributor from pyspark.ml.torch.distributor and instantiate it "
        "with local_mode=False and use_gpu=True."
    )


def train_tabular_ddp_worker(
    learning_rate: float = 1e-3,
    epochs: int = 4,
    batch_size: int = 64,
    world_size: int = 2,
) -> dict[str, Any]:
    """TODO 3: Implement the PyTorch DDP worker training loop with DistributedSampler(drop_last=True)."""
    raise NotImplementedError(
        "TODO 3: Implement train_tabular_ddp_worker returning backend='nccl', "
        "drop_last=True, epoch_losses, and final_loss."
    )


def main() -> int:
    cfg = LabConfig.from_env()
    build_l4_gpu_ddp_spark_properties(cfg, num_workers=2)
    create_cloud_torch_distributor(num_processes=2)
    train_tabular_ddp_worker()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
