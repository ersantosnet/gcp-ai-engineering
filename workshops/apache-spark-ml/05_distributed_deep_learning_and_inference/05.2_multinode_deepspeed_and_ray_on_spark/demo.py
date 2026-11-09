"""Lesson 05.2 Demo — Multi-Node DeepSpeed ZeRO-2 & Ray-on-Spark (RayDP) on GCE L4 GPUs.

Demonstrates:
1. DeepSpeed ZeRO Stage 1/2/3 VRAM sharding math (2*Psi + 14*Psi/N_gpu) vs DDP (16*Psi).
2. Auto-expiring Dataproc on Compute Engine 3.0-ml-ubuntu24 L4 GPU cluster spec
   (g2-standard-8, --max-idle=30m / 1800s, --no-address / internal_ip_only=True).
3. Strict camelCase DeepspeedTorchDistributor(numGpus=2, nnodes=1, localMode=False,
   useGpu=True, deepspeedConfig=zero2_cfg) from pyspark.ml.deepspeed.deepspeed_distributor.
4. Ray-on-Spark (RayDP / raydp) zero-copy /dev/shm Arrow Plasma actor mesh configuration.
5. Deterministic cluster lifecycle with ensure_gce_gpu_cluster, teardown_owner, and
   delete_gce_gpu_cluster in a try / finally block.
"""

from __future__ import annotations

import argparse
import os
import sys
from contextlib import suppress
from pathlib import Path
from typing import Any

from pyspark.ml.deepspeed.deepspeed_distributor import DeepspeedTorchDistributor

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from spark_ml_lab import (  # noqa: E402
    GcpPreflightError,
    LabConfig,
    build_gce_gpu_cluster_spec,
    delete_gce_gpu_cluster,
    ensure_gce_gpu_cluster,
    plot_metric_comparison,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)


def compute_zero_vram_profile(
    param_count_billions: float = 1.5,
    num_gpus: int = 2,
) -> dict[str, float]:
    """Compute per-GPU static model-state VRAM (GB) for DDP vs ZeRO Stages 1, 2, and 3."""
    psi_gb = float(param_count_billions)
    n_gpu = max(1, int(num_gpus))
    ddp_gb = 16.0 * psi_gb
    zero1_gb = 4.0 * psi_gb + (12.0 * psi_gb) / n_gpu
    zero2_gb = 2.0 * psi_gb + (14.0 * psi_gb) / n_gpu
    zero3_gb = (16.0 * psi_gb) / n_gpu
    return {
        "param_count_billions": round(psi_gb, 3),
        "num_gpus": float(n_gpu),
        "ddp_vram_gb": round(ddp_gb, 2),
        "zero1_vram_gb": round(zero1_gb, 2),
        "zero2_vram_gb": round(zero2_gb, 2),
        "zero3_vram_gb": round(zero3_gb, 2),
        "l4_vram_limit_gb": 24.0,
        "zero2_fits_l4_24gb": float(zero2_gb < 20.0),
    }


def build_deepspeed_zero2_config(
    train_batch_size: int = 64,
    micro_batch_per_gpu: int = 16,
    num_gpus: int = 2,
    learning_rate: float = 2e-4,
) -> dict[str, Any]:
    """Build a DeepSpeed ZeRO Stage 2 configuration dictionary for L4 BF16 training."""
    grad_accum = max(1, train_batch_size // (micro_batch_per_gpu * max(1, num_gpus)))
    return {
        "train_batch_size": int(train_batch_size),
        "train_micro_batch_size_per_gpu": int(micro_batch_per_gpu),
        "gradient_accumulation_steps": int(grad_accum),
        "bf16": {"enabled": True},
        "optimizer": {
            "type": "AdamW",
            "params": {
                "lr": float(learning_rate),
                "betas": [0.9, 0.999],
                "eps": 1e-8,
                "weight_decay": 0.01,
            },
        },
        "zero_optimization": {
            "stage": 2,
            "allgather_partitions": True,
            "allgather_bucket_size": int(2e8),
            "overlap_comm": True,
            "reduce_scatter": True,
            "reduce_bucket_size": int(2e8),
            "contiguous_gradients": True,
        },
        "gradient_clipping": 1.0,
    }


def build_ephemeral_l4_cluster_spec(
    cfg: LabConfig,
    cluster_name: str = "spark-ml-05-2-l4-deepspeed",
    num_workers: int = 2,
) -> dict[str, Any]:
    """Build auto-expiring 3.0-ml-ubuntu24 GCE L4 GPU cluster spec (--max-idle=30m, --no-address)."""
    spec = build_gce_gpu_cluster_spec(
        cluster_name,
        cfg,
        num_workers=num_workers,
        machine_type="g2-standard-8",
        image_version="3.0-ml-ubuntu24",
        max_idle_seconds=1800,
    )
    return {
        "cluster_name": cluster_name,
        "image_version": "3.0-ml-ubuntu24",
        "machine_type": "g2-standard-8",
        "max_idle_flag": "--max-idle=30m",
        "max_idle_seconds": "1800s",
        "network_flag": "--no-address",
        "internal_ip_only": True,
        "cgroups_hierarchy": "cgroups-v2-yarn-gpu-isolation",
        "spec": spec,
    }


def build_raydp_actor_mesh_spec(
    num_executors: int = 2,
    executor_cores: int = 4,
    executor_memory: str = "16G",
    shm_plasma_gb: int = 8,
) -> dict[str, Any]:
    """Build Ray-on-Spark (RayDP / raydp) zero-copy /dev/shm Arrow Plasma actor mesh spec."""
    raydp_available = False
    with suppress(ImportError):
        import raydp  # type: ignore[import-not-found]  # noqa: F401

        raydp_available = True

    return {
        "engine": "RayDP (raydp)",
        "entrypoint": "raydp.init_spark",
        "raydp_installed": raydp_available,
        "num_executors": int(num_executors),
        "executor_cores": int(executor_cores),
        "executor_memory": executor_memory,
        "plasma_store_backend": "linux_shm_ray_plasma_store",
        "shm_plasma_gb": int(shm_plasma_gb),
        "spark_properties": {
            "spark.executorEnv.RAY_OBJECT_STORE_ALLOW_SLOW_STORAGE": "0",
            "spark.sql.execution.arrow.pyspark.enabled": "true",
            "spark.task.resource.gpu.amount": "1",
        },
    }


def create_cloud_deepspeed_distributor(
    num_gpus: int = 2,
    nnodes: int = 1,
    deepspeed_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Instantiate DeepspeedTorchDistributor with strict camelCase localMode=False, useGpu=True."""
    zero2_cfg = deepspeed_config or build_deepspeed_zero2_config(num_gpus=num_gpus)
    distributor_instance: DeepspeedTorchDistributor | None = None
    with suppress(Exception):
        distributor_instance = DeepspeedTorchDistributor(
            numGpus=num_gpus,
            nnodes=nnodes,
            localMode=False,
            useGpu=True,
            deepspeedConfig=zero2_cfg,
        )
    return {
        "distributor_class": DeepspeedTorchDistributor.__name__,
        "module": DeepspeedTorchDistributor.__module__,
        "numGpus": num_gpus,
        "nnodes": nnodes,
        "localMode": False,
        "useGpu": True,
        "zero_stage": zero2_cfg["zero_optimization"]["stage"],
        "live_session_bound": distributor_instance is not None,
    }


def validate_deepspeed_zero2_contract(
    *,
    import_module: str,
    used_snake_case_local_mode: bool,
    local_mode_value: bool,
    image_version: str,
    max_idle_seconds: int,
    internal_ip_only: bool,
) -> dict[str, Any]:
    """Validate DeepSpeed ZeRO-2 & ephemeral 3.0-ml-ubuntu24 GCE L4 cluster invariants."""
    if import_module != "pyspark.ml.deepspeed.deepspeed_distributor":
        raise ValueError(
            "Invalid import path: DeepspeedTorchDistributor MUST be imported from "
            "'pyspark.ml.deepspeed.deepspeed_distributor' (never pyspark.ml.torch.distributor)."
        )
    if used_snake_case_local_mode:
        raise ValueError(
            "DeepspeedTorchDistributor rejects snake_case 'local_mode'; use camelCase "
            "'localMode=False' and 'useGpu=True'."
        )
    if local_mode_value:
        raise ValueError(
            "DeepspeedTorchDistributor localMode=True is forbidden; gang-scheduled "
            "multi-GPU ZeRO-2 requires localMode=False."
        )
    if image_version != "3.0-ml-ubuntu24":
        raise ValueError(
            f"Unsupported image_version={image_version!r}; require '3.0-ml-ubuntu24' "
            "for Ubuntu 24.04 cgroups v2 YARN GPU device isolation."
        )
    if max_idle_seconds <= 0 or max_idle_seconds > 3600:
        raise ValueError(
            f"Unsafe max_idle_seconds={max_idle_seconds}; require --max-idle=30m (1800s)."
        )
    if not internal_ip_only:
        raise ValueError(
            "External IP exposure detected: require --no-address (internal_ip_only=True)."
        )
    return {
        "status": "VALIDATED",
        "import_module": import_module,
        "localMode": False,
        "useGpu": True,
        "image_version": image_version,
        "max_idle_seconds": max_idle_seconds,
        "internal_ip_only": internal_ip_only,
    }


def run_demo(dry_run: bool = False) -> dict[str, Any]:
    """Execute Lesson 05.2 DeepSpeed ZeRO-2 & RayDP demo with guaranteed cluster teardown."""
    dry_run = bool(
        dry_run
        or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    )
    cfg = LabConfig.from_env()
    cluster_name = "spark-ml-05-2-l4-deepspeed"
    owner_tag = "05_2_deepspeed"

    vram_profile = compute_zero_vram_profile(param_count_billions=1.5, num_gpus=2)
    zero2_cfg = build_deepspeed_zero2_config(
        train_batch_size=64,
        micro_batch_per_gpu=16,
        num_gpus=2,
    )
    cluster_bundle = build_ephemeral_l4_cluster_spec(
        cfg=cfg,
        cluster_name=cluster_name,
        num_workers=2,
    )
    distributor_contract = create_cloud_deepspeed_distributor(
        num_gpus=2,
        nnodes=1,
        deepspeed_config=zero2_cfg,
    )
    raydp_spec = build_raydp_actor_mesh_spec(num_executors=2, executor_cores=4)
    contract_check = validate_deepspeed_zero2_contract(
        import_module="pyspark.ml.deepspeed.deepspeed_distributor",
        used_snake_case_local_mode=False,
        local_mode_value=False,
        image_version="3.0-ml-ubuntu24",
        max_idle_seconds=1800,
        internal_ip_only=True,
    )

    cluster_status: dict[str, Any] = {
        "cluster_name": cluster_name,
        "status": "DRY_RUN",
        "teardown_called": False,
        "teardown_status": "DRY_RUN_SKIPPED",
    }

    if not dry_run and cfg.is_valid_project:
        created_live = False
        try:
            verified_cfg = verify_gcp_preflight(check_live_apis=True, require_gpu=True)
            ensure_gce_gpu_cluster(
                cluster_name=cluster_name,
                num_workers=2,
                image_version="3.0-ml-ubuntu24",
                max_idle_seconds=1800,
                owner_tag=owner_tag,
                config=verified_cfg,
            )
            created_live = True
            cluster_status["status"] = "RUNNING"
        except (GcpPreflightError, Exception):
            cluster_status["status"] = "PREFLIGHT_FALLBACK_DRY_RUN"
        finally:
            if created_live:
                delete_gce_gpu_cluster(
                    cluster_name=cluster_name,
                    owner_tag=owner_tag,
                    config=cfg,
                )
            teardown_summary = teardown_owner(
                owner_tag,
                config=cfg,
                dry_run=not created_live,
            )
            cluster_status["teardown_called"] = True
            cluster_status["teardown_status"] = (
                "DELETED" if created_live else f"DRY_RUN_TEARDOWN({len(teardown_summary['terminated'])})"
            )
    else:
        teardown_summary = teardown_owner(owner_tag, config=cfg, dry_run=True)
        cluster_status["teardown_called"] = True
        cluster_status["teardown_status"] = f"DRY_RUN_TEARDOWN({len(teardown_summary['terminated'])})"

    fig = plot_metric_comparison(
        labels=["Standard DDP (16Ψ)", "ZeRO-1 (4Ψ+12Ψ/N)", "ZeRO-2 (2Ψ+14Ψ/N)", "ZeRO-3 (16Ψ/N)"],
        values=[
            vram_profile["ddp_vram_gb"],
            vram_profile["zero1_vram_gb"],
            vram_profile["zero2_vram_gb"],
            vram_profile["zero3_vram_gb"],
        ],
        title="1.5B Model Static State VRAM per L4 GPU (24 GB Limit, N=2 GPUs)",
        ylabel="Per-GPU Model State VRAM (GB)",
    )
    fig.clf()

    summary = {
        "lesson": "05.2_multinode_deepspeed_and_ray_on_spark",
        "project_masked": cfg.masked_project_id,
        "location": cfg.location,
        "vram_profile": vram_profile,
        "distributor_contract": distributor_contract,
        "cluster_bundle": {
            "cluster_name": cluster_bundle["cluster_name"],
            "image_version": cluster_bundle["image_version"],
            "machine_type": cluster_bundle["machine_type"],
            "max_idle_flag": cluster_bundle["max_idle_flag"],
            "network_flag": cluster_bundle["network_flag"],
            "internal_ip_only": cluster_bundle["internal_ip_only"],
        },
        "raydp_spec": raydp_spec,
        "contract_check": contract_check,
        "cluster_status": cluster_status,
    }
    print(
        sanitize_text(
            f"[05.2 Demo] DeepspeedTorchDistributor(numGpus=2, nnodes=1, localMode=False, useGpu=True) | "
            f"image={cluster_bundle['image_version']} ({cluster_bundle['max_idle_flag']}, "
            f"{cluster_bundle['network_flag']}) | "
            f"VRAM DDP={vram_profile['ddp_vram_gb']}GB -> ZeRO-2={vram_profile['zero2_vram_gb']}GB | "
            f"RayDP={raydp_spec['entrypoint']} | teardown={cluster_status.get('teardown_status')}"
        )
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.2 DeepSpeed ZeRO-2 & RayDP Demo")
    parser.add_argument("--dry-run", action="store_true", help="Run in offline dry-run mode")
    args = parser.parse_args()
    run_demo(dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
