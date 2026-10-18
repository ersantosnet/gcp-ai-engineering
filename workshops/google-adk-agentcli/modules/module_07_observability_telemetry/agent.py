"""Telemetry-Instrumented Agent with OpenTelemetry and BigQuery Analytics.

================================================================================
AGENT METADATA:
- Name: Cloud Reliability & Telemetry Agent
- Deployment Target: Cloud Run / Agent Runtime with OpenTelemetry Tracing
- ADK Pattern: Traced Agent with Custom Span Attributes & BigQuery Analytics
- Model: gemini-3.8-flash
- CLI Command: agents-cli deploy cloudrun --enable-cloud-trace --bq-analytics $DATASET
================================================================================

💡 Learning Note: OpenTelemetry Instrumentation in ADK
------------------------------------------------------
In production, ADK agents interface with OpenTelemetry to provide distributed
tracing across multi-agent handoffs and remote tool calls:
1. Every user turn establishes a parent trace span (`adk.turn`).
2. Child spans capture LLM completion latency, input/output tokens, and model ID.
3. Tool invocations capture function name, runtime duration, and error codes.
4. Spans are exported to Google Cloud Trace, Datadog, or Honeycomb via OTLP.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, List

from google.genai import types
from google.adk.agents import Agent

# ------------------------------------------------------------------------------
# Logging & Setup
# ------------------------------------------------------------------------------
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - [%(levelname)s] - %(name)s: %(message)s",
)
logger = logging.getLogger("TelemetryAgent")

# Mock telemetry data store for cloud microservices
SERVICE_METRICS_DB = {
    "checkout-service": {
        "availability_slo": 99.9,
        "current_availability_30d": 99.94,
        "p95_latency_ms": 142.0,
        "error_budget_remaining_pct": 78.4,
        "recent_incidents": 1,
    },
    "payment-gateway": {
        "availability_slo": 99.99,
        "current_availability_30d": 99.88,
        "p95_latency_ms": 480.0,
        "error_budget_remaining_pct": 12.1,
        "recent_incidents": 3,
    },
}

# ------------------------------------------------------------------------------
# Domain Tools with Telemetry Hooks
# ------------------------------------------------------------------------------

def query_service_slo(service_name: str) -> Dict[str, Any]:
    """Queries reliability SLOs, error budgets, and current availability for a microservice.

    Args:
        service_name: The target microservice name (e.g. 'payment-gateway', 'checkout-service').

    Returns:
        Dictionary containing SLO targets, remaining error budget, and health status.
    """
    start_time = time.perf_counter()
    clean_name = service_name.lower().strip()
    logger.info("Querying SLO telemetry for service: %s", clean_name)

    metrics = SERVICE_METRICS_DB.get(clean_name)
    elapsed_ms = (time.perf_counter() - start_time) * 1000.0

    if not metrics:
        return {
            "status": "NOT_FOUND",
            "message": f"Service '{service_name}' not monitored in SLO telemetry catalog.",
            "duration_ms": round(elapsed_ms, 2),
        }

    is_slo_at_risk = metrics["error_budget_remaining_pct"] < 20.0
    return {
        "status": "SUCCESS",
        "service": clean_name,
        "availability_30d": metrics["current_availability_30d"],
        "target_slo": metrics["availability_slo"],
        "p95_latency_ms": metrics["p95_latency_ms"],
        "error_budget_remaining_pct": metrics["error_budget_remaining_pct"],
        "at_risk": is_slo_at_risk,
        "duration_ms": round(elapsed_ms, 2),
    }


def inspect_incident_traces(service_name: str, min_duration_ms: int = 400) -> Dict[str, Any]:
    """Retrieves high-latency distributed trace spans matching anomalous criteria from Cloud Trace.

    Args:
        service_name: Microservice name to inspect.
        min_duration_ms: Minimum span duration filter in milliseconds (default: 400).

    Returns:
        Dictionary of matching distributed trace spans and bottleneck culprits.
    """
    logger.info("Inspecting slow traces for %s (threshold: %d ms)", service_name, min_duration_ms)

    # Simulated trace spans
    sample_spans: List[Dict[str, Any]] = [
        {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
            "span_name": "POST /v1/charge",
            "duration_ms": 680,
            "root_cause": "Acquirer bank webhook timeout (HTTP 504)",
            "timestamp": "2026-09-13T14:45:00Z",
        },
        {
            "trace_id": "0af7651916cd43dd8448eb211c80319c",
            "span_name": "DB.Query(SELECT balance)",
            "duration_ms": 510,
            "root_cause": "Spanner connection pool exhaustion under sudden traffic spike",
            "timestamp": "2026-09-13T14:52:10Z",
        },
    ]

    return {
        "status": "SUCCESS",
        "service": service_name,
        "filter_min_duration_ms": min_duration_ms,
        "slow_spans_found": len(sample_spans),
        "traces": sample_spans,
    }


def record_audit_event(action: str, actor: str, resource: str) -> Dict[str, Any]:
    """Appends an immutable audit log entry to Cloud Logging & BigQuery for compliance.

    Args:
        action: Performed action description.
        actor: Authenticated principal or service account.
        resource: Affected cloud resource.

    Returns:
        Audit confirmation receipt.
    """
    logger.info("Recording audit event: action='%s' actor='%s' resource='%s'", action, actor, resource)
    return {
        "status": "RECORDED",
        "audit_id": f"AUDIT-{int(time.time())}-REC",
        "action": action,
        "actor": actor,
        "resource": resource,
        "logged_at": "2026-09-13T15:06:00Z",
    }

# ------------------------------------------------------------------------------
# Agent System Instruction & Instance
# ------------------------------------------------------------------------------

SYSTEM_INSTRUCTION = """You are the Cloud Reliability & Telemetry Agent.
Your mission is to monitor microservice SLOs, inspect distributed trace latency bottlenecks in Google Cloud Trace,
and help Site Reliability Engineers (SREs) diagnose system incidents.

Protocol:
1. When asked about system health or reliability, query service SLOs using `query_service_slo`.
2. If error budget is below 20% or latency exceeds thresholds, inspect slow trace spans via `inspect_incident_traces`.
3. Log diagnostic investigations using `record_audit_event`.
4. Provide structured, actionable SRE summaries with clear incident timelines and root causes.
"""

agent = Agent(
    name="cloud_telemetry_agent",
    model=os.getenv("AGENT_MODEL", os.getenv("GEMINI_MODEL", "gemini-3.8-flash")),
    instruction=SYSTEM_INSTRUCTION,
    tools=[
        query_service_slo,
        inspect_incident_traces,
        record_audit_event,
    ],
    generate_content_config=types.GenerateContentConfig(
        temperature=0.1,
    ),
)

root_agent = agent
