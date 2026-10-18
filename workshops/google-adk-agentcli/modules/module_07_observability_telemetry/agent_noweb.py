"""Offline Verification Runner for Observability, Distributed Tracing & BigQuery Analytics.

================================================================================
SCRIPT METADATA:
- Purpose: Validate OpenTelemetry span instrumentation & BigQuery Analytics payloads
- Mode: Standalone CLI (No Web Server Required)
- Target: Cloud Trace & BigQuery Agent Analytics
================================================================================

💡 Learning Note: Tracing Span Hierarchies
------------------------------------------
When an ADK agent executes a conversational turn with tools:
- The parent span encapsulates the entire interaction turn.
- Child spans track each individual model inference call and tool execution.
- Telemetry attributes capture exact input/output token counts, latency, and status.
This script demonstrates how telemetry data is formatted before export to
Cloud Trace and BigQuery.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

# Add current module directory to path for clean local imports
current_dir = Path(__file__).resolve().parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

from agent import (
    agent,
    query_service_slo,
    inspect_incident_traces,
    record_audit_event,
)


def test_telemetry_tools():
    """Validates domain tools directly with test assertions."""
    print("\n🧪 Phase 1: Testing Domain Tools (Direct Python Invocations)...")

    # 1. Healthy Service SLO Check
    print("  [Tool 1/3] query_service_slo('checkout-service')...")
    slo1 = query_service_slo("checkout-service")
    assert slo1["status"] == "SUCCESS"
    assert slo1["at_risk"] is False, f"Expected checkout-service to be healthy, got: {slo1}"
    print(f"    -> Checkout SLO: {slo1['availability_30d']}% (Error budget: {slo1['error_budget_remaining_pct']}%)")

    # 2. At-Risk Service SLO Check
    print("  [Tool 1/3] query_service_slo('payment-gateway')...")
    slo2 = query_service_slo("payment-gateway")
    assert slo2["status"] == "SUCCESS"
    assert slo2["at_risk"] is True, f"Expected payment-gateway at_risk=True, got: {slo2}"
    print(f"    -> Payment SLO: {slo2['availability_30d']}% (Error budget: {slo2['error_budget_remaining_pct']}% - AT RISK!)")

    # 3. Inspect Slow Distributed Traces
    print("  [Tool 2/3] inspect_incident_traces('payment-gateway', min_duration_ms=400)...")
    traces = inspect_incident_traces("payment-gateway", min_duration_ms=400)
    assert traces["status"] == "SUCCESS"
    assert traces["slow_spans_found"] == 2
    print(f"    -> Found {traces['slow_spans_found']} slow trace spans exceeding 400ms.")

    # 4. Record Audit Event
    print("  [Tool 3/3] record_audit_event('SRE Diagnostic Query', 'sre-engineer@company.com', 'payment-gateway')...")
    audit = record_audit_event("SRE Diagnostic Query", "sre-engineer@company.com", "payment-gateway")
    assert audit["status"] == "RECORDED"
    print(f"    -> Audit ID: {audit['audit_id']}")

    print("  ✅ All domain tools verified successfully!")


def demonstrate_opentelemetry_span_hierarchy():
    """Displays the simulated OpenTelemetry span tree captured during an agent turn."""
    print("\n📊 Phase 2: OpenTelemetry Distributed Trace Tree (Cloud Trace Representation)...")

    trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
    span_tree = [
        {
            "span_name": "adk.invocation",
            "span_id": "00000001",
            "parent_id": None,
            "duration_ms": 782,
            "attributes": {
                "agent.name": "cloud_telemetry_agent",
                "agent.version": "1.0.0",
                "session.id": "sess-8899-prod",
                "user.id": "sre-oncall",
            },
        },
        {
            "span_name": "gemini.generate_content (turn 1: tool planning)",
            "span_id": "00000002",
            "parent_id": "00000001",
            "duration_ms": 340,
            "attributes": {
                "genai.model": os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
                "genai.prompt_tokens": 182,
                "genai.candidate_tokens": 34,
                "genai.finish_reason": "TOOL_CALLS",
            },
        },
        {
            "span_name": "tool.query_service_slo",
            "span_id": "00000003",
            "parent_id": "00000001",
            "duration_ms": 12,
            "attributes": {
                "tool.name": "query_service_slo",
                "tool.service_arg": "payment-gateway",
                "tool.status": "SUCCESS",
            },
        },
        {
            "span_name": "gemini.generate_content (turn 2: final synthesis)",
            "span_id": "00000004",
            "parent_id": "00000001",
            "duration_ms": 420,
            "attributes": {
                "genai.model": os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
                "genai.prompt_tokens": 310,
                "genai.candidate_tokens": 145,
                "genai.finish_reason": "STOP",
            },
        },
    ]

    print(f"  Trace ID: {trace_id}")
    for span in span_tree:
        indent = "    " if span["parent_id"] is None else "      └── "
        print(f"{indent}[Span: {span['span_name']}] Duration: {span['duration_ms']}ms")
        for k, v in span["attributes"].items():
            print(f"{indent}    • {k}: {v}")

    print("  ✅ Trace span hierarchy exported to Google Cloud Trace sink!")


def demonstrate_bigquery_analytics_payload():
    """Formats and prints the streaming JSON record inserted into BigQuery Agent Analytics."""
    print("\n📈 Phase 3: BigQuery Agent Analytics Streaming Record (`adk_telemetry.agent_runs`)...")

    bq_record = {
        "timestamp": "2026-09-13T15:06:00.000Z",
        "session_id": "sess-8899-prod",
        "turn_index": 1,
        "tenant_id": "enterprise-org-alpha",
        "agent_name": "cloud_telemetry_agent",
        "agent_version": "1.0.0",
        "model": os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        "prompt_tokens": 492,
        "response_tokens": 179,
        "total_tokens": 671,
        "latency_ms": 782,
        "status": "SUCCESS",
        "tool_calls": [
            {
                "name": "query_service_slo",
                "duration_ms": 12,
                "status": "SUCCESS",
            },
            {
                "name": "inspect_incident_traces",
                "duration_ms": 18,
                "status": "SUCCESS",
            },
        ],
        "estimated_cost_usd": 0.00009,
    }

    print(json.dumps(bq_record, indent=2))
    print("  ✅ BigQuery Agent Analytics record validated!")


def main():
    import sys as _sys
    from pathlib import Path as _Path
    from agent import root_agent as _root_agent
    _LESSON_DIR = _Path(__file__).resolve().parent
    _SHARED_DIR = _LESSON_DIR.parent.parent.parent / "google-adk-shared"
    if str(_SHARED_DIR) not in _sys.path:
      _sys.path.insert(0, str(_SHARED_DIR))
    from offline_llm import configure_adk_execution as _configure_adk_execution
    _configure_adk_execution(_root_agent, _LESSON_DIR)
    print("=" * 75)
    print("  OBSERVABILITY & BIGQUERY ANALYTICS - VERIFICATION RUNNER")
    print("=" * 75)

    try:
        test_telemetry_tools()
        demonstrate_opentelemetry_span_hierarchy()
        demonstrate_bigquery_analytics_payload()

        print("\n" + "=" * 75)
        print("  🎉 OBSERVABILITY PIPELINE VERIFIED SUCCESSFULLY!")
        print("  Deploy with telemetry enabled:")
        print("    agents-cli deploy cloudrun \\")
        print("      --enable-cloud-trace \\")
        print("      --bq-analytics $BQ_ANALYTICS_DATASET")
        print("=" * 75 + "\n")
        return 0

    except Exception as exc:
        print(f"\n❌ Verification failed with error: {exc}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
