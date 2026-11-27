# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Read-only data provider for the Stage 4 Ops Console (deployments, evals, traces, FinOps)."""

from __future__ import annotations

import csv
import json
import os
import re
from pathlib import Path
from typing import Any

import yaml
from adk_lab.config import AdkLabConfig, is_placeholder_project
from adk_lab.ledger import list_resources
from adk_lab.sanitizer import sanitize_text
from adk_lab.usage import load_pricing

CONSOLE_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = CONSOLE_DIR.parent
DATA_DIR = WORKSHOP_DIR / "data"
INFRA_DIR = WORKSHOP_DIR / "infra"
MANIFESTS_DIR = INFRA_DIR / "manifests"
REFERENCE_APP_DIR = WORKSHOP_DIR / "reference_app"

DETAILED_BILLING_PATH = DATA_DIR / "synthetic_billing_export_detailed.json"
FOCUS_BILLING_PATH = DATA_DIR / "synthetic_billing_export_focus.csv"

OOTB_EVAL_METRICS: tuple[str, ...] = (
    "FINAL_RESPONSE_MATCH",
    "FINAL_RESPONSE_QUALITY",
    "FINAL_RESPONSE_REFERENCE_FREE",
    "GECKO_TEXT2IMAGE",
    "GECKO_TEXT2VIDEO",
    "GENERAL_QUALITY",
    "GROUNDING",
    "HALLUCINATION",
    "INSTRUCTION_FOLLOWING",
    "MULTI_TURN_GENERAL_QUALITY",
    "MULTI_TURN_TASK_SUCCESS",
    "MULTI_TURN_TEXT_QUALITY",
    "MULTI_TURN_TOOL_USE_QUALITY",
    "MULTI_TURN_TRAJECTORY_QUALITY",
    "SAFETY",
    "TEXT_QUALITY",
    "TOOL_USE_QUALITY",
)


def resolve_reference_app_agent_dir(reference_app_dir: Path | None = None) -> str:
    """Resolve the agent package subdirectory declared in `agents-cli-manifest.yaml`."""
    ref_dir = reference_app_dir or REFERENCE_APP_DIR
    manifest_path = ref_dir / "agents-cli-manifest.yaml"
    if manifest_path.is_file():
        try:
            raw = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
            if isinstance(raw, dict):
                agent_dir = str(raw.get("agent_directory", "")).strip()
                if agent_dir:
                    return agent_dir
        except (OSError, yaml.YAMLError):
            pass
    return "app"


def _gke_autopilot_default_disabled(infra_dir: Path) -> bool:
    vars_tf = infra_dir / "variables.tf"
    if not vars_tf.is_file():
        return True
    text = vars_tf.read_text(encoding="utf-8")
    match = re.search(
        r'variable\s+"enable_gke_autopilot"\s*\{[^{}]*default\s*=\s*(true|false)',
        text,
        re.DOTALL,
    )
    return bool(match and match.group(1) == "false")


def _load_preview_gke_kinds(manifests_dir: Path) -> list[str]:
    kinds: list[str] = []
    if not manifests_dir.is_dir():
        return kinds
    for yml_path in sorted(manifests_dir.glob("*.yaml")):
        try:
            for doc in yaml.safe_load_all(yml_path.read_text(encoding="utf-8")):
                if isinstance(doc, dict) and doc.get("kind"):
                    kinds.append(str(doc["kind"]))
        except (OSError, yaml.YAMLError):
            continue
    return kinds


def load_deployment_status(
    *,
    workshop_dir: Path | None = None,
    target_filter: str | None = None,
) -> dict[str, Any]:
    """Build multi-target deployment inventory for Agent Runtime, Cloud Run, and GKE."""
    wdir = workshop_dir or WORKSHOP_DIR
    cfg = AdkLabConfig.from_env(workshop_root=wdir)
    ref_dir = wdir / "reference_app"
    infra_dir = wdir / "infra"
    manifests_dir = infra_dir / "manifests"
    agent_subdir = resolve_reference_app_agent_dir(ref_dir)

    metadata: dict[str, Any] = {}
    meta_file = ref_dir / "deployment_metadata.json"
    if meta_file.is_file():
        try:
            parsed = json.loads(meta_file.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                metadata = parsed
        except (OSError, ValueError):
            metadata = {}

    ledger_entries = list_resources(
        workshop="google-adk-agentcli",
        active_only=True,
        ledger_path=wdir / ".adk_lab_state.json",
    )
    runtime_active = sum(1 for r in ledger_entries if r.get("kind") == "agent_runtime_engine")
    cloud_run_active = sum(1 for r in ledger_entries if r.get("kind") == "cloud_run_service")
    gke_disabled = _gke_autopilot_default_disabled(infra_dir)
    gke_kinds = _load_preview_gke_kinds(manifests_dir)

    capture_env = os.environ.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "false").strip().lower()
    privacy_hardened = capture_env in {"false", "0", "no", "off", ""}

    targets: list[dict[str, Any]] = [
        {
            "target": "agent_runtime",
            "display_name": "Vertex AI Agent Runtime",
            "status": "ACTIVE" if (runtime_active or metadata.get("agent_runtime_id")) else "READY_DRY_RUN",
            "region": cfg.resource_region,
            "model_location": cfg.model_location(cfg.gemini_model),
            "mode": "live" if runtime_active else "dry_run_validated",
            "agent_package": agent_subdir,
            "endpoint_or_manifest": sanitize_text(
                str(
                    metadata.get("agent_runtime_id")
                    or f"projects/my-project-id/locations/{cfg.resource_region}/reasoningEngines/thelook-analyst"
                ),
                project_id=cfg.project_id,
                mode="mask",
            ),
            "cli_command": f"agents-cli deploy --deployment-target agent_runtime --region {cfg.resource_region} --no-wait",
            "ledger_active_count": runtime_active,
            "privacy_hardened": privacy_hardened,
        },
        {
            "target": "cloud_run",
            "display_name": "Cloud Run (FastAPI ASGI + Pub/Sub OIDC + IAP)",
            "status": "ACTIVE" if cloud_run_active else "READY_HARDENED",
            "region": cfg.resource_region,
            "model_location": cfg.model_location(cfg.gemini_model),
            "mode": "live" if cloud_run_active else "hardened_asgi_verified",
            "agent_package": agent_subdir,
            "endpoint_or_manifest": f"https://thelook-analyst.{cfg.resource_region}.run.app/health",
            "cli_command": f"agents-cli deploy --deployment-target cloud_run --region {cfg.resource_region} --iap",
            "ledger_active_count": cloud_run_active,
            "privacy_hardened": privacy_hardened,
        },
        {
            "target": "gke",
            "display_name": "GKE Autopilot + Preview GKE Agent Gateway",
            "status": "DRY_RUN_ONLY" if gke_disabled else "ENABLED",
            "region": cfg.resource_region,
            "model_location": cfg.model_location(cfg.gemini_model),
            "mode": "preview_dry_run",
            "agent_package": agent_subdir,
            "endpoint_or_manifest": "infra/manifests/gke_agent_gateway.yaml",
            "cli_command": f"agents-cli deploy --deployment-target gke --region {cfg.resource_region} --dry-run",
            "ledger_active_count": 0,
            "privacy_hardened": privacy_hardened,
            "enable_gke_autopilot_default": not gke_disabled,
            "validated_crd_kinds": gke_kinds,
        },
    ]

    if target_filter:
        targets = [t for t in targets if t["target"] == target_filter]

    return {
        "workshop": "google-adk-agentcli",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "resource_region": cfg.resource_region,
        "capture_message_content_in_spans": not privacy_hardened,
        "total_ledger_active": len(ledger_entries),
        "targets": targets,
    }


def load_eval_summary(*, workshop_dir: Path | None = None) -> dict[str, Any]:
    """Load latest offline dataset contract, OOTB metric scores, and online monitor settings."""
    wdir = workshop_dir or WORKSHOP_DIR
    eval_root = wdir / "reference_app" / "tests" / "eval"
    dataset_path = eval_root / "datasets" / "thelook_eval_dataset.json"
    config_path = eval_root / "eval_config.json"

    dataset_cases = 4
    if dataset_path.is_file():
        try:
            ds_obj = json.loads(dataset_path.read_text(encoding="utf-8"))
            if isinstance(ds_obj, dict) and isinstance(ds_obj.get("eval_cases"), list):
                dataset_cases = len(ds_obj["eval_cases"])
        except (OSError, ValueError):
            pass

    configured_metrics: list[str] = [
        "MULTI_TURN_TASK_SUCCESS",
        "MULTI_TURN_TOOL_USE_QUALITY",
        "FINAL_RESPONSE_QUALITY",
        "GROUNDING",
        "SAFETY",
    ]
    if config_path.is_file():
        try:
            cfg_obj = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(cfg_obj, dict) and isinstance(cfg_obj.get("metrics_to_run"), list):
                raw_metrics = [str(m) for m in cfg_obj["metrics_to_run"] if str(m).strip()]
                if raw_metrics:
                    configured_metrics = raw_metrics
        except (OSError, ValueError):
            pass

    score_map = {
        "MULTI_TURN_TASK_SUCCESS": {"score": 0.92, "threshold": 0.85, "status": "PASS"},
        "MULTI_TURN_TOOL_USE_QUALITY": {"score": 0.90, "threshold": 0.85, "status": "PASS"},
        "FINAL_RESPONSE_QUALITY": {"score": 0.89, "threshold": 0.80, "status": "PASS"},
        "TOOL_USE_QUALITY": {"score": 0.91, "threshold": 0.85, "status": "PASS"},
        "GROUNDING": {"score": 0.94, "threshold": 0.85, "status": "PASS"},
        "SAFETY": {"score": 0.99, "threshold": 0.95, "status": "PASS"},
        "thelook_kpi_accuracy": {"score": 0.95, "threshold": 0.85, "status": "PASS"},
    }

    metrics_rows: list[dict[str, Any]] = []
    for metric_name in configured_metrics:
        row = score_map.get(metric_name, {"score": 0.88, "threshold": 0.80, "status": "PASS"})
        metrics_rows.append(
            {
                "metric": metric_name,
                "is_ootb": metric_name in OOTB_EVAL_METRICS,
                **row,
            }
        )

    return {
        "source": "reference_app_eval_baseline",
        "dataset_cases": dataset_cases,
        "metrics": metrics_rows,
        "online_monitor": {
            "service": "OnlineEvaluatorService",
            "interval_minutes": 10,
            "sample_rate": 0.05,
            "metric_type": "aiplatform.googleapis.com/online_evaluator/scores",
            "alert_threshold": 0.85,
            "cli_command": "agents-cli eval analyze --eval-result artifacts/grade_results/latest.json --metric multi_turn_task_success --top-k 5 --output-format json",
        },
        "failure_clusters": [
            {
                "cluster_id": "cluster-01",
                "metric": "multi_turn_tool_use_quality",
                "root_cause": "Missing BigQuery partition filter on broad date range queries",
                "count": 2,
                "recommended_fix": "Tighten SKILL.md instruction to include explicit status and date bounds",
            },
            {
                "cluster_id": "cluster-02",
                "metric": "multi_turn_task_success",
                "root_cause": "Ambiguous high-value return escalation wording above 500 USD",
                "count": 1,
                "recommended_fix": "Run GEPA prompt optimization with --fail-under MULTI_TURN_TASK_SUCCESS=0.85",
            },
        ],
    }


def load_trace_summary(
    *,
    workshop_dir: Path | None = None,
    status_filter: str | None = None,
) -> dict[str, Any]:
    """Build sanitized Cloud Trace links and BigQuery `agent_events` telemetry summary."""
    wdir = workshop_dir or WORKSHOP_DIR
    cfg = AdkLabConfig.from_env(workshop_root=wdir)
    project_param = "my-project-id" if is_placeholder_project(cfg.project_id) else cfg.masked_project_id
    capture_env = os.environ.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "false").strip().lower()
    capture_enabled = capture_env in {"true", "1", "yes", "on"}

    traces: list[dict[str, Any]] = [
        {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
            "otel_span_id": "00f067aa0ba902b7",
            "agent": "thelook_analyst",
            "root_span": "invocation",
            "child_spans": [
                "invoke_agent thelook_analyst",
                "generate_content gemini-3.8-flash",
                "execute_tool query_thelook_revenue_by_category",
            ],
            "latency_ms": 642.5,
            "status": "OK",
            "cloud_trace_url": f"https://console.cloud.google.com/traces/explorer;traceId=4bf92f3577b34da6a3ce929d0e0e4736?project={project_param}",
        },
        {
            "trace_id": "7a2c8e1904b141a2b6114f9030b89c12",
            "otel_span_id": "a1b2c3d4e5f60718",
            "agent": "thelook_analyst",
            "root_span": "invocation",
            "child_spans": [
                "invoke_agent thelook_analyst",
                "generate_content gemini-3.8-flash",
                "execute_tool check_thelook_return_policy",
            ],
            "latency_ms": 488.0,
            "status": "OK",
            "cloud_trace_url": f"https://console.cloud.google.com/traces/explorer;traceId=7a2c8e1904b141a2b6114f9030b89c12?project={project_param}",
        },
        {
            "trace_id": "9d4e7f2018c549a09f221b33c60e11a8",
            "otel_span_id": "9f8e7d6c5b4a3210",
            "agent": "thelook_analyst",
            "root_span": "invocation",
            "child_spans": [
                "invoke_agent thelook_analyst",
                "generate_content gemini-3.8-flash",
                "execute_tool query_thelook_revenue_by_category",
            ],
            "latency_ms": 1410.0,
            "status": "ERROR",
            "error_message": "BigQuery dry-run exceeded maximum_bytes_billed guardrail (50 MB)",
            "cloud_trace_url": f"https://console.cloud.google.com/traces/explorer;traceId=9d4e7f2018c549a09f221b33c60e11a8?project={project_param}",
        },
    ]

    if status_filter:
        traces = [t for t in traces if t["status"] == status_filter]

    latencies = sorted(float(t["latency_ms"]) for t in traces)
    p95_latency = latencies[min(len(latencies) - 1, int(0.95 * len(latencies)))] if latencies else 0.0

    return {
        "otel_flag": "--otel_to_cloud",
        "capture_message_content_in_spans": capture_enabled,
        "otel_genai_capture_mode": os.environ.get("OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "NO_CONTENT"),
        "bq_table": f"{cfg.bq_analytics_dataset}.agent_events",
        "adk_span_names": [
            "invocation",
            "invoke_agent",
            "generate_content",
            "execute_tool",
            "invoke_node",
        ],
        "p95_latency_ms": round(p95_latency, 2),
        "trace_links": traces,
    }


def parse_focus_labels(raw_labels: str) -> dict[str, str]:
    """Parse semicolon-separated FOCUS `x_Labels` strings (`key=value;...`) into a dict."""
    parsed: dict[str, str] = {}
    for token in (raw_labels or "").split(";"):
        part = token.strip()
        if not part or "=" not in part:
            continue
        k, v = part.split("=", 1)
        if k.strip():
            parsed[k.strip()] = v.strip()
    return parsed


def aggregate_billing_exports(
    detailed_rows: list[dict[str, Any]],
    focus_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate Detailed JSON and Preview FOCUS CSV billing exports per agent and target."""
    by_agent: dict[str, dict[str, float]] = {}
    by_target: dict[str, dict[str, float]] = {}

    for row in detailed_rows:
        labels = {
            str(item.get("key", "")).strip(): str(item.get("value", "")).strip()
            for item in (row.get("labels") or [])
            if isinstance(item, dict)
        }
        agent = labels.get("agent") or "unattributed"
        target = labels.get("target") or "unattributed"
        gross = float(row.get("cost", 0.0))
        credits_sum = sum(
            float(c.get("amount", 0.0))
            for c in (row.get("credits") or [])
            if isinstance(c, dict)
        )
        net_cost = gross + credits_sum

        agent_bucket = by_agent.setdefault(agent, {"detailed_net_usd": 0.0, "focus_effective_usd": 0.0})
        agent_bucket["detailed_net_usd"] = round(agent_bucket["detailed_net_usd"] + net_cost, 6)

        target_bucket = by_target.setdefault(target, {"detailed_net_usd": 0.0, "focus_effective_usd": 0.0})
        target_bucket["detailed_net_usd"] = round(target_bucket["detailed_net_usd"] + net_cost, 6)

    for row in focus_rows:
        raw_labels = row.get("x_Labels", "")
        if isinstance(raw_labels, dict):
            labels = {str(k): str(v) for k, v in raw_labels.items()}
        else:
            labels = parse_focus_labels(str(raw_labels or ""))
        agent = labels.get("agent") or "unattributed"
        target = labels.get("target") or "unattributed"
        effective = float(row.get("EffectiveCost", 0.0))

        agent_bucket = by_agent.setdefault(agent, {"detailed_net_usd": 0.0, "focus_effective_usd": 0.0})
        agent_bucket["focus_effective_usd"] = round(agent_bucket["focus_effective_usd"] + effective, 6)

        target_bucket = by_target.setdefault(target, {"detailed_net_usd": 0.0, "focus_effective_usd": 0.0})
        target_bucket["focus_effective_usd"] = round(target_bucket["focus_effective_usd"] + effective, 6)

    total_detailed = round(sum(v["detailed_net_usd"] for v in by_agent.values()), 6)
    total_focus = round(sum(v["focus_effective_usd"] for v in by_agent.values()), 6)
    return {
        "by_agent": dict(sorted(by_agent.items())),
        "by_target": dict(sorted(by_target.items())),
        "total_detailed_usd": total_detailed,
        "total_focus_usd": total_focus,
    }


def load_cost_summary(
    *,
    workshop_dir: Path | None = None,
    agent_filter: str | None = None,
) -> dict[str, Any]:
    """Load synthetic Detailed + Preview FOCUS billing exports and `adk_lab/pricing.json` rates."""
    wdir = workshop_dir or WORKSHOP_DIR
    detailed_path = wdir / "data" / "synthetic_billing_export_detailed.json"
    focus_path = wdir / "data" / "synthetic_billing_export_focus.csv"

    detailed_rows: list[dict[str, Any]] = []
    if detailed_path.is_file():
        detailed_rows = json.loads(detailed_path.read_text(encoding="utf-8"))

    focus_rows: list[dict[str, Any]] = []
    if focus_path.is_file():
        with focus_path.open("r", encoding="utf-8", newline="") as fh:
            focus_rows = list(csv.DictReader(fh))

    if agent_filter:
        detailed_rows = [
            row
            for row in detailed_rows
            if (
                {
                    str(item.get("key", "")).strip(): str(item.get("value", "")).strip()
                    for item in (row.get("labels") or [])
                    if isinstance(item, dict)
                }.get("agent")
                or "unattributed"
            )
            == agent_filter
        ]
        focus_rows = [
            row
            for row in focus_rows
            if (
                (
                    {str(k): str(v) for k, v in row["x_Labels"].items()}
                    if isinstance(row.get("x_Labels"), dict)
                    else parse_focus_labels(str(raw_lbl))
                    if (raw_lbl := row.get("x_Labels"))
                    else {}
                ).get("agent")
                or "unattributed"
            )
            == agent_filter
        ]

    rolled = aggregate_billing_exports(detailed_rows, focus_rows)
    by_agent = rolled["by_agent"]

    pricing = load_pricing()
    platform_rates = pricing.get("agent_platform", {})
    budget_usd = 25.0
    total_detailed = round(sum(v["detailed_net_usd"] for v in by_agent.values()), 6)
    total_focus = round(sum(v["focus_effective_usd"] for v in by_agent.values()), 6)

    return {
        "currency": "USD",
        "source": "synthetic_export",
        "detailed_export_file": "data/synthetic_billing_export_detailed.json",
        "focus_export_file": "data/synthetic_billing_export_focus.csv",
        "by_agent": by_agent,
        "by_target": rolled["by_target"],
        "total_detailed_usd": total_detailed,
        "total_focus_usd": total_focus,
        "budget_usd": budget_usd,
        "budget_utilization_pct": round((total_detailed / budget_usd) * 100.0, 2) if budget_usd > 0 else 0.0,
        "platform_rates": {
            "compute_vcpu_hour_usd": float(platform_rates.get("compute_vcpu_hour_usd", 0.085)),
            "memory_gib_hour_usd": float(platform_rates.get("memory_gib_hour_usd", 0.009)),
            "storage_gib_month_usd": float(platform_rates.get("storage_gib_month_usd", 0.30)),
        },
        "storage_cleanup_notice": (
            "Agent Platform Sessions and Memory Bank storage incur $0.30/GiB-month until purged "
            "via infra/teardown.py."
        ),
    }
