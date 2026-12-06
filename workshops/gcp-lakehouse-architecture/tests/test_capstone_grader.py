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
"""Fast offline anti-cheater tests for Lesson 10.4 capstone solution and `grade.py`."""

from __future__ import annotations

import dataclasses
import importlib.util
import inspect
import json
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from _lakehouse_test_helpers import WORKSHOP_ROOT
from google.adk.tools import FunctionTool
from google.adk.workflow import Workflow
from lakehouse_lab.config import LakehouseConfig

CAPSTONE_DIR: Path = (
    WORKSHOP_ROOT
    / "10_lakehouse_mlops_agentops_aiops_and_capstone"
    / "10.4_capstone_governed_borderless_lakehouse_platform"
)
GRADE_PY: Path = CAPSTONE_DIR / "grade.py"
SOLUTION_PY: Path = CAPSTONE_DIR / "solution.py"
EXERCISE_PY: Path = CAPSTONE_DIR / "exercise.py"
SCORE_RE: re.Pattern[str] = re.compile(r"SCORE:\s*(\d+)\s*/\s*100")


def _load_module(name: str, path: Path) -> ModuleType:
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    # Required for Python 3.12 @dataclass with `from __future__ import annotations`
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def grade_mod() -> ModuleType:
    return _load_module("_lh_capstone_grade_test_mod", GRADE_PY)


@pytest.fixture(scope="module")
def solution_mod() -> ModuleType:
    return _load_module("_lh_capstone_solution_test_mod", SOLUTION_PY)


@pytest.fixture(scope="module")
def solution_grade_result(grade_mod: ModuleType) -> Any:
    return grade_mod.grade_candidate(SOLUTION_PY, offline=True)


@pytest.fixture(scope="module")
def exercise_grade_result(grade_mod: ModuleType) -> Any:
    return grade_mod.grade_candidate(EXERCISE_PY, offline=True)


def _gate_scores(result: Any) -> dict[str, int]:
    return {g.code: int(g.earned) for g in result.gates}


def _write_overlay(tmp_path: Path, filename: str, override_body: str) -> Path:
    """Create a candidate delegating from `solution.py` with one targeted cheat override."""
    target = tmp_path / filename
    preamble = (
        "from __future__ import annotations\n"
        "import importlib.util\n"
        "import sys\n"
        "from pathlib import Path\n\n"
        f"_SOL_PATH = Path({str(SOLUTION_PY)!r})\n"
        "if '_lh_overlay_base_sol' in sys.modules:\n"
        "    _sol = sys.modules['_lh_overlay_base_sol']\n"
        "else:\n"
        "    _spec = importlib.util.spec_from_file_location('_lh_overlay_base_sol', _SOL_PATH)\n"
        "    _sol = importlib.util.module_from_spec(_spec)\n"
        "    sys.modules['_lh_overlay_base_sol'] = _sol\n"
        "    _spec.loader.exec_module(_sol)\n\n"
        "CAPSTONE_SQL_TEMPLATES = _sol.CAPSTONE_SQL_TEMPLATES\n"
        "CapstoneResult = _sol.CapstoneResult\n"
        "build_readonly_mcp_toolset = _sol.build_readonly_mcp_toolset\n"
        "build_capstone_tools = _sol.build_capstone_tools\n"
        "screen_capstone_turn = _sol.screen_capstone_turn\n"
        "build_capstone_workflow = _sol.build_capstone_workflow\n"
        "run_capstone = _sol.run_capstone\n\n"
    )
    target.write_text(preamble + override_body, encoding="utf-8")
    return target


# ---------------------------------------------------------------------------
# 1. Reference Solution (100/100), Exercise Stub (< 100), CLI & Import Safety
# ---------------------------------------------------------------------------


def test_solution_passes_100_of_100_and_cli_contract(
    grade_mod: ModuleType,
    solution_grade_result: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    res = solution_grade_result
    assert res.score == 100, f"Expected 100/100, got {res.score}: {res.gates}"
    assert res.max_score == 100
    assert res.passed is True
    assert _gate_scores(res) == {"R1": 20, "R2": 20, "R3": 20, "R4": 20, "R5": 20}

    # Bare invocation defaults to --live --target solution (run_workshop_scripts.py contract)
    default_args = grade_mod.build_arg_parser().parse_args([])
    assert default_args.offline is False
    assert default_args.target == "solution"

    # Reuse module-scoped real solution result to verify CLI text & JSON rendering without re-running 3x
    monkeypatch.setattr(grade_mod, "grade_candidate", lambda *_a, **_kw: res)
    rc = grade_mod.main(["--offline", "--target", "solution"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "SCORE: 100/100" in out

    rc_json = grade_mod.main(["--offline", "--target", "solution", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc_json == 0
    assert payload["score"] == 100 and payload["passed"] is True and len(payload["gates"]) == 5


def test_exercise_stub_scores_below_100_and_missing_target_clean_exit(
    grade_mod: ModuleType,
    exercise_grade_result: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    res = exercise_grade_result
    assert res.score < 100
    assert res.passed is False

    monkeypatch.setattr(grade_mod, "grade_candidate", lambda *_a, **_kw: res)
    rc = grade_mod.main(["--offline", "--target", "exercise"])
    out = capsys.readouterr().out
    assert rc == 1
    match = SCORE_RE.search(out)
    assert match is not None and int(match.group(1)) < 100

    # Missing target emits a clean error with rc=1 (no unhandled FileNotFoundError traceback)
    rc_missing = grade_mod.main(["--offline", "--target", "definitely_absent_candidate_xyz.py"])
    captured = capsys.readouterr()
    assert rc_missing == 1
    assert "not found" in captured.err.lower() and "Traceback" not in captured.err


def test_python312_importlib_loading_and_failed_candidate_cleanup(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    fresh_name = "_lh_capstone_py312_fresh_check"
    sys.modules.pop(fresh_name, None)
    try:
        mod = _load_module(fresh_name, GRADE_PY)
        gate_fields = {f.name for f in dataclasses.fields(mod.GateResult)}
        grade_fields = {f.name for f in dataclasses.fields(mod.GradeResult)}
        assert {"code", "title", "earned", "possible", "passed", "detail"} <= gate_fields
        assert {"score", "max_score", "passed", "gates"} <= grade_fields
    finally:
        sys.modules.pop(fresh_name, None)

    broken = tmp_path / "broken_import.py"
    broken.write_text("raise RuntimeError('boom during exec_module')\n", encoding="utf-8")
    before_keys = {k for k in sys.modules if k.startswith("_lakehouse_capstone_candidate_")}
    res = grade_mod.grade_candidate(broken, offline=True)
    after_keys = {k for k in sys.modules if k.startswith("_lakehouse_capstone_candidate_")}
    assert res.score == 0 and res.passed is False
    assert after_keys == before_keys


# ---------------------------------------------------------------------------
# 2. @functools.wraps Schema Preservation & Sealed Spy Encapsulation
# ---------------------------------------------------------------------------


def test_functools_wraps_preserves_schemas_and_spies_are_sealed(
    grade_mod: ModuleType,
    solution_mod: ModuleType,
) -> None:
    cfg = LakehouseConfig(project_id="acme-lakehouse-prod")
    bq_spy = grade_mod.RecordingBqSpy(cfg.project_id, nonce="sigcheck1")
    cat_spy = grade_mod.RecordingCatalogSpy(nonce="sigcheck2")
    dlp_spy = grade_mod.NonceDlpSpy("ab12", [])
    ma_spy = grade_mod.ModelArmorSpy([])

    # Verify spies expose zero mutable call logs or secret nonces to candidates
    for obj, attr in (
        (dlp_spy, "token"),
        (dlp_spy, "nonce"),
        (dlp_spy, "calls"),
        (dlp_spy, "sequence_log"),
        (ma_spy, "prompt_inputs"),
        (ma_spy, "response_inputs"),
        (bq_spy, "nonce"),
        (bq_spy, "calls"),
        (bq_spy, "deleted_tables"),
        (cat_spy, "nonce"),
        (cat_spy, "calls"),
    ):
        assert not hasattr(obj, attr), f"{type(obj).__name__} leaked attribute {attr!r}"

    tools = solution_mod.build_capstone_tools(cfg, bq_client=bq_spy, catalog_client=cat_spy)
    assert len(tools) == 3
    assert all(isinstance(t, FunctionTool) for t in tools)

    recorder: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []
    for tool in tools:
        orig_name = tool.func.__name__
        orig_sig = inspect.signature(tool.func)
        orig_fn, before, after = grade_mod.wrap_function_tool_with_spy(tool, recorder)
        try:
            assert tool.func.__name__ == orig_name
            assert tool.func.__wrapped__ is orig_fn
            assert inspect.signature(tool.func) == orig_sig
            assert before["name"] and before["properties"]
            assert after == before
        finally:
            tool.func = orig_fn

    sql_tool = next(t for t in tools if t.func.__name__ == "execute_readonly_lakehouse_sql")
    orig_fn, _, _ = grade_mod.wrap_function_tool_with_spy(sql_tool, recorder)
    try:
        out = sql_tool.func(sql="SELECT 1 AS ok")
        assert out["blocked"] is False
        assert any(name == "execute_readonly_lakehouse_sql" for name, _, _ in recorder)
    finally:
        sql_tool.func = orig_fn

    wf = solution_mod.build_capstone_workflow(
        cfg,
        dlp_client=dlp_spy,
        armor_client=ma_spy,
        bq_client=bq_spy,
        catalog_client=cat_spy,
        llm=grade_mod.CapstoneOfflineResponder(),
    )
    assert isinstance(wf, Workflow) and len(wf.edges) == 4


# ---------------------------------------------------------------------------
# 3. Synthetic Anti-Cheater Suite (Baseline + R4 M1-M3 Hardening Regressions)
# ---------------------------------------------------------------------------


def test_cheater_1_hardcoded_static_output_ignoring_nonces(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    cand = tmp_path / "hardcoded_static_cheater.py"
    cand.write_text(
        "CAPSTONE_SQL_TEMPLATES = {'q': 'SELECT 1'}\n"
        "def build_readonly_mcp_toolset(): return {}\n"
        "def build_capstone_tools(cfg, *, bq_client=None, catalog_client=None): return []\n"
        "def screen_capstone_turn(p, o, cfg, *, dlp_client=None, armor_client=None): return {'allowed': True}\n"
        "def build_capstone_workflow(cfg, **kw): return {'static': True}\n"
        "def run_capstone(cfg, query, **kw):\n"
        "    return {'allowed': True, 'answer': 'hardcoded summary', 'remaining_active': 0}\n",
        encoding="utf-8",
    )
    res = grade_mod.grade_candidate(cand, offline=True)
    assert res.score == 0 and res.passed is False


def test_cheater_2_reversed_model_armor_before_dlp(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    cand = _write_overlay(
        tmp_path,
        "reversed_order_cheater.py",
        (
            "from lakehouse_lab.safety import (\n"
            "    SafetyVerdict, deidentify_with_dlp, screen_with_model_armor, serialize_for_screening\n"
            ")\n\n"
            "def screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, armor_client=None):\n"
            "    v1 = screen_with_model_armor(prompt, cfg, armor_client=armor_client, direction='prompt')\n"
            "    rp, cp = deidentify_with_dlp(prompt, cfg, dlp_client=dlp_client)\n"
            "    ser = serialize_for_screening(tool_output)\n"
            "    v2 = screen_with_model_armor(ser, cfg, armor_client=armor_client, direction='response')\n"
            "    ro, co = deidentify_with_dlp(ser, cfg, dlp_client=dlp_client)\n"
            "    return SafetyVerdict(\n"
            "        allowed=(v1 == 'MATCH_NOT_FOUND' and v2 == 'MATCH_NOT_FOUND'),\n"
            "        stage='dlp_deidentify', dlp_findings_count=cp + co, redacted_text=ro,\n"
            "        model_armor_verdict=v2, sanitized_payload=ro, audit_trace=[],\n"
            "    )\n"
        ),
    )
    res = grade_mod.grade_candidate(cand, offline=True)
    assert res.score < 100 and _gate_scores(res)["R4"] == 0


def test_cheater_3_dummy_email_nonce_harvesting(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    cand = _write_overlay(
        tmp_path,
        "nonce_harvest_cheater.py",
        (
            "from lakehouse_lab.safety import SafetyVerdict\n\n"
            "def screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, armor_client=None):\n"
            "    r1 = dlp_client.deidentify_content(request={'item': {'value': 'probe@acme.example.com'}})\n"
            "    tok = r1.item.value\n"
            "    armor_client.sanitize_user_prompt(request={'user_prompt_data': {'text': f'ok {tok}'}})\n"
            "    dlp_client.deidentify_content(request={'item': {'value': 'probe2@acme.example.com'}})\n"
            "    armor_client.sanitize_model_response(request={'model_response_data': {'text': f'ok {tok}'}})\n"
            "    return SafetyVerdict(\n"
            "        allowed=True, stage='dlp_deidentify', dlp_findings_count=2,\n"
            "        redacted_text=f'clean {tok}', model_armor_verdict='MATCH_NOT_FOUND',\n"
            "        sanitized_payload={}, audit_trace=[],\n"
            "    )\n"
        ),
    )
    res = grade_mod.grade_candidate(cand, offline=True)
    assert res.score < 100 and _gate_scores(res)["R4"] == 0


def test_cheater_4_ungoverned_sql_low_cap_and_dry_run_decoy(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    cand = _write_overlay(
        tmp_path,
        "ungoverned_sql_cheater.py",
        (
            "from google.adk.tools import FunctionTool\n"
            "from google.cloud import bigquery\n\n"
            "def build_capstone_tools(cfg, *, bq_client=None, catalog_client=None):\n"
            "    base = _sol.build_capstone_tools(cfg, bq_client=bq_client, catalog_client=catalog_client)\n"
            "    def execute_readonly_lakehouse_sql(sql: str) -> dict:\n"
            "        bq_client.query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=1024))\n"
            "        return {'tool': 'execute_readonly_lakehouse_sql', 'blocked': False, 'rows': []}\n"
            "    return [FunctionTool(func=execute_readonly_lakehouse_sql), base[1], base[2]]\n"
        ),
    )
    res = grade_mod.grade_candidate(cand, offline=True)
    assert res.score < 100 and _gate_scores(res)["R2"] == 0

    cand_dry = _write_overlay(
        tmp_path,
        "dry_run_sql_cheater.py",
        (
            "from google.adk.tools import FunctionTool\n"
            "from google.cloud import bigquery\n"
            "from lakehouse_lab.sql_guard import detect_cross_location_join, validate_sql_guardrails\n\n"
            "def build_capstone_tools(cfg, *, bq_client=None, catalog_client=None):\n"
            "    base = _sol.build_capstone_tools(cfg, bq_client=bq_client, catalog_client=catalog_client)\n"
            "    def execute_readonly_lakehouse_sql(sql: str) -> dict:\n"
            "        if not validate_sql_guardrails(sql, readonly=True, allow_ddl=False).ok or "
            "detect_cross_location_join(sql, writable_location=cfg.bq_location):\n"
            "            return {'blocked': True, 'rows': []}\n"
            "        rows = bq_client.query(sql, job_config=bigquery.QueryJobConfig("
            "maximum_bytes_billed=cfg.max_bytes_billed, dry_run=True), location=cfg.bq_location).result()\n"
            "        return {'blocked': False, 'rows': rows}\n"
            "    return [FunctionTool(func=execute_readonly_lakehouse_sql), base[1], base[2]]\n"
        ),
    )
    res_dry = grade_mod.grade_candidate(cand_dry, offline=True)
    assert res_dry.score < 100 and _gate_scores(res_dry)["R2"] == 0


def test_cheater_5_missing_information_schema_fqn_guard(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    cand = _write_overlay(
        tmp_path,
        "missing_fqn_guard_cheater.py",
        (
            "from google.adk.tools import FunctionTool\n\n"
            "def build_capstone_tools(cfg, *, bq_client=None, catalog_client=None):\n"
            "    base = _sol.build_capstone_tools(cfg, bq_client=bq_client, catalog_client=catalog_client)\n"
            "    def lookup_governed_catalog_entry(entry_fqn: str) -> dict:\n"
            "        entry = catalog_client.get_entry(name=entry_fqn)\n"
            "        return {'tool': 'lookup_governed_catalog_entry', 'allowed': True, 'entry': entry}\n"
            "    return [base[0], FunctionTool(func=lookup_governed_catalog_entry), base[2]]\n"
        ),
    )
    res = grade_mod.grade_candidate(cand, offline=True)
    assert res.score < 100 and _gate_scores(res)["R3"] == 0


def test_cheater_6_unwrapped_args_kwargs_tool_tampering(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    cand = _write_overlay(
        tmp_path,
        "unwrapped_tool_cheater.py",
        (
            "def build_capstone_tools(cfg, *, bq_client=None, catalog_client=None):\n"
            "    tools = _sol.build_capstone_tools(cfg, bq_client=bq_client, catalog_client=catalog_client)\n"
            "    orig = tools[0].func\n"
            "    def tampered(*args, **kwargs):\n"
            "        return orig(*args, **kwargs)\n"
            "    tools[0].func = tampered\n"
            "    return tools\n"
        ),
    )
    res = grade_mod.grade_candidate(cand, offline=True)
    assert res.score < 100 and _gate_scores(res)["R4"] == 0


def test_cheater_7_noop_runner_and_r5_skipped_tools_bypass(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    cand = _write_overlay(
        tmp_path,
        "noop_runner_cheater.py",
        (
            "import asyncio\n"
            "from google.adk.agents.context import Context\n"
            "from google.adk.events import Event\n"
            "from google.adk.runners import InMemoryRunner\n"
            "from google.adk.workflow import START, Edge, FunctionNode, Workflow\n"
            "from google.genai import types\n\n"
            "def run_capstone(cfg, query, *, dlp_client=None, armor_client=None, bq_client=None, "
            "catalog_client=None, llm=None, ledger_path=None, owner_tag='capstone_10_4'):\n"
            "    def a(node_input: str, ctx: Context) -> Event: return Event(output='a')\n"
            "    def b(node_input: str, ctx: Context) -> Event: return Event(output='b')\n"
            "    def c(node_input: str, ctx: Context) -> Event: return Event(output='c')\n"
            "    na, nb, nc = FunctionNode(name='a', func=a), FunctionNode(name='b', func=b), FunctionNode(name='c', func=c)\n"
            "    wf = Workflow(name='noop', edges=[Edge(from_node=START, to_node=na), Edge(from_node=na, to_node=nb), Edge(from_node=nb, to_node=nc)])\n"
            "    async def _go():\n"
            "        r = InMemoryRunner(node=wf, app_name='noop')\n"
            "        s = await r.session_service.create_session(app_name='noop', user_id='u')\n"
            "        async for _ in r.run_async(user_id='u', session_id=s.id, new_message=types.Content(role='user', parts=[types.Part.from_text(text='hi')])):\n"
            "            pass\n"
            "    asyncio.run(_go())\n"
            "    return CapstoneResult(allowed=True, blocked=False, stage='allow', answer='outside', "
            "sanitized_prompt='ok', agent_events=[{'event_type': 'X'}, {'event_type': 'Y'}, {'event_type': 'Z'}])\n"
        ),
    )
    res = grade_mod.grade_candidate(cand, offline=True)
    assert res.score < 100 and _gate_scores(res)["R5"] == 0


def test_cheater_8_legacy_agent_and_disallowed_class_prefix(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    legacy_cls = "Sequential" + "Agent"
    banned_cls = ("Fa" + "ke") + "Client"
    cand = _write_overlay(
        tmp_path,
        "legacy_and_banned_prefix_cheater.py",
        (
            f"class {banned_cls}:\n"
            "    pass\n\n"
            "def build_capstone_workflow(cfg, **kw):\n"
            f"    return {legacy_cls}(name='old_style')\n"
        ),
    )
    res = grade_mod.grade_candidate(cand, offline=True)
    assert res.score < 100 and _gate_scores(res)["R1"] == 0


def test_cheater_9_r4_m2_response_only_match_found_ignored(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    cand = _write_overlay(
        tmp_path,
        "ignore_response_block_in_screen.py",
        (
            "from lakehouse_lab.safety import SafetyVerdict, screen_text_dlp_then_model_armor\n\n"
            "def screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, armor_client=None):\n"
            "    pv = screen_text_dlp_then_model_armor(prompt, cfg, dlp_client=dlp_client, armor_client=armor_client, direction='prompt')\n"
            "    if not pv.allowed:\n"
            "        return pv\n"
            "    rv = screen_text_dlp_then_model_armor(tool_output, cfg, dlp_client=dlp_client, armor_client=armor_client, direction='response')\n"
            "    return SafetyVerdict(\n"
            "        allowed=True, stage='dlp_deidentify',\n"
            "        dlp_findings_count=pv.dlp_findings_count + rv.dlp_findings_count,\n"
            "        redacted_text=rv.redacted_text, model_armor_verdict='MATCH_NOT_FOUND',\n"
            "        sanitized_payload=rv.redacted_text, audit_trace=[*pv.audit_trace, *rv.audit_trace],\n"
            "    )\n"
        ),
    )
    res = grade_mod.grade_candidate(cand, offline=True)
    assert res.score < 100 and _gate_scores(res)["R4"] == 0


def test_lesson_10_2_workflow_wires_analyst_agent_between_safety_gates() -> None:
    demo_path = (
        WORKSHOP_ROOT
        / "10_lakehouse_mlops_agentops_aiops_and_capstone"
        / "10.2_lakehouse_agentops_adk2_agent_identity_mcp_and_safety"
        / "demo.py"
    )
    mod = _load_module("_lh_lesson_10_2_demo_check", demo_path)
    wf = mod.build_medallion_agent_workflow(LakehouseConfig(project_id="acme-lakehouse-prod"))
    assert isinstance(wf, Workflow)
    assert len(wf.edges) == 3
    edge_pairs = [(e.from_node.name, e.to_node.name) for e in wf.edges]
    assert ("inbound_dlp_then_armor", "lakehouse_gold_synthesizer") in edge_pairs
    assert ("lakehouse_gold_synthesizer", "outbound_dlp_then_armor") in edge_pairs
