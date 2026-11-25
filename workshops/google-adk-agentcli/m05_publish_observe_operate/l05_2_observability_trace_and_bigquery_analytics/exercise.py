# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise 5.2: Privacy-first OpenTelemetry config and Cloud Trace URL formatting."""

from __future__ import annotations

from typing import Any


def build_privacy_telemetry_config(
    *,
    capture_prompts: bool = False,
    gcs_bucket_name: str | None = None,
) -> dict[str, Any]:
    """Return privacy-first ADK 2.15 telemetry env vars, `TelemetryConfig` kwargs, and `BigQueryLoggerConfig` kwargs.

    Requirements:
      1. `env`: `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` = `"false"` when `capture_prompts=False`,
         `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` = `"NO_CONTENT"` when `capture_prompts=False`.
      2. `bq_logger_config`: `table_id="agent_events"`, `create_views=True`,
         `enable_otel_correlation=True`, `gcs_bucket_name=gcs_bucket_name`.
      3. `otel_deploy_flag`: `"--otel_to_cloud"` (never deprecated underscore trace flags).
      4. `adk_215_span_names`: `["invocation", "invoke_agent", "generate_content", "execute_tool", "invoke_node"]`.
    """
    raise NotImplementedError(
        "Implement build_privacy_telemetry_config() in exercise.py (see solution.py for reference)."
    )


def format_cloud_trace_url(project_id: str, trace_id: str) -> str:
    """Format a Cloud Trace Explorer deep link for a 32-hex-character OpenTelemetry `trace_id`."""
    raise NotImplementedError(
        "Implement format_cloud_trace_url() in exercise.py (see solution.py for reference)."
    )


def run_checks() -> None:
    """Verify privacy-first telemetry config and Cloud Trace URL formatter."""
    cfg = build_privacy_telemetry_config(capture_prompts=False)
    assert cfg["env"]["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"] == "false"
    assert cfg["bq_logger_config"]["table_id"] == "agent_events"
    assert cfg["bq_logger_config"]["enable_otel_correlation"] is True
    url = format_cloud_trace_url("my-project-id", "4bf92f3577b34da6a3ce929d0e0e4736")
    assert url.startswith("https://console.cloud.google.com/traces/explorer;traceId=")


if __name__ == "__main__":
    run_checks()
