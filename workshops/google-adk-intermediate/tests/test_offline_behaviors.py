# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Offline behavior verification suite covering Modules M01-M06 and M90."""

from __future__ import annotations

import pytest

from conftest import ALL_25_LESSONS, WORKSHOP_DIR


@pytest.mark.parametrize(("mod_name", "lesson_name"), ALL_25_LESSONS)
def test_every_lesson_demo_offline_passes(
    mod_name: str, lesson_name: str, run_cached_script
) -> None:
    """Every lesson demo.py --offline must pass all offline_script.json expectations and Break-It."""
    warn_mode = (
        "default::DeprecationWarning"
        if mod_name.startswith("m90_")
        else "error::DeprecationWarning"
    )
    res = run_cached_script(
        f"{mod_name}/{lesson_name}/demo.py",
        ["--offline"],
        warning_action=warn_mode,
    )
    assert res.returncode == 0, (
        f"{mod_name}/{lesson_name}/demo.py --offline failed (rc={res.returncode})\n"
        f"STDOUT:\n{res.stdout[-1000:]}\nSTDERR:\n{res.stderr[-1000:]}"
    )
    assert "All offline_script.json expectations passed." in res.stdout


@pytest.mark.parametrize(("mod_name", "lesson_name"), ALL_25_LESSONS)
def test_every_lesson_solution_offline_passes(
    mod_name: str, lesson_name: str, run_cached_script
) -> None:
    """Every lesson solution.py --offline must exit 0."""
    warn_mode = (
        "default::DeprecationWarning"
        if mod_name.startswith("m90_")
        else "error::DeprecationWarning"
    )
    res = run_cached_script(
        f"{mod_name}/{lesson_name}/solution.py",
        ["--offline"],
        warning_action=warn_mode,
    )
    assert res.returncode == 0, (
        f"{mod_name}/{lesson_name}/solution.py --offline failed (rc={res.returncode})\n"
        f"STDOUT:\n{res.stdout[-1000:]}\nSTDERR:\n{res.stderr[-1000:]}"
    )


@pytest.mark.parametrize(("mod_name", "lesson_name"), ALL_25_LESSONS)
def test_every_lesson_exercise_raises_not_implemented(
    mod_name: str, lesson_name: str, run_cached_script
) -> None:
    """Every uncompleted learner exercise.py stub must raise NotImplementedError."""
    res = run_cached_script(
        f"{mod_name}/{lesson_name}/exercise.py",
        [],
    )
    combined = res.stderr + "\n" + res.stdout
    assert res.returncode != 0 and "NotImplementedError" in combined, (
        f"{mod_name}/{lesson_name}/exercise.py did not raise NotImplementedError (rc={res.returncode})"
    )


def test_l04_2_tool_guardrails_blocks_sql_and_masks_pii_with_dlp(run_cached_script) -> None:
    """l04_2 must block mutating/non-allowlisted SQL and replace raw email with [EMAIL_ADDRESS]."""
    res = run_cached_script(
        "m04_callbacks_and_guardrails/l04_2_tool_guardrails/demo.py",
        ["--offline"],
        warning_action="error::DeprecationWarning",
    )
    assert res.returncode == 0
    assert "[EMAIL_ADDRESS]" in res.stdout
    assert "ops-lead@thelook-example.com" not in res.stdout
    assert "DROP TABLE" in res.stdout


def test_l04_3_model_callback_reports_zero_fabricated_cache_tokens(run_cached_script) -> None:
    """l04_3 local response cache must skip LLM on hit and report cached_content_token_count=0."""
    res = run_cached_script(
        "m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache/demo.py",
        ["--offline"],
        warning_action="error::DeprecationWarning",
    )
    assert res.returncode == 0
    assert '"local_cache_hits": 1' in res.stdout
    assert '"local_cache_misses": 1' in res.stdout
    assert '"cached_content_token_count": 0' in res.stdout


def test_l04_5_knowledge_catalog_blocks_users_and_allows_orders(run_cached_script) -> None:
    """l04_5 must block sensitive adk_workshop.thelook_users_copy and allow thelook_orders_copy."""
    res = run_cached_script(
        "m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/demo.py",
        ["--offline"],
        warning_action="error::DeprecationWarning",
    )
    assert res.returncode == 0
    assert '"catalog_blocked": true' in res.stdout
    assert "thelook_users_copy" in res.stdout
    assert "thelook_orders_copy" in res.stdout


def test_l05_1_hitl_confirmation_pause_approve_and_reject(run_cached_script) -> None:
    """l05_1 must execute cheap queries immediately, pause/resume expensive queries, and reject confirmed=False."""
    res = run_cached_script(
        "m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/demo.py",
        ["--offline"],
        warning_action="error::DeprecationWarning",
    )
    assert res.returncode == 0
    assert "adk_request_confirmation" in res.stdout
    assert "confirmed=False rejected publish_kpi_snapshot" in res.stdout


def test_l05_2_long_running_bigquery_job_resumes_and_contrasts_2_vs_3_llm_calls(
    run_cached_script,
) -> None:
    """l05_2 must resume LongRunningFunctionTool via FunctionResponse and verify 2-vs-3 LLM split."""
    res = run_cached_script(
        "m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs/demo.py",
        ["--offline"],
        warning_action="error::DeprecationWarning",
    )
    assert res.returncode == 0
    assert "bqjob-thelook-offline-001" in res.stdout
    assert "return-None LRO used 2 total LLM calls" in res.stdout


def test_l05_4_pubsub_ack_and_eventarc_publish(run_cached_script) -> None:
    """l05_4 must pull & acknowledge Pub/Sub alert, publish Eventarc CloudEvent, and prove redelivery."""
    res = run_cached_script(
        "m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/demo.py",
        ["--offline"],
        warning_action="error::DeprecationWarning",
    )
    assert res.returncode == 0
    assert "ALT-402" in res.stdout
    assert "unacknowledged Pub/Sub message stayed queued" in res.stdout


def test_l06_1_capstone_grader_passes_solution_and_fails_exercise(run_cached_script) -> None:
    """Capstone grade.py must score 100/100 (rc=0) on solution.py and <100 (rc=1) on exercise.py."""
    sol_res = run_cached_script(
        "m06_capstone/l06_1_daily_kpi_workflow/grade.py",
        ["--offline"],
        warning_action="error::DeprecationWarning",
    )
    assert sol_res.returncode == 0, sol_res.stdout + "\n" + sol_res.stderr
    assert "TOTAL SCORE: 100/100 (PASS)" in sol_res.stdout

    ex_target = str(WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/exercise.py")
    ex_res = run_cached_script(
        "m06_capstone/l06_1_daily_kpi_workflow/grade.py",
        ["--offline", "--target", ex_target],
        warning_action="error::DeprecationWarning",
    )
    assert ex_res.returncode == 1
    assert "(FAIL)" in ex_res.stdout
    assert "100/100" not in ex_res.stdout
