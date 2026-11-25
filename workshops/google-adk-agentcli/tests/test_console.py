# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Offline FastAPI TestClient and safety tests for the Stage 4 Ops Console (127.0.0.1:8087)."""

from __future__ import annotations

import ast
import asyncio
import importlib
import re
import sys
from pathlib import Path
from typing import Any

import httpx

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
CONSOLE_DIR = WORKSHOP_DIR / "console"
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

console_pkg = importlib.import_module("console")
console_app_mod = importlib.import_module("console.app")

_NATIVE_DIALOG_RE = re.compile(
    r"(?<![A-Za-z0-9_$.])(?:(?:window|globalThis|top|self)\.)?(?:alert|confirm|prompt)\s*\("
)


def _asgi_request(
    asgi_app: Any,
    method: str,
    path: str,
    *,
    json_body: dict[str, Any] | None = None,
) -> httpx.Response:
    async def _call() -> httpx.Response:
        transport = httpx.ASGITransport(app=asgi_app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
            return await client.request(method, path, json=json_body)

    return asyncio.run(_call())


def test_ops_console_exports_loopback_defaults() -> None:
    assert console_pkg.DEFAULT_HOST == "127.0.0.1"
    assert console_pkg.DEFAULT_PORT == 8087
    assert callable(console_pkg.create_app)
    assert hasattr(console_pkg.app, "routes")


def test_ops_console_health_and_no_reserved_healthz() -> None:
    app = console_app_mod.create_app()
    resp = _asgi_request(app, "GET", "/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "google-adk-agentcli-ops-console"
    assert body["host"] == "127.0.0.1"
    assert body["port"] == 8087
    assert body["privacy_span_capture"] is False

    bad_health = _asgi_request(app, "GET", "/health" + "z")
    assert bad_health.status_code == 404


def test_ops_console_html_views_and_inline_banners() -> None:
    app = console_app_mod.create_app()
    for route, expected_keywords in (
        ("/", ("Production Operations Overview", "Deployment Targets", "FinOps Spend")),
        ("/deployments", ("agent_runtime", "cloud_run", "gke")),
        ("/evals", ("MULTI_TURN_TASK_SUCCESS", "OnlineEvaluatorService")),
        ("/traces", ("agent_events", "--otel_to_cloud", "console.cloud.google.com/traces/explorer")),
        ("/costs", ("unattributed", "thelook-analyst", "FOCUS")),
    ):
        resp = _asgi_request(app, "GET", route)
        assert resp.status_code == 200, f"Route {route} returned {resp.status_code}"
        assert "text/html" in resp.headers.get("content-type", "")
        text = resp.text
        assert 'role="status"' in text
        assert 'role="alert"' in text
        assert not _NATIVE_DIALOG_RE.search(text), f"Native dialog detected in {route}"
        for kw in expected_keywords:
            assert kw in text, f"Missing {kw!r} in {route}"


def test_ops_console_json_api_routes_and_list_apps() -> None:
    app = console_app_mod.create_app()

    dep_resp = _asgi_request(app, "GET", "/api/deployments")
    assert dep_resp.status_code == 200
    dep_data = dep_resp.json()
    target_names = {t["target"] for t in dep_data["targets"]}
    assert target_names == {"agent_runtime", "cloud_run", "gke"}
    assert dep_data["capture_message_content_in_spans"] is False

    eval_resp = _asgi_request(app, "GET", "/api/evals")
    assert eval_resp.status_code == 200
    eval_data = eval_resp.json()
    assert eval_data["dataset_cases"] >= 1
    assert eval_data["online_monitor"]["metric_type"] == "aiplatform.googleapis.com/online_evaluator/scores"

    trace_resp = _asgi_request(app, "GET", "/api/traces")
    assert trace_resp.status_code == 200
    trace_data = trace_resp.json()
    assert trace_data["otel_flag"] == "--otel_to_cloud"
    assert trace_data["capture_message_content_in_spans"] is False
    assert trace_data["bq_table"].endswith(".agent_events")
    assert len(trace_data["trace_links"]) >= 1

    cost_resp = _asgi_request(app, "GET", "/api/costs")
    assert cost_resp.status_code == 200
    cost_data = cost_resp.json()
    assert cost_data["currency"] == "USD"
    assert cost_data["total_detailed_usd"] > 0
    assert cost_data["total_focus_usd"] > 0
    assert "unattributed" in cost_data["by_agent"]
    assert "thelook-analyst" in cost_data["by_agent"]

    list_apps_resp = _asgi_request(app, "GET", "/list-apps")
    assert list_apps_resp.status_code == 200
    assert isinstance(list_apps_resp.json(), list)


def test_ops_console_error_hygiene_404_405_422() -> None:
    app = console_app_mod.create_app()

    not_found = _asgi_request(app, "GET", "/nonexistent-ops-route")
    assert not_found.status_code == 404
    assert "Traceback" not in not_found.text
    assert "/usr/local/" not in not_found.text
    assert str(WORKSHOP_DIR) not in not_found.text

    method_not_allowed = _asgi_request(app, "POST", "/api/costs")
    assert method_not_allowed.status_code == 405

    health_post = _asgi_request(app, "POST", "/health")
    assert health_post.status_code == 405

    bad_target = _asgi_request(app, "GET", "/api/deployments?target=invalid_target")
    assert bad_target.status_code == 422

    bad_status = _asgi_request(app, "GET", "/api/traces?status=UNKNOWN")
    assert bad_status.status_code == 422

    bad_agent = _asgi_request(app, "GET", "/api/costs?agent=../../etc/passwd")
    assert bad_agent.status_code == 422

    good_agent = _asgi_request(app, "GET", "/api/costs?agent=thelook-analyst")
    assert good_agent.status_code == 200
    assert list(good_agent.json()["by_agent"].keys()) == ["thelook-analyst"]
    assert set(good_agent.json()["by_target"].keys()) == {"agent_runtime", "cloud_run"}


def test_ops_console_static_safety_and_loopback_ast() -> None:
    py_files = sorted(p for p in CONSOLE_DIR.rglob("*.py") if "__pycache__" not in p.parts)
    assert len(py_files) >= 2
    for py_path in py_files:
        text = py_path.read_text(encoding="utf-8")
        assert "Copyright 2026 Eri Santos" in "\n".join(text.splitlines()[:20])
        assert not _NATIVE_DIALOG_RE.search(text), f"Native dialog found in {py_path}"
        tree = ast.parse(text, filename=str(py_path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == "host" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        assert kw.value.value in {"127.0.0.1", "localhost", "::1"}, (
                            f"Non-loopback host {kw.value.value!r} in {py_path}"
                        )
