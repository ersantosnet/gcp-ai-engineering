"""Lesson 06.1 Exercise — Spark 4.x VariantType RAG ETL, Cloud DLP (dlp_v2) & Regional Model Armor."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from spark_ml_lab import LabConfig

if TYPE_CHECKING:
    from pyspark.sql import Column


def extract_variant_telemetry_fields(raw_json_col: str = "raw_json") -> dict[str, Column]:
    """TODO: Build Spark 4.x `VariantType` expressions using `try_parse_json` and `try_variant_get`.

    Requirements:
    1. Parse `raw_json_col` into a binary `VariantType` expression via `F.try_parse_json`.
    2. Extract `$.incident_id` (`STRING`), `$.severity` (`STRING`), `$.metrics.p99_latency_ms` (`DOUBLE`),
       and `$.operator_note` (`STRING`) via `F.try_variant_get` so schema-drifting values return `NULL`
       instead of raising an ANSI cast error.
    """
    raise NotImplementedError(
        "TODO: Implement extract_variant_telemetry_fields using F.try_parse_json and F.try_variant_get."
    )


def build_regional_model_armor_endpoint(location: str = "us-central1") -> str:
    """TODO: Return the regional Model Armor API endpoint (`modelarmor.{location}.rep.googleapis.com`)."""
    raise NotImplementedError(
        "TODO: Implement build_regional_model_armor_endpoint returning "
        "'modelarmor.{location}.rep.googleapis.com'."
    )


def run_dlp_then_model_armor_pipeline(
    raw_notes: list[str],
    severities: list[str],
    cfg: LabConfig,
) -> dict[str, Any]:
    """TODO: Execute Gate 1 Cloud DLP (`dlp_v2` `deidentify_content`) BEFORE Gate 2 Regional Model Armor.

    Requirements:
    1. Redact PII (`EMAIL_ADDRESS`, `PHONE_NUMBER`, `US_SOCIAL_SECURITY_NUMBER`) via Cloud DLP first.
    2. Screen redacted prompts via regional Model Armor (`sanitize_user_prompt`) at
       `modelarmor.us-central1.rep.googleapis.com` before routing to `gemini-3.5-flash-lite` or
       `gemini-3.8-flash`.
    3. Verify that `model_armor_config` and `safety_settings` are never passed simultaneously.
    """
    raise NotImplementedError(
        "TODO: Implement run_dlp_then_model_armor_pipeline enforcing Cloud DLP before Regional Model Armor."
    )


def main() -> None:
    cfg = LabConfig(project_id="my-project-id")
    endpoint = build_regional_model_armor_endpoint(cfg.location)
    print(f"Configured regional Model Armor endpoint: {endpoint}")


if __name__ == "__main__":
    main()
