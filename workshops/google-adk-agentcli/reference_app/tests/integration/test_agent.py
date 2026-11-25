# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Offline-safe integration smoke tests for TheLook Analyst Stage 4 (`reference_app/`)."""

from __future__ import annotations

import asyncio
import importlib
import json
import os
from pathlib import Path
from typing import Any

import httpx
import pytest
from google.adk.apps import App
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.models import Gemini
from google.adk.tools.skill_toolset import SkillToolset

REFERENCE_APP_DIR = Path(__file__).resolve().parents[2]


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


@pytest.fixture()
def loaded_app(monkeypatch: pytest.MonkeyPatch) -> App:
    """Load `reference_app/app` via ADK 2.15 NestedAgentLoader under ADK_OFFLINE=1."""
    monkeypatch.setenv("ADK_OFFLINE", "1")
    monkeypatch.setenv("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "false")
    loader = NestedAgentLoader(str(REFERENCE_APP_DIR))
    discovered = list(loader.list_agents())
    assert "app" in discovered
    loaded = loader.load_agent("app")
    assert isinstance(loaded, App)
    return loaded


def test_nested_agent_loader_and_skill_toolset(loaded_app: App) -> None:
    """Verify root_agent, global Gemini location, SkillToolset, and offline zero-plugin mode."""
    agent = loaded_app.root_agent
    assert agent.name == "thelook_analyst"
    assert isinstance(agent.model, Gemini)
    assert agent.model.model == os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
    assert (agent.model.client_kwargs or {}).get("location") == os.environ.get(
        "GEMINI_MODEL_LOCATION", "global"
    )
    skill_toolsets = [tool for tool in agent.tools if isinstance(tool, SkillToolset)]
    assert len(skill_toolsets) == 1
    assert [s.name for s in skill_toolsets[0].skills] == ["thelook-kpi-analyst"]
    assert loaded_app.plugins == []


def test_return_policy_decisions(loaded_app: App) -> None:
    """Verify deterministic 30-day window and 500 USD supervisor threshold checks."""
    _ = loaded_app
    agent_mod = importlib.import_module("app.agent")

    standard = agent_mod.check_thelook_return_policy(120.0, 12)
    assert standard["eligible"] is True
    assert standard["requires_supervisor_approval"] is False
    assert standard["status"] == "ELIGIBLE"

    high_value = agent_mod.check_thelook_return_policy(620.0, 10)
    assert high_value["eligible"] is True
    assert high_value["requires_supervisor_approval"] is True
    assert high_value["status"] == "NEEDS_SUPERVISOR_APPROVAL"

    expired = agent_mod.check_thelook_return_policy(210.0, 45)
    assert expired["eligible"] is False
    assert expired["requires_supervisor_approval"] is False
    assert expired["status"] == "INELIGIBLE_WINDOW_EXPIRED"


def test_bigquery_tool_with_injected_offline_client(loaded_app: App) -> None:
    """Verify BigQuery tool delegates to injected client and enforces 50 MB byte cap."""
    _ = loaded_app
    from adk_lab.fakes import FakeBigQueryClient
    from adk_lab.offline import offline_mode_context

    agent_mod = importlib.import_module("app.agent")
    with offline_mode_context(True):
        fake_bq = FakeBigQueryClient()
        agent_mod.set_bigquery_client(fake_bq)
        try:
            result = agent_mod.query_thelook_revenue_by_category(limit=3)
        finally:
            agent_mod.set_bigquery_client(None)

    assert result["dataset"] == "bigquery-public-data.thelook_ecommerce"
    assert result["maximum_bytes_billed"] == 50_000_000
    assert len(result["rows"]) == 3
    assert result["rows"][0]["category"] == "Outerwear & Coats"


def test_fast_api_health_and_feedback(loaded_app: App) -> None:
    """Verify FastAPI ASGI wrapper responds on /health and /feedback via httpx.ASGITransport."""
    _ = loaded_app
    fast_api_mod = importlib.import_module("app.fast_api_app")

    health_resp = _asgi_request(fast_api_mod.app, "GET", "/health")
    assert health_resp.status_code == 200
    assert health_resp.json() == {
        "status": "ok",
        "service": "thelook-analyst",
        "agent": "app",
    }

    fb_resp = _asgi_request(
        fast_api_mod.app,
        "POST",
        "/feedback",
        json_body={"score": 0.95, "text": "Accurate KPI summary", "invocation_id": "inv-001"},
    )
    assert fb_resp.status_code == 200
    assert fb_resp.json()["status"] == "recorded"


def test_eval_artifacts_and_custom_metric() -> None:
    """Verify canonical eval_cases, metrics_to_run, optimization_config, and custom metric."""
    eval_dir = REFERENCE_APP_DIR / "tests" / "eval"
    dataset = json.loads((eval_dir / "datasets" / "thelook_eval_dataset.json").read_text(encoding="utf-8"))
    eval_cfg = json.loads((eval_dir / "eval_config.json").read_text(encoding="utf-8"))
    opt_cfg = json.loads((eval_dir / "optimization_config.json").read_text(encoding="utf-8"))

    assert len(dataset["eval_cases"]) == 4
    assert "FINAL_RESPONSE_QUALITY" in eval_cfg["metrics_to_run"]
    assert opt_cfg["optimizer_config"]["optimizer_model"] == "gemini-3.8-flash"

    spec = importlib.util.spec_from_file_location("thelook_metrics", eval_dir / "metrics.py")
    assert spec is not None and spec.loader is not None
    metrics_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(metrics_mod)
    scored = metrics_mod.evaluate(
        {
            "response": "Status is NEEDS_SUPERVISOR_APPROVAL for orders above 500 USD.",
            "reference": {"response": "NEEDS_SUPERVISOR_APPROVAL"},
        }
    )
    assert scored["score"] == 1.0
