# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson 5.2: ADK 2.15 Cloud Trace, `AutoTracingPlugin`, and `agent_events` SQL."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.offline import activate_offline_mode, is_offline_mode
from google.adk.plugins import AutoTracingPlugin
from google.adk.plugins.bigquery_agent_analytics_plugin import BigQueryLoggerConfig
from google.adk.telemetry import TelemetryConfig

LESSON_DIR = Path(__file__).resolve().parent
SQL_PATH = LESSON_DIR / "bigquery_queries.sql"
_TRACE_ID_RE = re.compile(r"^[0-9a-fA-F]{32}$")
_LEGACY_TABLE_TOKEN = "agent" + "_runs"


def build_privacy_telemetry_config(
    *,
    capture_prompts: bool = False,
    gcs_bucket_name: str | None = None,
) -> dict[str, Any]:
    """Construct privacy-first ADK 2.15 telemetry env vars, `TelemetryConfig`, and `BigQueryLoggerConfig`."""
    capture_str = "true" if capture_prompts else "false"
    otel_mode = "SPAN_AND_EVENT" if capture_prompts else "NO_CONTENT"

    bq_kwargs: dict[str, Any] = {
        "table_id": "agent_events",
        "create_views": True,
        "enable_otel_correlation": True,
        "gcs_bucket_name": gcs_bucket_name,
    }
    # Instantiate real ADK 2.15 config classes to prove schema compatibility
    _bq_cfg = BigQueryLoggerConfig(**bq_kwargs)
    _tel_cfg = TelemetryConfig(genai_semconv_stability_opt_in="experimental")
    _auto_trace = AutoTracingPlugin()

    return {
        "env": {
            "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS": capture_str,
            "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": otel_mode,
            "GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY": "true",
        },
        "bq_logger_config": {
            "table_id": _bq_cfg.table_id,
            "create_views": _bq_cfg.create_views,
            "enable_otel_correlation": _bq_cfg.enable_otel_correlation,
            "gcs_bucket_name": _bq_cfg.gcs_bucket_name,
        },
        "telemetry_config": {
            "genai_semconv_stability_opt_in": _tel_cfg.genai_semconv_stability_opt_in,
            "plugin_name": _auto_trace.name,
        },
        "otel_deploy_flag": "--otel_to_cloud",
        "adk_215_span_names": [
            "invocation",
            "invoke_agent",
            "generate_content",
            "execute_tool",
            "invoke_node",
        ],
    }


def format_cloud_trace_url(project_id: str, trace_id: str) -> str:
    """Build a Cloud Trace Explorer deep link for a valid 32-hex-character `trace_id`."""
    clean_proj = project_id.strip()
    clean_trace = trace_id.strip().lower()
    if not clean_proj:
        raise ValueError("project_id must be non-empty.")
    if not _TRACE_ID_RE.match(clean_trace):
        raise ValueError(f"trace_id must be a 32-character hex OpenTelemetry ID (got {trace_id!r}).")
    return f"https://console.cloud.google.com/traces/explorer;traceId={clean_trace}?project={clean_proj}"


def audit_agent_events_sql(sql_text: str) -> list[str]:
    """Verify `bigquery_queries.sql` targets `agent_events`, extracts JSON latency, and avoids `GROUP BY latency_ms`."""
    errors: list[str] = []
    executable_sql = "\n".join(
        line.split("--", 1)[0] for line in sql_text.splitlines()
    )
    if _LEGACY_TABLE_TOKEN in sql_text:
        errors.append("SQL references fictional legacy table instead of 'agent_events'.")
    if "agent_events" not in executable_sql:
        errors.append("SQL must query 'agent_events'.")
    if "APPROX_QUANTILES" not in executable_sql.upper():
        errors.append("SQL must compute P50/P95/P99 latency with APPROX_QUANTILES.")
    if "JSON_VALUE(latency_ms, '$.total_ms')" not in executable_sql:
        errors.append("SQL must extract JSON_VALUE(latency_ms, '$.total_ms') as FLOAT64.")
    if re.search(r"\bGROUP\s++BY\s++(?:(?!\bGROUP\s++BY\b)[^\n;])*\blatency_ms\b", executable_sql, re.IGNORECASE):
        errors.append("SQL must never GROUP BY JSON-typed latency_ms.")
    return errors


def run_checks(*, offline: bool = True) -> None:
    """Verify telemetry config, Cloud Trace URL formatting, and `bigquery_queries.sql`."""
    if offline:
        activate_offline_mode(True)

    cfg = build_privacy_telemetry_config(capture_prompts=False)
    assert cfg["env"]["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"] == "false"
    assert cfg["env"]["OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT"] == "NO_CONTENT"
    assert cfg["bq_logger_config"]["table_id"] == "agent_events"
    assert cfg["bq_logger_config"]["enable_otel_correlation"] is True
    assert cfg["otel_deploy_flag"] == "--otel_to_cloud"
    assert "invoke_agent" in cfg["adk_215_span_names"]

    url = format_cloud_trace_url("my-project-id", "4bf92f3577b34da6a3ce929d0e0e4736")
    assert url == "https://console.cloud.google.com/traces/explorer;traceId=4bf92f3577b34da6a3ce929d0e0e4736?project=my-project-id"

    try:
        format_cloud_trace_url("my-project-id", "not-hex")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for invalid trace_id")

    sql_errors = audit_agent_events_sql(SQL_PATH.read_text(encoding="utf-8"))
    assert sql_errors == [], f"bigquery_queries.sql failed audit: {sql_errors}"

    print("[PASS] l05_2_observability_trace_and_bigquery_analytics solution checks verified.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify lesson reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
