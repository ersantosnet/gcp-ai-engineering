"""Lesson 03.3 Exercise — Google Axion ARM (`c4a`), Serverless Autotuning, `venv-pack` & DWS FinOps."""

from __future__ import annotations

from typing import Any

from spark_ml_lab import LabConfig


def build_finops_serverless_batch_spec(
    cfg: LabConfig,
    *,
    batch_id: str = "m03-03-finops-exercise",
    executor_machine_type: str = "c4a-standard-8",
    dws_allocation_timeout: str = "1800s",
    autotuning_scenarios: tuple[str, ...] = ("SCALING", "BROADCAST_HASH_JOIN", "MEMORY"),
) -> dict[str, Any]:
    """TODO: Build a FinOps-optimized Serverless Batch spec using `build_serverless_batch_spec`.

    Requirements:
    1. Configure Google Axion ARM64 machine types (`c4a-standard-4` driver and `c4a-standard-8`
       executor).
    2. Attach a `venv-pack` archive URI (`#environment`) so `spark.pyspark.python` resolves to
       `./environment/bin/python`.
    3. Enable Dynamic Workload Scheduler (DWS) Flex Start (`enable_dws_flex_start=True`) with
       validated `dws_allocation_timeout="1800s"` (`allocationTimeout`).
    4. Populate `autotuning_config.scenarios` (`SCALING`, `BROADCAST_HASH_JOIN`, `MEMORY`).
    """
    raise NotImplementedError(
        "TODO: Implement build_finops_serverless_batch_spec with c4a Axion ARM, autotuning, "
        "venv-pack archive, and DWS allocationTimeout."
    )


def main() -> None:
    cfg = LabConfig(project_id="my-project-id")
    spec = build_finops_serverless_batch_spec(cfg)
    print(f"Configured FinOps batch spec: {spec['batch_id']}")


if __name__ == "__main__":
    main()
