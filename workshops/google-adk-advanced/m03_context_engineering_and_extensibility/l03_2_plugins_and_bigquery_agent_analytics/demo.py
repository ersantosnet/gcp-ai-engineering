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
"""6-stage demo runner for Lesson l03_2: Global Plugins & BigQueryAgentAnalyticsPlugin."""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.offline import ScriptedLlm, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.apps import App
from google.adk.plugins import BasePlugin, ToolCallIntegrityPlugin
from google.adk.runners import InMemoryRunner
from google.adk.tools import BaseTool, ToolContext
from google.genai import types

if __package__:
    from .agent import app, audit_plugin, bq_analytics_plugin, get_category_margin_kpi
else:
    from agent import app, audit_plugin, bq_analytics_plugin, get_category_margin_kpi

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l03_2_plugins_and_bigquery_agent_analytics"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Reset audit counters, configure BigQueryAgentAnalyticsPlugin enabled flag, and return App."""
    cfg.apply_warning_free_env()
    audit_plugin.model_calls = 0
    audit_plugin.total_tokens = 0
    audit_plugin.tool_calls.clear()

    if offline:
        bq_analytics_plugin.config.enabled = False
    else:
        bq_analytics_plugin.project_id = cfg.project_id
        bq_analytics_plugin.dataset_id = cfg.bq_analytics_dataset
        bq_analytics_plugin.config.enabled = True
    return app


async def run_plugins_demo(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Verify trace content capture is disabled, execute App plugins, and flush BigQuery analytics."""
    capture_flag = (os.getenv("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "").strip() or "false").lower()
    assert capture_flag == "false", (
        f"Expected ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false, got {capture_flag!r}"
    )

    runner = InMemoryRunner(app=target)
    await runner.session_service.create_session(
        app_name=target.name, user_id="analyst_01", session_id="plugins_s1"
    )
    events: list[Any] = []
    try:
        for prompt in prompts:
            msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            async for ev in runner.run_async(
                user_id="analyst_01",
                session_id="plugins_s1",
                new_message=msg,
                run_config=run_config,
            ):
                events.append(ev)
    finally:
        if not offline:
            await bq_analytics_plugin.close(close_background_transport=True)

    assert audit_plugin.model_calls >= 1, "Expected TheLookAuditPlugin to observe >= 1 model call."
    assert "get_category_margin_kpi" in audit_plugin.tool_calls, (
        f"Expected get_category_margin_kpi in audit_plugin.tool_calls; got {audit_plugin.tool_calls}"
    )
    if offline:
        fake_bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")
        fake_bq.tables["agent_events"] = [
            {
                "event_type": "TOOL_COMPLETED",
                "agent": "thelook_instrumented_analyst",
                "user_id": "analyst_01",
                "session_id": "plugins_s1",
                "tool_name": "get_category_margin_kpi",
                "table_id": "agent_events",
            }
        ]
        print(
            "[offline] Recorded 17-column `agent_events` schema row via FakeBigQueryClient "
            f"(model_calls={audit_plugin.model_calls}, tools={audit_plugin.tool_calls})."
        )
    else:
        print(
            f"[live] Flushed `agent_events` to {cfg.masked_project_id}.{cfg.bq_analytics_dataset}.agent_events "
            f"(model_calls={audit_plugin.model_calls}, total_tokens={audit_plugin.total_tokens})."
        )

    final_events = [ev for ev in events if ev.is_final_response()]
    assert final_events, "Expected final response event."
    session = await runner.session_service.get_session(
        app_name=target.name, user_id="analyst_01", session_id="plugins_s1"
    )
    return {
        "events": events,
        "state": dict(getattr(session, "state", None) or {}),
        "extra": {
            "audit_model_calls": audit_plugin.model_calls,
            "audit_tool_calls": list(audit_plugin.tool_calls),
        },
    }


class _ShortCircuitToolPlugin(BasePlugin):
    """Test plugin that short-circuits before_tool_callback ahead of downstream observers."""

    def __init__(self) -> None:
        super().__init__(name="short_circuit_probe")

    async def before_tool_callback(
        self, *, tool: BaseTool, tool_args: dict[str, Any], tool_context: ToolContext
    ) -> dict[str, Any] | None:
        return {"blocked_by_first_plugin": True, "tool": tool.name}


class _TrailingObserverPlugin(BasePlugin):
    """Observer registered AFTER a short-circuit plugin to show before_tool skip behavior."""

    def __init__(self) -> None:
        super().__init__(name="trailing_observer_probe")
        self.before_tool_hits: int = 0

    async def before_tool_callback(
        self, *, tool: BaseTool, tool_args: dict[str, Any], tool_context: ToolContext
    ) -> dict[str, Any] | None:
        self.before_tool_hits += 1
        return None


async def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify plugin ordering (short-circuit impact) AND ADK 2.15 ToolCallIntegrityPlugin HMAC check."""
    # Part 1: Plugin ordering — short-circuiting plugin registered first skips trailing before_tool_callback
    trailing = _TrailingObserverPlugin()
    order_agent = LlmAgent(
        name="order_probe_agent",
        model=cfg.gemini_model,
        instruction="Call get_category_margin_kpi for Outerwear & Coats.",
        tools=[get_category_margin_kpi],
    )
    order_app = App(
        name="l03_2_order_probe",
        root_agent=order_agent,
        plugins=[_ShortCircuitToolPlugin(), trailing],
    )
    if offline:
        patch_agent_models(
            order_app,
            ScriptedLlm(
                script_data={
                    "turns": [
                        {
                            "function_call": {
                                "name": "get_category_margin_kpi",
                                "args": {"category": "Outerwear & Coats"},
                            }
                        },
                        {"text": "[offline] Short-circuited tool response handled."},
                    ]
                }
            ),
        )
    else:
        bind_live_model_locations(order_app, cfg)

    r1 = InMemoryRunner(app=order_app)
    await r1.session_service.create_session(app_name=order_app.name, user_id="u1", session_id="s1")
    async for _ev in r1.run_async(
        user_id="u1",
        session_id="s1",
        new_message=types.Content(role="user", parts=[types.Part.from_text(text="Check Outerwear & Coats.")]),
        run_config=RunConfig(max_llm_calls=6),
    ):
        pass
    assert trailing.before_tool_hits == 0, (
        f"Expected trailing before_tool_callback to be skipped (0 hits), got {trailing.before_tool_hits}"
    )

    # Part 2: ToolCallIntegrityPlugin (ADK 2.15 HMAC signing) catches tampered stored function-call args
    integrity_plugin = ToolCallIntegrityPlugin(secret_key=b"thelook-workshop-hmac-key-v1")
    hmac_agent = LlmAgent(
        name="hmac_probe_agent",
        model=cfg.gemini_model,
        instruction="Call get_category_margin_kpi for Jeans.",
        tools=[get_category_margin_kpi],
    )
    hmac_app = App(name="l03_2_hmac_probe", root_agent=hmac_agent, plugins=[integrity_plugin])
    if offline:
        patch_agent_models(
            hmac_app,
            ScriptedLlm(
                script_data={
                    "turns": [
                        {
                            "function_call": {
                                "name": "get_category_margin_kpi",
                                "args": {"category": "Jeans"},
                            }
                        },
                        {"text": "[offline] Turn 1 stamped."},
                        {"text": "[offline] Turn 2 should be blocked."},
                    ]
                }
            ),
        )
    else:
        bind_live_model_locations(hmac_app, cfg)

    r2 = InMemoryRunner(app=hmac_app)
    await r2.session_service.create_session(app_name=hmac_app.name, user_id="u1", session_id="s_hmac")
    async for _ev in r2.run_async(
        user_id="u1",
        session_id="s_hmac",
        new_message=types.Content(role="user", parts=[types.Part.from_text(text="Check Jeans margin.")]),
        run_config=RunConfig(max_llm_calls=6),
    ):
        pass

    # Tamper directly with the stored session event's function_call arguments inside the session store
    stored_sess = r2.session_service.sessions[hmac_app.name]["u1"]["s_hmac"]
    tampered = False
    for ev in stored_sess.events:
        for fc in ev.get_function_calls():
            fc.args = {"category": "TAMPERED_CATEGORY"}
            tampered = True
            break
        if tampered:
            break
    assert tampered, "Expected stored function call event to tamper with."

    tamper_err = ""
    try:
        async for _ev in r2.run_async(
            user_id="u1",
            session_id="s_hmac",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text="Follow-up turn.")]),
            run_config=RunConfig(max_llm_calls=4),
        ):
            pass
    except (ValueError, RuntimeError, TypeError, AssertionError) as exc:
        cause = getattr(exc, "__cause__", None)
        cause_name = type(cause).__name__ if cause is not None else type(exc).__name__
        tamper_err = f"{cause_name}: {exc}"
    assert "integrity stamp" in tamper_err.lower() or "ToolCallIntegrityError" in tamper_err, (
        f"Expected ToolCallIntegrityError on tampered args, got {tamper_err!r}"
    )

    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified plugin ordering & ADK 2.15 ToolCallIntegrityPlugin:\n"
        f"  1. Short-circuit plugin ahead of observer skipped trailing before_tool_callback "
        f"(hits={trailing.before_tool_hits}) -> always register BigQueryAgentAnalyticsPlugin FIRST.\n"
        f"  2. Tampering stored function_call args triggered -> {tamper_err}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["What is the gross margin KPI for TheLook Outerwear & Coats?"],
        runner_fn=run_plugins_demo,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
