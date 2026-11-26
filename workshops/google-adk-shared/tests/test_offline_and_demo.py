# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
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
"""Unit tests for `ScriptedLlm` v2, `patch_agent_models`, and 6-stage `demo.py` harness."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import warnings
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from adk_lab.config import AdkLabConfig
from adk_lab.demo import (
    _invoke_stage_fn,
    evaluate_expectations,
    run_lesson_demo,
    run_lesson_demo_async,
)
from adk_lab.events import collect_usage_tokens, extract_final_text
from adk_lab.offline import (
    OfflineModeRequiredError,
    ScriptedLlm,
    is_offline_mode,
    offline_mode_context,
    patch_agent_models,
)
from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools import FunctionTool, LongRunningFunctionTool
from google.genai import types
from pydantic import BaseModel


def test_scripted_llm_capabilities_and_zero_fabricated_cache_tokens() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        llm = ScriptedLlm(
            script_data={
                "turns": [
                    {"text": "[offline] Turn 1"},
                    {"text": "[offline] Turn 2"},
                ]
            }
        )
        assert llm.capabilities.output_schema_and_tools is True

    future_warnings = [w for w in caught if issubclass(w.category, FutureWarning)]
    assert future_warnings == []

    # Even with >5000-char system instruction on Turn 2, cached_content_token_count MUST stay 0!
    long_agent = LlmAgent(
        name="long_instr_agent",
        model=llm,
        instruction="TheLook Policy Handbook. " * 300,
    )

    async def _run_two_turns() -> list[Any]:
        runner = InMemoryRunner(agent=long_agent, app_name="cache_test")
        await runner.session_service.create_session(app_name="cache_test", user_id="u1", session_id="s1")
        events: list[Any] = []
        for text in ("First question", "Second question"):
            msg = types.Content(role="user", parts=[types.Part.from_text(text=text)])
            async for ev in runner.run_async(user_id="u1", session_id="s1", new_message=msg):
                events.append(ev)
        return events

    events = asyncio.run(_run_two_turns())
    totals = collect_usage_tokens(events)
    assert totals["cached_content_token_count"] == 0


def test_scripted_llm_transfer_confirmation_lro_schema_and_live() -> None:
    # 1. Sub-agent transfer
    specialist = LlmAgent(name="bq_specialist", model="gemini-3.8-flash", instruction="Specialist agent")
    router = LlmAgent(
        name="router_agent",
        model="gemini-3.8-flash",
        instruction="Router agent",
        sub_agents=[specialist],
    )

    # 2. Confirmation pause + resume
    executed_sql: list[str] = []

    def run_export(sql: str) -> dict[str, str]:
        executed_sql.append(sql)
        return {"status": "exported", "sql": sql}

    confirm_llm = ScriptedLlm(
        script_data={
            "turns": [
                {"function_call": {"name": "run_export", "args": {"sql": "SELECT 1"}}},
                {"text": "[offline] Export confirmed and executed."},
            ]
        }
    )
    confirm_app = App(
        name="confirm_app",
        root_agent=LlmAgent(
            name="confirm_agent",
            model=confirm_llm,
            tools=[FunctionTool(run_export, require_confirmation=True)],
        ),
        resumability_config=ResumabilityConfig(is_resumable=True),
    )

    # 3. LongRunningFunctionTool (3-turn pending dict & 2-turn None)
    def start_job_dict(table: str) -> dict[str, str]:
        return {"status": "pending", "job_id": f"job-{table}"}

    def start_job_none(table: str) -> None:
        return None

    # 4. Structured output_schema + live connection
    class KpiRow(BaseModel):
        category: str
        orders: int

    schema_llm = ScriptedLlm(
        script_data={
            "turns": [{"schema_json": {"category": "Jeans", "orders": 1190}}],
            "live_responses": ["[offline] Live audio transcript ready."],
        }
    )
    schema_agent = LlmAgent(name="schema_agent", model=schema_llm, output_schema=KpiRow)

    async def _run_all() -> None:
        with offline_mode_context(True):
            llm = ScriptedLlm(
                script_data={
                    "turns": [
                        {"transfer_to_agent": "bq_specialist"},
                        {"text": "[offline] Specialist answered KPI query."},
                    ]
                }
            )
            patch_agent_models(router, llm)
            runner = InMemoryRunner(agent=router, app_name="transfer_app")
            await runner.session_service.create_session(app_name="transfer_app", user_id="u1", session_id="s1")
            msg = types.Content(role="user", parts=[types.Part.from_text(text="Revenue?")])
            evs = [e async for e in runner.run_async(user_id="u1", session_id="s1", new_message=msg)]
            assert "Specialist answered KPI query." in extract_final_text(evs)

        confirm_runner = InMemoryRunner(app=confirm_app)
        await confirm_runner.session_service.create_session(
            app_name="confirm_app", user_id="u1", session_id="s1"
        )
        confirm_call_id = ""
        msg1 = types.Content(role="user", parts=[types.Part.from_text(text="Export now")])
        async for ev in confirm_runner.run_async(user_id="u1", session_id="s1", new_message=msg1):
            for part in getattr(getattr(ev, "content", None), "parts", None) or []:
                fc = getattr(part, "function_call", None)
                if fc and fc.name == "adk_request_confirmation":
                    confirm_call_id = str(fc.id)
        assert confirm_call_id
        assert executed_sql == []

        resume_msg = types.Content(
            role="user",
            parts=[
                types.Part(
                    function_response=types.FunctionResponse(
                        id=confirm_call_id,
                        name="adk_request_confirmation",
                        response={"confirmed": True},
                    )
                )
            ],
        )
        evs2 = [e async for e in confirm_runner.run_async(user_id="u1", session_id="s1", new_message=resume_msg)]
        assert "Export confirmed and executed." in extract_final_text(evs2)
        assert executed_sql == ["SELECT 1"]

        async def _run_lro(fn: Any, turns: list[dict[str, Any]]) -> tuple[list[Any], list[Any], str]:
            lro_llm = ScriptedLlm(script_data={"turns": turns})
            lro_app = App(
                name="lro_app",
                root_agent=LlmAgent(name="lro_agent", model=lro_llm, tools=[LongRunningFunctionTool(fn)]),
                resumability_config=ResumabilityConfig(is_resumable=True),
            )
            lro_runner = InMemoryRunner(app=lro_app)
            await lro_runner.session_service.create_session(app_name="lro_app", user_id="u1", session_id="s1")
            lro_id = ""
            turn1_events: list[Any] = []
            msg_start = types.Content(role="user", parts=[types.Part.from_text(text="Start job")])
            async for ev in lro_runner.run_async(user_id="u1", session_id="s1", new_message=msg_start):
                turn1_events.append(ev)
                if getattr(ev, "long_running_tool_ids", None):
                    lro_id = next(iter(ev.long_running_tool_ids))
            assert lro_id
            lro_resume = types.Content(
                role="user",
                parts=[
                    types.Part(
                        function_response=types.FunctionResponse(
                            id=lro_id,
                            name=fn.__name__,
                            response={"status": "done", "rows": 42},
                        )
                    )
                ],
            )
            evs_resume = [
                e async for e in lro_runner.run_async(user_id="u1", session_id="s1", new_message=lro_resume)
            ]
            session = await lro_runner.session_service.get_session(
                app_name="lro_app", user_id="u1", session_id="s1"
            )
            all_session_events = list(getattr(session, "events", None) or [])
            return turn1_events, all_session_events, extract_final_text(evs_resume)

        t1_dict, full_dict, lro_dict_out = await _run_lro(
            start_job_dict,
            [
                {"function_call": {"name": "start_job_dict", "args": {"table": "orders"}}},
                {"text": "[offline] Pending ack"},
                {"text": "[offline] LRO dict completed"},
            ],
        )
        assert "LRO dict completed" in lro_dict_out
        # Regression check (R1 Finding 3B): pause-only (even dict-return pending) MUST fail long_running_resumed
        assert evaluate_expectations({"long_running_resumed": True}, events=t1_dict, final_text="", state={})
        assert evaluate_expectations({"long_running_resumed": True}, events=full_dict, final_text="", state={}) == []
        assert evaluate_expectations(
            {"long_running_resumed": True},
            events=full_dict,
            final_text="",
            state={},
            extra={"long_running_resumed": False},
        )

        t1_none, full_none, lro_none_out = await _run_lro(
            start_job_none,
            [
                {"function_call": {"name": "start_job_none", "args": {"table": "orders"}}},
                {"text": "[offline] LRO none completed"},
            ],
        )
        assert "LRO none completed" in lro_none_out
        assert evaluate_expectations({"long_running_resumed": True}, events=t1_none, final_text="", state={})
        assert evaluate_expectations({"long_running_resumed": True}, events=full_none, final_text="", state={}) == []

        schema_runner = InMemoryRunner(agent=schema_agent, app_name="schema_app")
        await schema_runner.session_service.create_session(app_name="schema_app", user_id="u1", session_id="s1")
        schema_msg = types.Content(role="user", parts=[types.Part.from_text(text="Top row?")])
        schema_evs = [
            e async for e in schema_runner.run_async(user_id="u1", session_id="s1", new_message=schema_msg)
        ]

        live_texts: list[str] = []
        from google.adk.models.llm_request import LlmRequest

        async with schema_llm.connect(LlmRequest()) as conn:
            async for resp in conn.receive():
                if resp.content and resp.content.parts and resp.content.parts[0].text:
                    live_texts.append(resp.content.parts[0].text)
        assert json.loads(extract_final_text(schema_evs)) == {"category": "Jeans", "orders": 1190}
        assert live_texts == ["[offline] Live audio transcript ready."]

    asyncio.run(_run_all())


def test_patch_agent_models_refuses_without_offline_mode() -> None:
    agent = LlmAgent(name="live_agent", model="gemini-3.8-flash")
    with pytest.raises(OfflineModeRequiredError):
        patch_agent_models(agent, ScriptedLlm())


def test_demo_harness_live_exit_2_offline_pass_and_expect_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("PROJECT_ID", raising=False)
    monkeypatch.delenv("GCP_PROJECT_ID", raising=False)
    monkeypatch.delenv("CLOUDSDK_CORE_PROJECT", raising=False)

    def _build(_cfg: Any, _offline: bool) -> LlmAgent:
        def get_revenue(category: str) -> dict[str, Any]:
            return {"category": category, "revenue_usd": 184250.0}

        return LlmAgent(
            name="thelook_analyst",
            model="gemini-3.8-flash",
            tools=[get_revenue],
        )

    async def _run_cases() -> None:
        # 1. Missing live credentials without --offline -> exit code 2
        with pytest.raises(SystemExit) as live_exc:
            await run_lesson_demo_async(
                lesson_name="l01_1_test",
                lesson_dir=tmp_path,
                build_fn=_build,
                prompts=["Top revenue?"],
                argv=[],
            )
        assert live_exc.value.code == 2

        # 2. Matching offline_script.json expectations -> passes all 6 stages and restores offline mode
        (tmp_path / "offline_script.json").write_text(
            json.dumps(
                {
                    "turns": [
                        {"function_call": {"name": "get_revenue", "args": {"category": "Outerwear & Coats"}}},
                        {"text": "[offline] Outerwear & Coats generated $184,250."},
                    ],
                    "expect": {
                        "final_contains": ["184,250"],
                        "tools_called": ["get_revenue"],
                        "min_events": 3,
                    },
                }
            ),
            encoding="utf-8",
        )
        break_called: list[bool] = []
        result = await run_lesson_demo_async(
            lesson_name="l01_1_test",
            lesson_dir=tmp_path,
            build_fn=_build,
            prompts=["Top revenue?"],
            break_it_fn=lambda _cfg, _off: break_called.append(True) or "[offline] Controlled break-it OK",
            argv=["--offline"],
        )
        assert result["offline"] is True
        assert "184,250" in result["final_text"]
        assert break_called == [True]
        assert is_offline_mode() is False
        assert "ADK_OFFLINE" not in os.environ

        # 3. Failing expect block -> non-zero exit code 1 and still restores offline mode
        (tmp_path / "offline_script.json").write_text(
            json.dumps(
                {
                    "turns": [{"text": "[offline] Incomplete answer"}],
                    "expect": {"final_contains": ["MUST_EXIST_TOKEN"]},
                }
            ),
            encoding="utf-8",
        )
        with pytest.raises(SystemExit) as fail_exc:
            await run_lesson_demo_async(
                lesson_name="l01_1_test",
                lesson_dir=tmp_path,
                build_fn=_build,
                prompts=["Top revenue?"],
                argv=["--offline"],
            )
        assert fail_exc.value.code == 1
        assert is_offline_mode() is False
        assert "ADK_OFFLINE" not in os.environ

    asyncio.run(_run_cases())


def test_patch_agent_models_walks_workflow_agent_tool_and_turns_by_agent() -> None:
    from google.adk.tools import AgentTool
    from google.adk.workflow import Workflow

    helper = LlmAgent(name="helper_agent", model="gemini-3.8-flash", instruction="ROLE:HELPER")
    writer = LlmAgent(
        name="writer_agent",
        model="gemini-3.8-flash",
        instruction="ROLE:WRITER",
        tools=[AgentTool(agent=helper, include_plugins=False)],
    )
    wf = Workflow(
        name="kpi_workflow",
        edges=[("START", writer)],
    )
    app = App(name="wf_app", root_agent=wf)

    with offline_mode_context(True):
        llm = ScriptedLlm(
            script_data={
                "turns_by_agent": {
                    "ROLE:WRITER": [
                        {"function_call": {"name": "helper_agent", "args": {"request": "kpi"}}},
                        {"text": "[offline] Writer completed with helper summary."},
                    ],
                    "ROLE:HELPER": [
                        {"text": "[offline] Helper computed $184,250."},
                    ],
                }
            }
        )
        patch_agent_models(app, llm)
        assert writer.model is llm
        assert helper.model is llm

        async def _run_wf() -> list[Any]:
            runner = InMemoryRunner(app=app)
            await runner.session_service.create_session(app_name="wf_app", user_id="u1", session_id="s1")
            msg = types.Content(role="user", parts=[types.Part.from_text(text="Run workflow")])
            return [e async for e in runner.run_async(user_id="u1", session_id="s1", new_message=msg)]

        events = asyncio.run(_run_wf())
        final_text = extract_final_text(events)
        assert "Writer completed" in final_text

        failures = evaluate_expectations(
            {
                "final_contains": ["Writer completed"],
                "final_not_contains": ["ERROR"],
                "tools_called": ["helper_agent"],
                "tools_not_called": ["forbidden_tool"],
                "state_keys": ["phase"],
                "state_equals": {"phase": "done"},
                "max_parallel_workers": 4,
                "dlp_masked": True,
                "catalog_blocked": True,
                "pubsub_acked": True,
                "eventarc_published": True,
                "route_taken": "high_severity",
            },
            events=events,
            final_text=final_text,
            state={"phase": "done"},
            extra={
                "max_parallel_workers": 2,
                "dlp_masked": True,
                "catalog_blocked": True,
                "pubsub_acked": True,
                "eventarc_published": True,
                "route_taken": "high_severity",
            },
        )
        assert failures == []


def test_run_lesson_demo_argv_none_reads_sys_argv_and_explicit_empty_ignores_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("PROJECT_ID", raising=False)
    monkeypatch.delenv("GCP_PROJECT_ID", raising=False)
    monkeypatch.delenv("CLOUDSDK_CORE_PROJECT", raising=False)

    (tmp_path / "offline_script.json").write_text(
        json.dumps(
            {
                "turns": [{"text": "[offline] Parsed --offline from sys.argv[1:]."}],
                "expect": {"final_contains": ["sys.argv[1:]"]},
            }
        ),
        encoding="utf-8",
    )

    def _build(_cfg: AdkLabConfig, offline: bool = False) -> LlmAgent:
        assert offline is True
        return LlmAgent(name="argv_test_agent", model="gemini-3.8-flash")

    monkeypatch.setattr(sys, "argv", ["demo.py", "--offline"])

    # 1. argv=None must read sys.argv[1:] and honor --offline, then restore live-default mode
    result = run_lesson_demo(
        lesson_name="l00_argv_none",
        lesson_dir=tmp_path,
        build_fn=_build,
        prompts=["Check argv"],
        argv=None,
    )
    assert result["offline"] is True
    assert "sys.argv[1:]" in result["final_text"]
    assert is_offline_mode() is False
    assert "ADK_OFFLINE" not in os.environ

    # 2. Explicit argv=[] must ignore sys.argv[1:] and attempt live preflight (exit code 2) without manual reset
    with pytest.raises(SystemExit) as live_exc:
        run_lesson_demo(
            lesson_name="l00_argv_empty",
            lesson_dir=tmp_path,
            build_fn=_build,
            prompts=["Check argv"],
            argv=[],
        )
    assert live_exc.value.code == 2


def test_run_lesson_demo_supports_positional_and_keyword_only_builders(
    tmp_path: Path,
) -> None:
    (tmp_path / "offline_script.json").write_text(
        json.dumps(
            {
                "turns": [{"text": "[offline] Builder contract verified."}],
                "expect": {"final_contains": ["Builder contract verified"]},
            }
        ),
        encoding="utf-8",
    )

    observed: list[tuple[str, bool]] = []

    def build_cfg_pos_or_kw(cfg: AdkLabConfig, offline: bool = False) -> LlmAgent:
        assert isinstance(cfg, AdkLabConfig)
        observed.append(("cfg_pos_or_kw", offline))
        return LlmAgent(name="agent_cfg_pos_or_kw", model="gemini-3.8-flash")

    def build_cfg_kw_only(cfg: AdkLabConfig, *, offline: bool = False) -> LlmAgent:
        assert isinstance(cfg, AdkLabConfig)
        observed.append(("cfg_kw_only", offline))
        return LlmAgent(name="agent_cfg_kw_only", model="gemini-3.8-flash")

    def build_agent_pos_or_kw(offline: bool = False) -> LlmAgent:
        observed.append(("agent_pos_or_kw", offline))
        return LlmAgent(name="agent_pos_or_kw", model="gemini-3.8-flash")

    def build_agent_kw_only(*, offline: bool = False) -> LlmAgent:
        observed.append(("agent_kw_only", offline))
        return LlmAgent(name="agent_kw_only", model="gemini-3.8-flash")

    break_it_seen: list[bool] = []

    def break_it_kw_only(cfg: AdkLabConfig, *, offline: bool = False) -> str:
        assert isinstance(cfg, AdkLabConfig)
        break_it_seen.append(offline)
        return "[offline] Keyword-only break-it ok"

    cfg = AdkLabConfig()
    for builder in (
        build_cfg_pos_or_kw,
        build_agent_pos_or_kw,
        build_agent_kw_only,
    ):
        built = _invoke_stage_fn(builder, cfg, True)
        assert isinstance(built, LlmAgent)
    assert _invoke_stage_fn(break_it_kw_only, cfg, True) == "[offline] Keyword-only break-it ok"

    # End-to-end demo run with keyword-only builder and keyword-only break_it_fn
    res = run_lesson_demo(
        lesson_name="l00_build_cfg_kw_only",
        lesson_dir=tmp_path,
        build_fn=build_cfg_kw_only,
        prompts=["Verify builder"],
        break_it_fn=break_it_kw_only,
        argv=["--offline"],
    )
    assert res["offline"] is True
    assert "Builder contract verified" in res["final_text"]
    assert is_offline_mode() is False
    assert observed == [
        ("cfg_pos_or_kw", True),
        ("agent_pos_or_kw", True),
        ("agent_kw_only", True),
        ("cfg_kw_only", True),
    ]
    assert break_it_seen == [True, True]


def test_evaluate_expectations_long_running_resumed_synthetic_events() -> None:
    pause_ev = SimpleNamespace(long_running_tool_ids={"lro-1"}, content=None)
    pending_resp_ev = SimpleNamespace(
        long_running_tool_ids=None,
        content=SimpleNamespace(
            parts=[
                SimpleNamespace(
                    function_response=SimpleNamespace(
                        id="lro-1",
                        name="start_job",
                        response={"status": "pending"},
                    )
                )
            ]
        ),
    )
    done_resp_ev = SimpleNamespace(
        long_running_tool_ids=None,
        content=SimpleNamespace(
            parts=[
                SimpleNamespace(
                    function_response=SimpleNamespace(
                        id="lro-1",
                        name="start_job",
                        response={"status": "done", "rows": 10},
                    )
                )
            ]
        ),
    )
    assert evaluate_expectations({"long_running_resumed": True}, events=[pause_ev], final_text="", state={})
    assert evaluate_expectations(
        {"long_running_resumed": True},
        events=[pause_ev, pending_resp_ev],
        final_text="",
        state={},
    )
    assert (
        evaluate_expectations(
            {"long_running_resumed": True},
            events=[pause_ev, pending_resp_ev, done_resp_ev],
            final_text="",
            state={},
        )
        == []
    )
    assert evaluate_expectations(
        {"long_running_resumed": True},
        events=[pause_ev, done_resp_ev],
        final_text="",
        state={},
        extra={"long_running_resumed": False},
    )

    authored_pause = SimpleNamespace(author="agent_a", long_running_tool_ids={"lro-2"}, content=None)
    agent_initial_resp = SimpleNamespace(
        author="agent_a",
        long_running_tool_ids=None,
        content=SimpleNamespace(
            parts=[
                SimpleNamespace(
                    function_response=SimpleNamespace(
                        id="lro-2",
                        name="start_job",
                        response={"ticket": "op-42"},
                    )
                )
            ]
        ),
    )
    user_resume_resp = SimpleNamespace(
        author="user",
        long_running_tool_ids=None,
        content=SimpleNamespace(
            parts=[
                SimpleNamespace(
                    function_response=SimpleNamespace(
                        id="lro-2",
                        name="start_job",
                        response={"ticket": "op-42", "rows": 5},
                    )
                )
            ]
        ),
    )
    assert evaluate_expectations(
        {"long_running_resumed": True},
        events=[authored_pause, agent_initial_resp],
        final_text="",
        state={},
    )
    assert (
        evaluate_expectations(
            {"long_running_resumed": True},
            events=[authored_pause, agent_initial_resp, user_resume_resp],
            final_text="",
            state={},
        )
        == []
    )


def test_patch_agent_models_walks_node_tool_workflow_parallel_worker_and_sub_nodes() -> None:
    from google.adk.workflow import START, Workflow, node

    class CategoryQuery(BaseModel):
        category: str

    nested_specialist = LlmAgent(
        name="nested_specialist",
        model="gemini-3.8-flash",
        instruction="ROLE:NESTED_SPEC",
    )
    wf_analyst = LlmAgent(
        name="wf_analyst",
        model="gemini-3.8-flash",
        instruction="ROLE:WF_ANALYST",
        input_schema=CategoryQuery,
        sub_agents=[nested_specialist],
    )
    # Leave Workflow.input_schema unset so ADK 2.15 NodeTool infers it and copies the Workflow
    kpi_workflow = Workflow(
        name="thelook_kpi_workflow",
        edges=[(START, wf_analyst)],
    )
    coordinator = LlmAgent(
        name="thelook_coordinator",
        model="gemini-3.8-flash",
        instruction="ROLE:COORDINATOR",
        tools=[kpi_workflow],
    )
    assert type(coordinator.tools[0]).__name__ == "NodeTool"

    parallel_worker_node = node(
        LlmAgent(
            name="parallel_reviewer",
            model="gemini-3.8-flash",
            instruction="ROLE:PAR_REVIEWER",
        ),
        parallel_worker=True,
        max_parallel_workers=2,
    )
    parallel_workflow = Workflow(
        name="thelook_parallel_workflow",
        edges=[(START, parallel_worker_node)],
    )

    # Also exercise duck-typed custom container with sub_nodes + agent + sub_agents
    class _CustomSubNode:
        def __init__(self, agent: LlmAgent, sub_nodes: list[Any] | None = None) -> None:
            self.agent = agent
            self.sub_nodes = list(sub_nodes or [])

    leaf_agent = LlmAgent(name="leaf_agent", model="gemini-3.8-flash", instruction="ROLE:LEAF")
    branch_agent = LlmAgent(
        name="branch_agent",
        model="gemini-3.8-flash",
        instruction="ROLE:BRANCH",
        sub_agents=[leaf_agent],
    )
    custom_root = _CustomSubNode(
        agent=LlmAgent(name="custom_head", model="gemini-3.8-flash", instruction="ROLE:HEAD"),
        sub_nodes=[_CustomSubNode(agent=branch_agent)],
    )

    with offline_mode_context(True):
        llm = ScriptedLlm(
            script_data={
                "turns_by_agent": {
                    "ROLE:COORDINATOR": [
                        {
                            "function_call": {
                                "name": "thelook_kpi_workflow",
                                "args": {"category": "Outerwear & Coats"},
                            }
                        },
                        {"text": "[offline] Coordinator synthesized NodeTool KPI result: $184,250."},
                    ],
                    "ROLE:WF_ANALYST": [
                        {"text": "[offline] Outerwear & Coats KPI revenue: $184,250."},
                    ],
                }
            }
        )
        patch_agent_models(coordinator, llm)
        patch_agent_models(parallel_workflow, llm)
        patch_agent_models(custom_root, llm)

        assert coordinator.model is llm
        wrapped_wf = coordinator.tools[0].node
        wf_llm_nodes = [n for n in wrapped_wf.graph.nodes if getattr(n, "name", "") == "wf_analyst"]
        assert len(wf_llm_nodes) == 1
        assert wf_llm_nodes[0].model is llm
        assert wf_llm_nodes[0].sub_agents[0].model is llm

        # Verify parallel worker inner cloned LlmAgent was patched
        pw_nodes = [n for n in parallel_workflow.graph.nodes if getattr(n, "name", "") == "parallel_reviewer"]
        assert len(pw_nodes) == 1
        assert pw_nodes[0]._node.model is llm

        # Verify custom sub_nodes container agents were patched
        assert custom_root.agent.model is llm
        assert branch_agent.model is llm
        assert leaf_agent.model is llm

        # Execute the NodeTool-wrapped Workflow end-to-end inside InMemoryRunner
        async def _run_node_tool_workflow() -> list[Any]:
            runner = InMemoryRunner(agent=coordinator, app_name="node_tool_app")
            await runner.session_service.create_session(
                app_name="node_tool_app", user_id="u1", session_id="s1"
            )
            msg = types.Content(role="user", parts=[types.Part.from_text(text="Summarize Outerwear KPI")])
            return [e async for e in runner.run_async(user_id="u1", session_id="s1", new_message=msg)]

        events = asyncio.run(_run_node_tool_workflow())
        final_text = extract_final_text(events)
        assert "184,250" in final_text
        assert "NodeTool KPI result" in final_text


def test_bind_live_model_locations_routes_global_and_regional_without_mutating_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import adk_lab.demo as demo_mod
    from google.adk.models import Gemini
    from google.adk.tools import AgentTool
    from google.adk.workflow import START, Workflow

    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    cfg_regional = AdkLabConfig(
        project_id="acme-live-demo-01",
        location="us-central1",
        use_enterprise=True,
    )

    flash_agent = LlmAgent(name="flash_agent", model="gemini-3.8-flash")
    live_agent = LlmAgent(name="live_agent", model="gemini-3.8-live")
    lite_tool_agent = LlmAgent(name="lite_tool_agent", model="gemini-3.5-flash-lite")
    pro_wf_agent = LlmAgent(name="pro_wf_agent", model="gemini-4-argon")
    pinned_agent = LlmAgent(
        name="pinned_agent",
        model=Gemini(model="gemini-3.8-flash", client_kwargs={"location": "europe-west4"}),
    )
    custom_agent = LlmAgent(name="custom_agent", model="custom-non-routed-model")
    wf = Workflow(name="pro_wf", edges=[(START, pro_wf_agent)])
    root = LlmAgent(
        name="root_coord",
        model="gemini-3.8-flash",
        sub_agents=[flash_agent, live_agent, pinned_agent, custom_agent],
        tools=[AgentTool(agent=lite_tool_agent, include_plugins=False), wf],
    )
    app = App(name="mixed_routing_app", root_agent=root)

    routed = demo_mod.bind_live_model_locations(app, cfg_regional)
    assert os.environ["GOOGLE_CLOUD_LOCATION"] == "us-central1"
    assert ("gemini-3.8-flash", "global") in routed
    assert ("gemini-3.5-flash-lite", "global") in routed
    assert ("gemini-4-argon", "global") in routed
    assert isinstance(root.model, Gemini)
    assert root.model.client_kwargs == {"location": "global"}
    assert isinstance(flash_agent.model, Gemini)
    assert flash_agent.model.client_kwargs == {"location": "global"}
    assert isinstance(lite_tool_agent.model, Gemini)
    assert lite_tool_agent.model.client_kwargs == {"location": "global"}
    # Workflow node inside NodeTool was also bound
    wf_nodes = [n for n in root.tools[1].node.graph.nodes if getattr(n, "name", "") == "pro_wf_agent"]
    assert len(wf_nodes) == 1
    assert isinstance(wf_nodes[0].model, Gemini)
    assert wf_nodes[0].model.client_kwargs == {"location": "global"}
    # Regional live model stays untouched when env is already us-central1
    assert live_agent.model == "gemini-3.8-live"
    # Explicit user override and custom non-routed model remain untouched
    assert pinned_agent.model.client_kwargs == {"location": "europe-west4"}
    assert custom_agent.model == "custom-non-routed-model"

    # Global env routes gemini-3.8-live to resource_region without mutating GOOGLE_CLOUD_LOCATION
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "global")
    cfg_global = AdkLabConfig(
        project_id="acme-live-demo-01",
        location="global",
        resource_region="europe-west4",
        use_enterprise=True,
    )
    live_only = LlmAgent(name="live_only", model="gemini-3.8-live")
    flash_only = LlmAgent(name="flash_only", model="gemini-3.8-flash")
    routed_global = demo_mod.bind_live_model_locations(
        LlmAgent(name="global_root", model="gemini-3.8-flash", sub_agents=[live_only, flash_only]),
        cfg_global,
    )
    assert os.environ["GOOGLE_CLOUD_LOCATION"] == "global"
    assert routed_global == [("gemini-3.8-live", "europe-west4")]
    assert isinstance(live_only.model, Gemini)
    assert live_only.model.client_kwargs == {"location": "europe-west4"}
    assert flash_only.model == "gemini-3.8-flash"

    # Non-enterprise (API-key) mode skips Vertex location binding
    cfg_api_key = AdkLabConfig(project_id="", location="us-central1", use_enterprise=False)
    api_key_agent = LlmAgent(name="api_key_agent", model="gemini-3.8-flash")
    assert demo_mod.bind_live_model_locations(api_key_agent, cfg_api_key) == []
    assert api_key_agent.model == "gemini-3.8-flash"

    # Live Stage 2 integration in run_lesson_demo_async (zero network calls)
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    monkeypatch.setattr(demo_mod, "verify_gcp_preflight", lambda **_kw: cfg_regional)
    monkeypatch.setattr(
        demo_mod,
        "teardown_owner",
        lambda *_a, **_kw: {"deleted": [], "errors": [], "remaining_active": 0},
    )
    observed_models: list[Any] = []

    async def _fake_runner(
        target: Any,
        _prompts: list[str],
        _run_cfg: Any,
        _cfg: AdkLabConfig,
        _offline: bool,
    ) -> dict[str, Any]:
        observed_models.append(target.model)
        return {"events": [], "state": {}, "extra": {}}

    asyncio.run(
        run_lesson_demo_async(
            lesson_name="l01_live_route_check",
            lesson_dir=tmp_path,
            build_fn=lambda _cfg, _offline: LlmAgent(name="live_demo_agent", model="gemini-3.8-flash"),
            prompts=["Ping"],
            runner_fn=_fake_runner,
            argv=[],
        )
    )
    out = capsys.readouterr().out
    assert os.environ["GOOGLE_CLOUD_LOCATION"] == "us-central1"
    assert len(observed_models) == 1
    assert isinstance(observed_models[0], Gemini)
    assert observed_models[0].client_kwargs == {"location": "global"}
    assert "gemini-3.8-flash -> global" in out
    assert "us-central1" in out


def test_bind_live_model_locations_preserves_overrides_and_invalidates_cached_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import adk_lab.demo as demo_mod
    from google.adk.models import Gemini
    from google.auth.credentials import AnonymousCredentials

    monkeypatch.setenv("GOOGLE_GENAI_USE_ENTERPRISE", "TRUE")
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "acme-live-demo-01")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    cfg_regional = AdkLabConfig(
        project_id="acme-live-demo-01",
        location="us-central1",
        use_enterprise=True,
    )

    # 1. Explicit Gemini API / Express Mode / custom http_options.base_url overrides stay untouched
    vertex_false_agent = LlmAgent(
        name="vertex_false_agent",
        model=Gemini(
            model="gemini-3.8-flash",
            client_kwargs={"vertexai": False, "api_key": "fake-gemini-key"},
        ),
    )
    enterprise_false_agent = LlmAgent(
        name="enterprise_false_agent",
        model=Gemini(
            model="gemini-3.8-flash",
            client_kwargs={"enterprise": False, "api_key": "fake-gemini-key"},
        ),
    )
    express_key_agent = LlmAgent(
        name="express_key_agent",
        model=Gemini(
            model="gemini-3.8-flash",
            client_kwargs={"api_key": "fake-express-key"},
        ),
    )
    dict_base_url_agent = LlmAgent(
        name="dict_base_url_agent",
        model=Gemini(
            model="gemini-3.8-flash",
            client_kwargs={"http_options": {"base_url": "https://proxy.example.invalid"}},
        ),
    )
    obj_base_url_agent = LlmAgent(
        name="obj_base_url_agent",
        model=Gemini(
            model="gemini-3.8-flash",
            client_kwargs={"http_options": types.HttpOptions(base_url="https://proxy.example.invalid")},
        ),
    )
    timeout_only_agent = LlmAgent(
        name="timeout_only_agent",
        model=Gemini(
            model="gemini-3.8-flash",
            client_kwargs={"http_options": types.HttpOptions(timeout=30)},
        ),
    )

    overrides_root = LlmAgent(
        name="overrides_root",
        model="custom-non-routed-model",
        sub_agents=[
            vertex_false_agent,
            enterprise_false_agent,
            express_key_agent,
            dict_base_url_agent,
            obj_base_url_agent,
            timeout_only_agent,
        ],
    )
    routed = demo_mod.bind_live_model_locations(overrides_root, cfg_regional)
    assert routed == [("gemini-3.8-flash", "global")]

    for preserved in (
        vertex_false_agent,
        enterprise_false_agent,
        express_key_agent,
        dict_base_url_agent,
        obj_base_url_agent,
    ):
        assert isinstance(preserved.model, Gemini)
        assert "location" not in (preserved.model.client_kwargs or {})

    # Both Gemini API overrides still construct api_client cleanly without ValueError
    assert vertex_false_agent.model.api_client.vertexai is False
    assert enterprise_false_agent.model.api_client.vertexai is False
    # Non-base_url http_options still receives global location while preserving timeout
    assert timeout_only_agent.model.client_kwargs["location"] == "global"
    assert timeout_only_agent.model.client_kwargs["http_options"].timeout == 30

    # 2. Pre-accessed Gemini.api_client must NOT retain a stale regional client after binding
    prewarmed_gemini = Gemini(
        model="gemini-3.8-flash",
        api_version="v1",
        client_kwargs={"credentials": AnonymousCredentials()},
    )
    before_client = prewarmed_gemini.api_client
    before_live_client = prewarmed_gemini._live_api_client
    assert before_client._api_client.location == "us-central1"
    assert before_client._api_client._http_options.base_url == "https://us-central1-aiplatform.googleapis.com/"

    prewarmed_agent = LlmAgent(name="prewarmed_agent", model=prewarmed_gemini)
    routed_prewarmed = demo_mod.bind_live_model_locations(prewarmed_agent, cfg_regional)
    assert routed_prewarmed == [("gemini-3.8-flash", "global")]
    assert isinstance(prewarmed_agent.model, Gemini)
    assert prewarmed_agent.model.api_version == "v1"
    assert prewarmed_agent.model.client_kwargs["location"] == "global"

    after_client = prewarmed_agent.model.api_client
    after_live_client = prewarmed_agent.model._live_api_client
    assert after_client is not before_client
    assert after_client._api_client.location == "global"
    assert after_client._api_client._http_options.base_url == "https://aiplatform.googleapis.com/"
    assert after_live_client is not before_live_client
    assert after_live_client._api_client.location == "global"
    assert after_live_client._api_client._http_options.base_url == "https://aiplatform.googleapis.com/"


def test_bind_live_model_locations_empty_env_default_and_adk_215_edge_traversal() -> None:
    import adk_lab.demo as demo_mod
    from google.adk.models import Gemini
    from google.adk.workflow import START
    from google.adk.workflow._graph import Edge

    cfg_regional = AdkLabConfig(
        project_id="acme-live-demo-01",
        location="us-central1",
        use_enterprise=True,
    )

    # 1. Direct call with env={} defaults unset GOOGLE_CLOUD_LOCATION to "global" (matching google.genai.Client)
    live_agent = LlmAgent(name="live_empty_env", model="gemini-3.8-live")
    flash_agent = LlmAgent(name="flash_empty_env", model="gemini-3.8-flash")
    routed_empty = demo_mod.bind_live_model_locations(
        LlmAgent(name="empty_env_root", model="gemini-3.8-flash", sub_agents=[live_agent, flash_agent]),
        cfg_regional,
        env={},
    )
    assert routed_empty == [("gemini-3.8-live", "us-central1")]
    assert isinstance(live_agent.model, Gemini)
    assert live_agent.model.client_kwargs == {"location": "us-central1"}
    assert flash_agent.model == "gemini-3.8-flash"

    # Non-canonical GLOBAL in env MUST explicitly bind both flash -> global and live -> us-central1
    # so google-genai never constructs https://GLOBAL-aiplatform.googleapis.com/.
    live_upper = LlmAgent(name="live_upper_global", model="gemini-3.8-live")
    flash_upper = LlmAgent(name="flash_upper_global", model="gemini-3.8-flash")
    routed_upper = demo_mod.bind_live_model_locations(
        LlmAgent(name="upper_root", model="gemini-3.8-flash", sub_agents=[live_upper, flash_upper]),
        cfg_regional,
        env={"GOOGLE_CLOUD_LOCATION": "GLOBAL"},
    )
    assert routed_upper == [("gemini-3.8-flash", "global"), ("gemini-3.8-live", "us-central1")]
    assert isinstance(live_upper.model, Gemini)
    assert live_upper.model.client_kwargs == {"location": "us-central1"}
    assert isinstance(flash_upper.model, Gemini)
    assert flash_upper.model.client_kwargs == {"location": "global"}

    # 2. ADK 2.15.0 Edge(from_node=..., to_node=...) and nested route dicts/tuples + cycle safety
    edge_agent = LlmAgent(name="edge_target_agent", model="gemini-3.8-flash")
    route_agent = LlmAgent(name="route_target_agent", model="gemini-3.5-flash-lite")
    cyclic_a = SimpleNamespace(from_node=START, to_node=None, route={"branch": (route_agent,)})
    cyclic_b = SimpleNamespace(from_node=cyclic_a, to_node=cyclic_a, route=None)
    cyclic_a.to_node = cyclic_b

    edge_container = SimpleNamespace(
        edges=[
            Edge(from_node=START, to_node=edge_agent),
            cyclic_a,
        ]
    )
    routed_edges = demo_mod.bind_live_model_locations(
        edge_container,
        cfg_regional,
        env={"GOOGLE_CLOUD_LOCATION": "us-central1"},
    )
    assert ("gemini-3.8-flash", "global") in routed_edges
    assert ("gemini-3.5-flash-lite", "global") in routed_edges
    assert isinstance(edge_agent.model, Gemini)
    assert edge_agent.model.client_kwargs == {"location": "global"}
    assert isinstance(route_agent.model, Gemini)
    assert route_agent.model.client_kwargs == {"location": "global"}


def test_bind_live_model_locations_non_canonical_env_routes_to_lowercase_genai_urls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import adk_lab.demo as demo_mod
    import google.auth
    from google.adk.models import Gemini
    from google.auth.credentials import AnonymousCredentials

    monkeypatch.setattr(
        google.auth,
        "default",
        lambda scopes=None: (AnonymousCredentials(), "acme-live-demo-01"),
    )
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "acme-live-demo-01")
    monkeypatch.setenv("GOOGLE_GENAI_USE_ENTERPRISE", "TRUE")
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")

    cases = (
        ("GLOBAL", "gemini-3.8-flash", "global", "global", "https://aiplatform.googleapis.com/"),
        ("Global", "gemini-3.8-flash", "global", "global", "https://aiplatform.googleapis.com/"),
        ("   ", "gemini-3.8-flash", "us-central1", "global", "https://aiplatform.googleapis.com/"),
        (
            " us-central1 ",
            "gemini-3.8-live",
            "us-central1",
            "us-central1",
            "https://us-central1-aiplatform.googleapis.com/",
        ),
        (
            "US-CENTRAL1",
            "gemini-3.8-live",
            "us-central1",
            "us-central1",
            "https://us-central1-aiplatform.googleapis.com/",
        ),
    )

    seen_pipe_combos: set[tuple[str, str]] = set()
    for raw_loc, model_name, expected_applied_loc, expected_model_loc, expected_url in cases:
        raw_env = {
            "GOOGLE_CLOUD_PROJECT": "acme-live-demo-01",
            "GOOGLE_CLOUD_LOCATION": raw_loc,
            "GOOGLE_GENAI_USE_ENTERPRISE": "TRUE",
            "GOOGLE_GENAI_USE_VERTEXAI": "TRUE",
        }
        cfg = AdkLabConfig.from_env(environ=raw_env)

        # 1. Direct bind_live_model_locations against unnormalized env
        monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", raw_loc)
        direct_agent = LlmAgent(name="direct_non_canon", model=model_name)
        demo_mod.bind_live_model_locations(direct_agent, cfg, env=raw_env)
        assert isinstance(direct_agent.model, Gemini)
        assert direct_agent.model.client_kwargs == {"location": expected_model_loc}
        direct_api = direct_agent.model.api_client._api_client
        assert direct_api.location == expected_model_loc
        assert direct_api._http_options.base_url == expected_url

        # 2. Full pipeline via apply_warning_free_env + bind_live_model_locations
        applied = dict(raw_env)
        cfg.apply_warning_free_env(applied)
        assert applied["GOOGLE_CLOUD_LOCATION"] == expected_applied_loc
        monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", applied["GOOGLE_CLOUD_LOCATION"])
        pipe_agent = LlmAgent(name="pipe_non_canon", model=model_name)
        demo_mod.bind_live_model_locations(pipe_agent, cfg, env=applied)
        combo = (expected_applied_loc, model_name)
        if combo not in seen_pipe_combos:
            seen_pipe_combos.add(combo)
            resolved_model = (
                pipe_agent.model if isinstance(pipe_agent.model, Gemini) else Gemini(model=pipe_agent.model)
            )
            pipe_api = resolved_model.api_client._api_client
            assert pipe_api.location == expected_model_loc
            assert pipe_api._http_options.base_url == expected_url
