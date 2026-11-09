"""Lesson 03.1 Exercise — Lightning Engine (`2.3` Premium `runtime=native`) & `run-nqe-tool` Qualification."""

from __future__ import annotations

from typing import Any

from spark_ml_lab import LabConfig


def build_validated_lightning_nqe_props(cfg: LabConfig, *, app_name: str = "m03-01-exercise") -> dict[str, str]:
    """TODO: Build Managed Spark `2.3` Premium Lightning Engine NQE properties via `spark_ml_lab`.

    Requirements:
    1. Call `build_spark_properties` with `runtime_version="2.3"` and `enable_lightning_nqe=True`.
    2. Confirm `dataproc.tier == "premium"`, `spark.dataproc.engine == "lightningEngine"`, and
       `spark.dataproc.lightningEngine.runtime == "native"`.
    """
    raise NotImplementedError(
        "TODO: Implement build_validated_lightning_nqe_props using spark_ml_lab.build_spark_properties "
        "with runtime_version='2.3' and enable_lightning_nqe=True."
    )


def filter_apps_recommended_for_boost(
    apps_tsv: str,
    *,
    min_supported_pct: float = 70.0,
    max_jni_transitions: int = 2,
) -> list[dict[str, Any]]:
    """TODO: Parse `AppsRecommendedForBoost.tsv` from `run-nqe-tool` and filter top candidates."""
    raise NotImplementedError(
        "TODO: Implement filter_apps_recommended_for_boost for run-nqe-tool AppsRecommendedForBoost.tsv."
    )


def main() -> None:
    cfg = LabConfig(project_id="my-project-id")
    props = build_validated_lightning_nqe_props(cfg)
    print(f"Configured {len(props)} Lightning Engine NQE properties.")


if __name__ == "__main__":
    main()
