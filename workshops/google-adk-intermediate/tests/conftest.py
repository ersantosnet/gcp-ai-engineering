# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Shared pytest fixtures and subprocess helpers for workshops/google-adk-intermediate/tests/."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = WORKSHOP_DIR.parent.parent

NON_APPENDIX_LESSONS: tuple[tuple[str, str], ...] = (
    ("m01_workflow_graphs", "l01_1_sequential_workflow"),
    ("m01_workflow_graphs", "l01_2_data_passing_and_state"),
    ("m01_workflow_graphs", "l01_3_parallel_fan_out_and_join"),
    ("m01_workflow_graphs", "l01_4_conditional_routing"),
    ("m01_workflow_graphs", "l01_5_loops_and_self_correction"),
    ("m02_dynamic_and_resilient_graphs", "l02_1_dynamic_nodes_and_parallel_workers"),
    ("m02_dynamic_and_resilient_graphs", "l02_2_retries_timeouts_and_errors"),
    ("m02_dynamic_and_resilient_graphs", "l02_3_human_input_with_request_input"),
    ("m02_dynamic_and_resilient_graphs", "l02_4_testing_workflows"),
    ("m03_multi_agent_delegation", "l03_1_llm_routing_with_transfer"),
    ("m03_multi_agent_delegation", "l03_2_task_mode_delegation"),
    ("m03_multi_agent_delegation", "l03_3_workflows_as_tools_and_decision_matrix"),
    ("m04_callbacks_and_guardrails", "l04_1_agent_lifecycle_callbacks"),
    ("m04_callbacks_and_guardrails", "l04_2_tool_guardrails"),
    ("m04_callbacks_and_guardrails", "l04_3_model_callbacks_and_response_cache"),
    ("m04_callbacks_and_guardrails", "l04_4_event_actions_and_state_deltas"),
    ("m04_callbacks_and_guardrails", "l04_5_metadata_first_guardrails_with_knowledge_catalog"),
    ("m05_hitl_and_async_tools", "l05_1_tool_confirmation_with_resume"),
    ("m05_hitl_and_async_tools", "l05_2_long_running_bigquery_jobs"),
    ("m05_hitl_and_async_tools", "l05_3_parallel_tool_calling"),
    ("m05_hitl_and_async_tools", "l05_4_event_tools_pubsub_and_eventarc"),
    ("m06_capstone", "l06_1_daily_kpi_workflow"),
)

APPENDIX_LESSONS: tuple[tuple[str, str], ...] = (
    ("m90_appendix_legacy_agent_migration", "l90_1_sequential_agent"),
    ("m90_appendix_legacy_agent_migration", "l90_2_parallel_agent"),
    ("m90_appendix_legacy_agent_migration", "l90_3_loop_agent"),
)

ALL_25_LESSONS: tuple[tuple[str, str], ...] = NON_APPENDIX_LESSONS + APPENDIX_LESSONS

LEGACY_STUB_DIRS: tuple[str, ...] = (
    "actions_00_event_actions",
    "callbacks_00_lifecycle",
    "callbacks_01_tool_guardrails",
    "callbacks_02_model_guardrails_cache",
    "hitl_00_tool_confirmation",
    "loop_agent_00_deprecated",
    "loop_agent_01_workflow",
    "parallel_agent_00_googlesearch_outputkey",
    "parallel_agent_01_workflow",
    "routing_00_transfer_to_agent",
    "sequential_agent_00",
    "sequential_agent_00_workflow",
    "tools_04_long_running_async",
    "tools_05_parallel_tool_calling",
    "workflow_00_conditional_branching",
)

ScriptKey = tuple[str, tuple[str, ...], str]


@pytest.fixture(autouse=True)
def _isolated_adk_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Enforce warning-free dual enterprise env and isolated ledger for every test."""
    monkeypatch.setenv("GOOGLE_GENAI_USE_ENTERPRISE", "TRUE")
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "global")
    monkeypatch.setenv("GOOGLE_CLOUD_REGION", "us-central1")
    monkeypatch.setenv("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "false")
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    monkeypatch.setenv("ADK_LAB_LEDGER_PATH", str(tmp_path / "ledger.json"))


def run_script(
    rel_path: str,
    extra_args: list[str] | None = None,
    *,
    warning_action: str = "default::DeprecationWarning",
    env_overrides: dict[str, str | None] | None = None,
    ledger_path: Path | None = None,
    timeout: int = 90,
) -> subprocess.CompletedProcess[str]:
    """Execute a workshop script in a clean isolated Python subprocess (`-B`)."""
    script = WORKSHOP_DIR / rel_path
    env: dict[str, Any] = os.environ.copy()
    env.update(
        {
            "PYTHONDONTWRITEBYTECODE": "1",
            "MPLBACKEND": "Agg",
            "GOOGLE_GENAI_USE_ENTERPRISE": "TRUE",
            "GOOGLE_GENAI_USE_VERTEXAI": "TRUE",
            "GOOGLE_CLOUD_LOCATION": "global",
            "GOOGLE_CLOUD_REGION": "us-central1",
            "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS": "false",
        }
    )
    if ledger_path is not None:
        env["ADK_LAB_LEDGER_PATH"] = str(ledger_path)
    for key, val in (env_overrides or {}).items():
        if val is None:
            env.pop(key, None)
        else:
            env[key] = val

    cmd = [sys.executable, "-B", "-W", warning_action, str(script), *(extra_args or [])]
    return subprocess.run(
        cmd,
        cwd=script.parent,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _collect_selected_offline_specs(items: list[pytest.Item]) -> list[ScriptKey]:
    """Derive deduplicated subprocess specs required by the collected pytest items."""
    specs: dict[ScriptKey, None] = {}
    for item in items:
        orig_name = getattr(item, "originalname", item.name)
        callspec = getattr(item, "callspec", None)
        params = callspec.params if callspec is not None else {}
        if orig_name == "test_every_lesson_demo_offline_passes" and "mod_name" in params:
            mod, lesson = str(params["mod_name"]), str(params["lesson_name"])
            warn = "default::DeprecationWarning" if mod.startswith("m90_") else "error::DeprecationWarning"
            specs[(f"{mod}/{lesson}/demo.py", ("--offline",), warn)] = None
        elif orig_name == "test_every_lesson_solution_offline_passes" and "mod_name" in params:
            mod, lesson = str(params["mod_name"]), str(params["lesson_name"])
            warn = "default::DeprecationWarning" if mod.startswith("m90_") else "error::DeprecationWarning"
            specs[(f"{mod}/{lesson}/solution.py", ("--offline",), warn)] = None
        elif orig_name == "test_every_lesson_exercise_raises_not_implemented" and "mod_name" in params:
            mod, lesson = str(params["mod_name"]), str(params["lesson_name"])
            specs[(f"{mod}/{lesson}/exercise.py", (), "default::DeprecationWarning")] = None
        elif orig_name == "test_m90_appendix_lessons_emit_caller_line_workflow_deprecations" and "mod_name" in params:
            mod, lesson = str(params["mod_name"]), str(params["lesson_name"])
            specs[(f"{mod}/{lesson}/demo.py", ("--offline",), "default::DeprecationWarning")] = None
        elif orig_name == "test_l04_2_tool_guardrails_blocks_sql_and_masks_pii_with_dlp":
            specs[("m04_callbacks_and_guardrails/l04_2_tool_guardrails/demo.py", ("--offline",), "error::DeprecationWarning")] = None
        elif orig_name == "test_l04_3_model_callback_reports_zero_fabricated_cache_tokens":
            specs[("m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache/demo.py", ("--offline",), "error::DeprecationWarning")] = None
        elif orig_name == "test_l04_5_knowledge_catalog_blocks_users_and_allows_orders":
            specs[("m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/demo.py", ("--offline",), "error::DeprecationWarning")] = None
        elif orig_name == "test_l05_1_hitl_confirmation_pause_approve_and_reject":
            specs[("m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/demo.py", ("--offline",), "error::DeprecationWarning")] = None
        elif orig_name == "test_l05_2_long_running_bigquery_job_resumes_and_contrasts_2_vs_3_llm_calls":
            specs[("m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs/demo.py", ("--offline",), "error::DeprecationWarning")] = None
        elif orig_name == "test_l05_4_pubsub_ack_and_eventarc_publish":
            specs[("m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/demo.py", ("--offline",), "error::DeprecationWarning")] = None
        elif orig_name == "test_l06_1_capstone_grader_passes_solution_and_fails_exercise":
            ex_target = str(WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/exercise.py")
            specs[("m06_capstone/l06_1_daily_kpi_workflow/grade.py", ("--offline",), "error::DeprecationWarning")] = None
            specs[("m06_capstone/l06_1_daily_kpi_workflow/grade.py", ("--offline", "--target", ex_target), "error::DeprecationWarning")] = None
    return list(specs.keys())


@pytest.fixture(scope="session")
def run_cached_script(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Callable[..., subprocess.CompletedProcess[str]]:
    """Run all selected offline lesson scripts concurrently once per pytest session."""
    ledger_dir = tmp_path_factory.mktemp("intermediate_ledgers")
    specs = _collect_selected_offline_specs(list(request.session.items))
    results: dict[ScriptKey, subprocess.CompletedProcess[str]] = {}

    def _exec(idx: int, spec: ScriptKey) -> tuple[ScriptKey, subprocess.CompletedProcess[str]]:
        rel_path, extra_args, warn = spec
        proc = run_script(
            rel_path,
            list(extra_args),
            warning_action=warn,
            ledger_path=ledger_dir / f"ledger_{idx}.json",
        )
        return spec, proc

    if len(specs) > 1:
        max_workers = min(8, os.cpu_count() or 4, len(specs))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            for spec, proc in pool.map(lambda pair: _exec(*pair), enumerate(specs)):
                results[spec] = proc
    elif len(specs) == 1:
        spec, proc = _exec(0, specs[0])
        results[spec] = proc

    def _get(
        rel_path: str,
        extra_args: list[str] | None = None,
        *,
        warning_action: str = "default::DeprecationWarning",
    ) -> subprocess.CompletedProcess[str]:
        key: ScriptKey = (rel_path, tuple(extra_args or ()), warning_action)
        if key not in results:
            _, proc = _exec(len(results), key)
            results[key] = proc
        return results[key]

    return _get

