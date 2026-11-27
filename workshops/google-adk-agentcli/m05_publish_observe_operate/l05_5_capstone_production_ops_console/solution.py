# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson 5.5 (Stage 4 Capstone): Production Readiness & Ops Console."""

from __future__ import annotations

import argparse
import asyncio
import csv
import importlib.util
import json
import os
import re
import sys
import tempfile
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx
import yaml
from adk_lab.config import AdkLabConfig
from adk_lab.ledger import list_resources, record_resource
from adk_lab.offline import activate_offline_mode, is_offline_mode
from adk_lab.teardown import teardown_owner
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.plugins import AutoTracingPlugin
from google.adk.telemetry import TelemetryConfig
from google.agents.cli._agent_platform_types import types as ap_types
from google.agents.cli.eval.cmd_generate import split_case_history

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent

_COPY_ENV_RE = re.compile(
    r"""^[ \t]*(?:ONBUILD[ \t]+)?(?:COPY|ADD)\b[^\n]*(?:^|[ \t"'/])\.env(?:\s|$|["'/*?\[]|\.(?!example(?:\s|$|["'])))""",
    re.IGNORECASE | re.MULTILINE,
)
_RESERVED_HEALTH = "/" + "healthz"
_LEGACY_TABLE = "agent" + "_runs"
_LEGACY_EVAL_KEYS = frozenset({"trajectory_match", "semantic_similarity"})
_NATIVE_DIALOG_RE = re.compile(
    r"(?<![A-Za-z0-9_$.])(?:(?:window|globalThis|top|self)\.)?(?:alert|confirm|prompt)\s*\("
)
_OOTB_METRICS = frozenset(
    {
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
    }
)


def _load_console_app_module(workshop_dir: Path) -> Any:
    """Import `console.app` dynamically via `importlib` with zero `sys.path` mutations."""
    console_dir = (workshop_dir / "console").resolve()
    init_file = console_dir / "__init__.py"
    if not init_file.is_file():
        raise FileNotFoundError(f"Missing Ops Console package at {console_dir}")
    pkg_name = "_adk_agentcli_console_pkg"
    for stale_key in [k for k in list(sys.modules) if k == pkg_name or k.startswith(f"{pkg_name}.")]:
        sys.modules.pop(stale_key, None)
    pkg_spec = importlib.util.spec_from_file_location(
        pkg_name,
        init_file,
        submodule_search_locations=[str(console_dir)],
    )
    if pkg_spec is None or pkg_spec.loader is None:
        raise ImportError(f"Unable to build package spec for {console_dir}")
    pkg_mod = importlib.util.module_from_spec(pkg_spec)
    sys.modules[pkg_name] = pkg_mod
    pkg_spec.loader.exec_module(pkg_mod)
    return pkg_mod


def _parse_focus_labels(raw: Any) -> dict[str, str]:
    if isinstance(raw, dict):
        return {str(k).strip(): str(v).strip() for k, v in raw.items()}
    parsed: dict[str, str] = {}
    for token in str(raw or "").split(";"):
        piece = token.strip()
        if not piece or "=" not in piece:
            continue
        k, v = piece.split("=", 1)
        if k.strip():
            parsed[k.strip()] = v.strip()
    return parsed


def verify_deployment_and_loader(workshop_dir: Path) -> dict[str, Any]:
    """Inspect `reference_app/`, Cloud Run Dockerfile hygiene, and Preview GKE dry-run manifests."""
    wdir = Path(workshop_dir).resolve()
    ref_dir = wdir / "reference_app"
    discovered_agents: list[str] = []
    if ref_dir.is_dir():
        loader = NestedAgentLoader(str(ref_dir))
        discovered_agents = sorted(str(a) for a in loader.list_agents())
        for agent_name in discovered_agents:
            loader.load_agent(agent_name)

    dockerfile_path = ref_dir / "Dockerfile"
    dockerignore_path = ref_dir / ".dockerignore"
    df_text = dockerfile_path.read_text(encoding="utf-8") if dockerfile_path.is_file() else ""
    di_text = dockerignore_path.read_text(encoding="utf-8") if dockerignore_path.is_file() else ""
    ignore_lines = {ln.strip() for ln in di_text.splitlines() if ln.strip()}

    cloud_run_dockerfile_clean = (
        bool(df_text)
        and not bool(_COPY_ENV_RE.search(df_text))
        and _RESERVED_HEALTH not in df_text
        and "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false" in df_text
        and (".env" in ignore_lines or ".env*" in ignore_lines)
    )

    vars_tf = wdir / "infra" / "variables.tf"
    gke_dry_run_only = False
    if vars_tf.is_file():
        tf_text = vars_tf.read_text(encoding="utf-8")
        match = re.search(
            r'variable\s+"enable_gke_autopilot"\s*\{[^{}]*default\s*=\s*(true|false)',
            tf_text,
            re.DOTALL,
        )
        gke_dry_run_only = bool(match and match.group(1) == "false")

    manifests_dir = wdir / "infra" / "manifests"
    crd_kinds: set[str] = set()
    if manifests_dir.is_dir():
        for yml in sorted(manifests_dir.glob("*.yaml")):
            for doc in yaml.safe_load_all(yml.read_text(encoding="utf-8")):
                if isinstance(doc, dict) and doc.get("kind"):
                    crd_kinds.add(str(doc["kind"]))

    preview_gke_crds_valid = {"GCPAgentGateway", "GCPAuthzPolicy", "GCPExtensionBinding"}.issubset(crd_kinds)

    return {
        "discovered_agents": discovered_agents,
        "agent_runtime": {
            "target": "agent_runtime",
            "cli_flag": "--deployment-target agent_runtime",
            "ready": len(discovered_agents) >= 1,
        },
        "cloud_run": {
            "target": "cloud_run",
            "health_path": "/health",
            "dockerfile_clean": cloud_run_dockerfile_clean,
        },
        "gke": {
            "target": "gke",
            "dry_run": gke_dry_run_only,
            "preview_crds_valid": preview_gke_crds_valid,
            "crd_kinds": sorted(crd_kinds),
        },
        "cloud_run_dockerfile_clean": cloud_run_dockerfile_clean,
        "gke_dry_run_only": gke_dry_run_only,
        "preview_gke_crds_valid": preview_gke_crds_valid,
    }


def _find_legacy_keys(obj: Any) -> list[str]:
    found: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str) and k in _LEGACY_EVAL_KEYS:
                found.append(k)
            found.extend(_find_legacy_keys(v))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(_find_legacy_keys(item))
    elif isinstance(obj, str) and obj in _LEGACY_EVAL_KEYS:
        found.append(obj)
    return sorted(set(found))


def verify_eval_and_observability(workshop_dir: Path) -> dict[str, Any]:
    """Verify eval dataset/config schemas, `.env.example` trace privacy, and `agent_events` SQL."""
    wdir = Path(workshop_dir).resolve()
    eval_dir = wdir / "reference_app" / "tests" / "eval"
    eval_cases_count = 0
    metrics_to_run: list[str] = []
    custom_metric_names: set[str] = set()
    legacy_keys_found: list[str] = []
    cases_schema_valid = True

    if eval_dir.is_dir():
        for jp in sorted(eval_dir.rglob("*eval*.json")):
            data = json.loads(jp.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                continue
            legacy_keys_found.extend(_find_legacy_keys(data))
            if isinstance(data.get("eval_cases"), list):
                eval_cases_count += len(data["eval_cases"])
                for case in data["eval_cases"]:
                    try:
                        typed = ap_types.EvalCase.model_validate(case)
                        split_case_history(typed)
                    except Exception:  # noqa: BLE001
                        cases_schema_valid = False
            if isinstance(data.get("custom_metrics"), list):
                for cm in data["custom_metrics"]:
                    if isinstance(cm, dict) and cm.get("name"):
                        custom_metric_names.add(str(cm["name"]))
            if isinstance(data.get("metrics_to_run"), list):
                metrics_to_run.extend(str(m) for m in data["metrics_to_run"])

        datasets_dir = eval_dir / "datasets"
        if datasets_dir.is_dir():
            for ds_path in sorted(datasets_dir.glob("*.json")):
                ds_data = json.loads(ds_path.read_text(encoding="utf-8"))
                if not isinstance(ds_data, dict):
                    cases_schema_valid = False
                    continue
                legacy_keys_found.extend(_find_legacy_keys(ds_data))
                raw_cases = ds_data.get("eval_cases")
                if not isinstance(raw_cases, list) or not raw_cases:
                    cases_schema_valid = False
                    continue
                for case in raw_cases:
                    try:
                        typed = ap_types.EvalCase.model_validate(case)
                        split_case_history(typed)
                    except Exception:  # noqa: BLE001
                        cases_schema_valid = False

        for yp in sorted(eval_dir.glob("*eval*.yaml")):
            ydata = yaml.safe_load(yp.read_text(encoding="utf-8"))
            if not isinstance(ydata, dict):
                continue
            legacy_keys_found.extend(_find_legacy_keys(ydata))
            if isinstance(ydata.get("custom_metrics"), list):
                for cm in ydata["custom_metrics"]:
                    if isinstance(cm, dict) and cm.get("name"):
                        custom_metric_names.add(str(cm["name"]))
            if isinstance(ydata.get("metrics_to_run"), list):
                for m in ydata["metrics_to_run"]:
                    m_str = str(m)
                    if m_str not in metrics_to_run:
                        metrics_to_run.append(m_str)

    legacy_keys_found = sorted(set(legacy_keys_found))
    allowed_metrics = _OOTB_METRICS | custom_metric_names
    all_metrics_valid = (
        eval_cases_count >= 1
        and cases_schema_valid
        and len(metrics_to_run) >= 1
        and not legacy_keys_found
        and all(m in allowed_metrics for m in metrics_to_run)
    )

    env_example = wdir / ".env.example"
    capture_setting = ""
    if env_example.is_file():
        for raw_line in env_example.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if line.startswith("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS="):
                capture_setting = line.split("=", 1)[1].strip().strip('"').strip("'").lower()
                break

    sql_path = (
        wdir
        / "m05_publish_observe_operate"
        / "l05_2_observability_trace_and_bigquery_analytics"
        / "bigquery_queries.sql"
    )
    sql_text = sql_path.read_text(encoding="utf-8") if sql_path.is_file() else ""
    executable_sql = "\n".join(line.split("--", 1)[0] for line in sql_text.splitlines())
    has_approx_quantiles = "APPROX_QUANTILES" in executable_sql.upper()
    has_bad_group = bool(
        re.search(r"\bGROUP\s++BY\s++(?:(?!\bGROUP\s++BY\b)[^\n;])*\blatency_ms\b", executable_sql, re.IGNORECASE)
    )
    agent_events_sql_valid = (
        bool(sql_text)
        and "agent_events" in executable_sql
        and _LEGACY_TABLE not in sql_text
        and has_approx_quantiles
        and "JSON_VALUE(latency_ms, '$.total_ms')" in executable_sql
        and not has_bad_group
    )

    auto_tracing = AutoTracingPlugin()
    tel_cfg = TelemetryConfig(genai_semconv_stability_opt_in="experimental")

    return {
        "eval_gates": {
            "eval_cases_count": eval_cases_count,
            "metrics_to_run": metrics_to_run,
            "all_metrics_valid": all_metrics_valid,
            "legacy_eval_keys_found": legacy_keys_found,
            "online_alert_metric": "aiplatform.googleapis.com/online_evaluator/scores",
        },
        "observability": {
            "capture_message_content_in_spans": capture_setting,
            "otel_flag": "--otel_to_cloud",
            "auto_tracing_plugin": auto_tracing.name,
            "telemetry_semconv": tel_cfg.genai_semconv_stability_opt_in,
            "agent_events_sql_valid": agent_events_sql_valid,
            "has_approx_quantiles": has_approx_quantiles,
            "adk_215_spans": [
                "invocation",
                "invoke_agent",
                "generate_content",
                "execute_tool",
                "invoke_node",
            ],
            "cloud_trace_url": "https://console.cloud.google.com/traces/explorer;traceId=4bf92f3577b34da6a3ce929d0e0e4736?project=my-project-id",
        },
    }


def compute_finops_and_ledger_hygiene(
    workshop_dir: Path,
    *,
    detailed_rows: list[dict[str, Any]] | None = None,
    focus_rows: list[dict[str, Any]] | None = None,
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Aggregate Detailed & Preview FOCUS billing data and execute an isolated ledger teardown round-trip."""
    wdir = Path(workshop_dir).resolve()
    if detailed_rows is None:
        detailed_file = wdir / "data" / "synthetic_billing_export_detailed.json"
        detailed_rows = json.loads(detailed_file.read_text(encoding="utf-8")) if detailed_file.is_file() else []
    if focus_rows is None:
        focus_file = wdir / "data" / "synthetic_billing_export_focus.csv"
        if focus_file.is_file():
            with focus_file.open("r", encoding="utf-8", newline="") as fh:
                focus_rows = list(csv.DictReader(fh))
        else:
            focus_rows = []

    by_agent: dict[str, dict[str, float]] = {}
    for row in detailed_rows:
        labels = {
            str(lbl.get("key", "")).strip(): str(lbl.get("value", "")).strip()
            for lbl in (row.get("labels") or [])
            if isinstance(lbl, dict)
        }
        agent = labels.get("agent") or "unattributed"
        net = float(row.get("cost", 0.0)) + sum(
            float(c.get("amount", 0.0))
            for c in (row.get("credits") or [])
            if isinstance(c, dict)
        )
        bucket = by_agent.setdefault(agent, {"detailed_net_usd": 0.0, "focus_effective_usd": 0.0})
        bucket["detailed_net_usd"] = round(bucket["detailed_net_usd"] + net, 6)

    for row in focus_rows:
        labels = _parse_focus_labels(row.get("x_Labels", ""))
        agent = labels.get("agent") or "unattributed"
        eff = float(row.get("EffectiveCost", 0.0))
        bucket = by_agent.setdefault(agent, {"detailed_net_usd": 0.0, "focus_effective_usd": 0.0})
        bucket["focus_effective_usd"] = round(bucket["focus_effective_usd"] + eff, 6)

    cfg = AdkLabConfig.from_env(workshop_root=wdir)
    created_tmp: tempfile.TemporaryDirectory[str] | None = None
    if ledger_path is not None:
        resolved_ledger = Path(ledger_path).expanduser().resolve()
    elif os.environ.get("ADK_LAB_LEDGER_PATH", "").strip():
        resolved_ledger = Path(os.environ["ADK_LAB_LEDGER_PATH"]).expanduser().resolve()
    else:
        created_tmp = tempfile.TemporaryDirectory(prefix="adk_l05_5_ledger_")
        resolved_ledger = Path(created_tmp.name) / ".adk_lab_state.json"

    try:
        owner = "l05_5_capstone_hygiene"
        record_resource(
            "agent_runtime_engine",
            "projects/my-project-id/locations/us-central1/reasoningEngines/thelook-capstone-probe",
            owner_tag=owner,
            workshop="google-adk-agentcli",
            metadata={"project_id": "my-project-id", "dry_run": True},
            ledger_path=resolved_ledger,
        )
        td_summary = teardown_owner(
            owner,
            workshop="google-adk-agentcli",
            config=cfg,
            dry_run=False,
            ledger_path=resolved_ledger,
        )
        remaining_active = len(list_resources(active_only=True, ledger_path=resolved_ledger))
    finally:
        if created_tmp is not None:
            created_tmp.cleanup()

    return {
        "by_agent": dict(sorted(by_agent.items())),
        "total_detailed_usd": round(sum(v["detailed_net_usd"] for v in by_agent.values()), 6),
        "total_focus_usd": round(sum(v["focus_effective_usd"] for v in by_agent.values()), 6),
        "has_unattributed_bucket": "unattributed" in by_agent,
        "teardown_deleted_count": len(td_summary.get("deleted", [])),
        "teardown_remaining_active": remaining_active,
    }


def _run_async_coro(coro: Any) -> Any:
    """Execute an async coroutine safely whether or not an event loop is already running."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


async def _probe_console_routes_async(
    console_app: Any,
    routes: Sequence[str],
) -> tuple[dict[str, int], bool, bool]:
    """Probe the Ops Console FastAPI ASGI app in-process via `httpx.ASGITransport`."""
    probed_routes: dict[str, int] = {}
    html_banners_ok = True
    native_dialog_found = False

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=console_app),
        base_url="http://testserver",
    ) as client:
        for route in routes:
            resp = await client.get(route)
            probed_routes[route] = resp.status_code
            if "text/html" in resp.headers.get("content-type", ""):
                if 'role="status"' not in resp.text or 'role="alert"' not in resp.text:
                    html_banners_ok = False
                if _NATIVE_DIALOG_RE.search(resp.text):
                    native_dialog_found = True

    return probed_routes, html_banners_ok, native_dialog_found


def build_production_readiness_bundle(
    workshop_dir: Path,
    *,
    offline: bool = True,
) -> dict[str, Any]:
    """Build complete Stage 4 production readiness report including live in-process Ops Console probes."""
    wdir = Path(workshop_dir).resolve()
    deploy_info = verify_deployment_and_loader(wdir)
    eval_obs = verify_eval_and_observability(wdir)
    finops = compute_finops_and_ledger_hygiene(wdir)

    console_mod = _load_console_app_module(wdir)
    console_app = console_mod.create_app(workshop_dir=wdir)
    required_routes = (
        "/health",
        "/",
        "/deployments",
        "/evals",
        "/traces",
        "/costs",
        "/api/deployments",
        "/api/evals",
        "/api/traces",
        "/api/costs",
        "/list-apps",
    )
    probed_routes, html_banners_ok, native_dialog_found = _run_async_coro(
        _probe_console_routes_async(console_app, required_routes)
    )

    return {
        "offline": offline,
        "deployment_targets": deploy_info,
        "eval_gates": eval_obs["eval_gates"],
        "observability": eval_obs["observability"],
        "finops": finops,
        "ops_console": {
            "host": console_mod.DEFAULT_HOST,
            "port": console_mod.DEFAULT_PORT,
            "probed_routes": probed_routes,
            "all_routes_ok": all(code == 200 for code in probed_routes.values()),
            "html_banners_ok": html_banners_ok,
            "native_dialog_found": native_dialog_found,
        },
    }


def run_checks(*, offline: bool = True) -> None:
    """Execute full Stage 4 capstone readiness checks."""
    if offline:
        activate_offline_mode(True)

    bundle = build_production_readiness_bundle(WORKSHOP_DIR, offline=offline)
    assert len(bundle["deployment_targets"]["discovered_agents"]) >= 1
    assert bundle["deployment_targets"]["cloud_run_dockerfile_clean"] is True
    assert bundle["deployment_targets"]["gke_dry_run_only"] is True
    assert bundle["eval_gates"]["all_metrics_valid"] is True
    assert bundle["observability"]["agent_events_sql_valid"] is True
    assert bundle["finops"]["has_unattributed_bucket"] is True
    assert bundle["finops"]["teardown_remaining_active"] == 0
    assert bundle["ops_console"]["all_routes_ok"] is True
    assert bundle["ops_console"]["native_dialog_found"] is False
    print("[PASS] l05_5_capstone_production_ops_console solution checks verified.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Stage 4 Capstone solution.")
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
