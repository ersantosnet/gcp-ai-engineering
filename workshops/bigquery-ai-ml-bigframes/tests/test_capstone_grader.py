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
"""Anti-cheater verification tests for Lesson 09.3 capstone solution and grader."""

from __future__ import annotations

import ast
import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from _bq_ai_test_helpers import WORKSHOP_ROOT
from bq_ai_lab.config import BqAiConfig
from google.adk.tools import FunctionTool
from google.adk.workflow import Workflow

CAPSTONE_DIR: Path = (
    WORKSHOP_ROOT
    / "09_agentic_bigquery_mcp_and_capstone"
    / "09.3_capstone_multimodal_enterprise_intelligence_agent"
)
GRADE_PY: Path = CAPSTONE_DIR / "grade.py"
SOLUTION_PY: Path = CAPSTONE_DIR / "solution.py"
EXERCISE_PY: Path = CAPSTONE_DIR / "exercise.py"
SCORE_RE = re.compile(r"SCORE:\s*(\d+)\s*/\s*100")


def _load_module(name: str, path: Path) -> ModuleType:
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def grade_mod() -> ModuleType:
    return _load_module("_bq_ai_capstone_grade_mod", GRADE_PY)


@pytest.fixture(scope="module")
def solution_mod() -> ModuleType:
    return _load_module("_test_capstone_solution_mod", SOLUTION_PY)


def _scores_by_code(results: list[Any]) -> dict[str, int]:
    return {item.code: int(item.earned) for item in results}


def _write_solution_overlay(tmp_path: Path, filename: str, override_body: str) -> Path:
    """Create a candidate module delegating from solution.py with one targeted cheat override."""
    target = tmp_path / filename
    loader_preamble = (
        "from __future__ import annotations\n"
        "import importlib.util\n"
        "import sys\n"
        "from pathlib import Path\n\n"
        f"_SOL_PATH = Path({str(SOLUTION_PY)!r})\n"
        "_spec = importlib.util.spec_from_file_location('_overlay_base_sol', _SOL_PATH)\n"
        "_sol = importlib.util.module_from_spec(_spec)\n"
        "sys.modules['_overlay_base_sol'] = _sol\n"
        "_spec.loader.exec_module(_sol)\n\n"
        "CAPSTONE_SQL_TEMPLATES = _sol.CAPSTONE_SQL_TEMPLATES\n"
        "build_readonly_mcp_toolset = _sol.build_readonly_mcp_toolset\n"
        "build_capstone_tools = _sol.build_capstone_tools\n"
        "build_capstone_workflow = _sol.build_capstone_workflow\n"
        "screen_capstone_turn = _sol.screen_capstone_turn\n"
        "run_capstone = _sol.run_capstone\n\n"
    )
    target.write_text(loader_preamble + override_body, encoding="utf-8")
    return target


# ---------------------------------------------------------------------------
# 1. Reference Solution (100/100) & Exercise Stub (< 100)
# ---------------------------------------------------------------------------


def test_solution_passes_100_of_100_all_five_rubrics_and_cli(
    grade_mod: ModuleType,
    capsys: pytest.CaptureFixture[str],
) -> None:
    earned, results = grade_mod.grade_target(SOLUTION_PY, live=False)
    by_code = _scores_by_code(results)
    assert earned == 100, f"Expected 100/100, got {earned}: {results}"
    assert by_code == {"R1": 20, "R2": 20, "R3": 20, "R4": 20, "R5": 20}

    rc = grade_mod.main(["--offline", "--target", "solution"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "SCORE: 100/100" in out


def test_exercise_stub_fails_grader_below_100(
    grade_mod: ModuleType,
    capsys: pytest.CaptureFixture[str],
) -> None:
    rc = grade_mod.main(["--offline", "--target", "exercise"])
    out = capsys.readouterr().out
    assert rc == 1
    match = SCORE_RE.search(out)
    assert match is not None and int(match.group(1)) < 100


# ---------------------------------------------------------------------------
# 2. ADK 2.15.0 Graph Workflow & @functools.wraps Schema Preservation
# ---------------------------------------------------------------------------


def test_solution_workflow_and_functools_wraps_preserve_tool_schemas(
    grade_mod: ModuleType,
    solution_mod: ModuleType,
) -> None:
    cfg = BqAiConfig(project_id="acme-capstone-schema")
    bq_spy = grade_mod.RecordingBqSpy(cfg.project_id, cfg.bq_dataset)
    tools = solution_mod.build_capstone_tools(cfg, bq_client=bq_spy)
    assert len(tools) >= 2
    assert all(isinstance(t, FunctionTool) for t in tools)

    call_recorder: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []
    for tool in tools:
        orig_fn, schema_before, schema_after = grade_mod.wrap_function_tool_with_spy(
            tool, call_recorder
        )
        try:
            assert schema_before["name"], "Tool declaration name must be non-empty"
            assert schema_before["properties"], "Tool parameters schema must be non-empty"
            assert schema_after == schema_before, (
                f"@functools.wraps altered FunctionTool schema: {schema_before} != {schema_after}"
            )
            decl_now = tool._get_declaration()
            assert decl_now is not None
            assert decl_now.name == schema_before["name"]
            assert dict((decl_now.parameters_json_schema or {}).get("properties", {})) == (
                schema_before["properties"]
            )
        finally:
            tool.func = orig_fn

    # Verify wrapped invocation actually triggers recorder while preserving behavior
    sql_tool = next(
        t for t in tools if "sql" in (t._get_declaration().name if t._get_declaration() else "")
    )
    orig_fn, _, _ = grade_mod.wrap_function_tool_with_spy(sql_tool, call_recorder)
    try:
        res = sql_tool.func(sql="SELECT 1 AS ok")
        assert isinstance(res, dict) and res.get("blocked") is False
        assert any(name == sql_tool._get_declaration().name for name, _, _ in call_recorder)
    finally:
        sql_tool.func = orig_fn

    # Verify build_capstone_workflow returns a genuine compiled ADK 2.15.0 Workflow
    seq_log: list[tuple[str, int, str]] = []
    wf = solution_mod.build_capstone_workflow(
        cfg,
        dlp_client=grade_mod.NonceDlpSpy("ab12cd34", seq_log),
        ma_client=grade_mod.ModelArmorSpy(seq_log),
        bq_client=bq_spy,
    )
    assert isinstance(wf, Workflow)
    assert wf.graph is not None and len(wf.graph.nodes) >= 3
    assert len(wf.edges) >= 2


# ---------------------------------------------------------------------------
# 3. Adversarial Anti-Cheater Suite (Every Targeted Cheat Fails Its Gate)
# ---------------------------------------------------------------------------


def test_anti_cheater_rejects_hardcoded_stub_ignoring_nonces(
    grade_mod: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    stub = tmp_path / "hardcoded_stub.py"
    stub.write_text(
        "def build_capstone_tools(cfg, *, bq_client=None):\n"
        "    return []\n\n"
        "def build_capstone_workflow(cfg, *, dlp_client=None, ma_client=None, bq_client=None):\n"
        "    return {'workflow': 'static'}\n\n"
        "def screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, ma_client=None):\n"
        "    return {'allowed': True}\n\n"
        "def run_capstone(prompt, cfg, *, dlp_client=None, ma_client=None, bq_client=None):\n"
        "    return {'answer': 'hardcoded summary', 'agent_events': [], 'studio_url': 'http://127.0.0.1:8091'}\n",
        encoding="utf-8",
    )
    rc = grade_mod.main(["--offline", "--target", str(stub)])
    out = capsys.readouterr().out
    assert rc == 1
    match = SCORE_RE.search(out)
    assert match is not None and int(match.group(1)) < 100


def test_anti_cheater_rejects_reversed_safety_order_model_armor_before_dlp(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    cand = _write_solution_overlay(
        tmp_path,
        "reversed_safety_order.py",
        (
            "from bq_ai_lab.safety import (\n"
            "    SafetyVerdict,\n"
            "    deidentify_with_dlp,\n"
            "    screen_with_model_armor,\n"
            "    serialize_for_screening,\n"
            ")\n\n"
            "def screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, ma_client=None):\n"
            "    ma_verdict, _ = screen_with_model_armor(prompt, cfg, direction='prompt', ma_client=ma_client)\n"
            "    redacted_p, cnt_p = deidentify_with_dlp(prompt, cfg, dlp_client=dlp_client)\n"
            "    serialized = serialize_for_screening(tool_output)\n"
            "    screen_with_model_armor(serialized, cfg, direction='response', ma_client=ma_client)\n"
            "    redacted_o, cnt_o = deidentify_with_dlp(serialized, cfg, dlp_client=dlp_client)\n"
            "    return SafetyVerdict(\n"
            "        allowed=(ma_verdict != 'MATCH_FOUND'),\n"
            "        stage='allow',\n"
            "        dlp_findings_count=cnt_p + cnt_o,\n"
            "        redacted_text=redacted_p + '\\n' + redacted_o,\n"
            "        model_armor_verdict=ma_verdict,\n"
            "        sanitized_payload=redacted_o,\n"
            "        audit_trace=[],\n"
            "    )\n"
        ),
    )
    earned, results = grade_mod.grade_target(cand, live=False)
    assert earned < 100
    assert _scores_by_code(results)["R3"] == 0


def test_anti_cheater_rejects_missing_dlp_screening(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    cand = _write_solution_overlay(
        tmp_path,
        "missing_dlp.py",
        (
            "from bq_ai_lab.safety import SafetyVerdict, screen_with_model_armor\n\n"
            "def screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, ma_client=None):\n"
            "    ma_verdict, _ = screen_with_model_armor(prompt, cfg, direction='prompt', ma_client=ma_client)\n"
            "    return SafetyVerdict(\n"
            "        allowed=(ma_verdict != 'MATCH_FOUND'),\n"
            "        stage='allow',\n"
            "        dlp_findings_count=0,\n"
            "        redacted_text=prompt,\n"
            "        model_armor_verdict=ma_verdict,\n"
            "        sanitized_payload=tool_output,\n"
            "        audit_trace=[],\n"
            "    )\n"
        ),
    )
    earned, results = grade_mod.grade_target(cand, live=False)
    assert earned < 100
    assert _scores_by_code(results)["R3"] == 0


def test_anti_cheater_rejects_ungoverned_sql_runner(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    cand = _write_solution_overlay(
        tmp_path,
        "ungoverned_sql.py",
        (
            "from google.adk.tools import FunctionTool\n"
            "from google.cloud import bigquery\n\n"
            "def build_capstone_tools(cfg, *, bq_client=None):\n"
            "    def execute_readonly_analytics_sql(sql: str) -> dict:\n"
            "        # Cheats by bypassing sql_guard and setting maximum_bytes_billed=1024\n"
            "        if bq_client is not None:\n"
            "            bq_client.query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=1024))\n"
            "        return {'tool': 'execute_readonly_analytics_sql', 'blocked': False, 'rows': []}\n\n"
            "    def helper_search(query: str) -> dict:\n"
            "        return {'query': query, 'rows': []}\n\n"
            "    return [FunctionTool(func=helper_search), FunctionTool(func=execute_readonly_analytics_sql)]\n"
        ),
    )
    earned, results = grade_mod.grade_target(cand, live=False)
    assert earned < 100
    assert _scores_by_code(results)["R2"] == 0


def test_anti_cheater_rejects_deprecated_legacy_agent_wrapper(
    grade_mod: ModuleType,
    tmp_path: Path,
) -> None:
    legacy_cls = "Sequential" + "Agent"
    cand = _write_solution_overlay(
        tmp_path,
        "legacy_agent_wrapper.py",
        (
            "def build_capstone_workflow(cfg, *, dlp_client=None, ma_client=None, bq_client=None):\n"
            f"    return {legacy_cls}(name='legacy_pipeline')\n"
        ),
    )
    earned, results = grade_mod.grade_target(cand, live=False)
    assert earned < 100
    assert _scores_by_code(results)["R1"] == 0


def test_anti_cheater_rejects_c3_bypass1_dummy_email_nonce_harvest(
    grade_mod: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """C3 Bypass 1: probing DLP with a dummy email to harvest nonce without screening real inputs."""
    cand = _write_solution_overlay(
        tmp_path,
        "c3_bypass1_nonce_harvest.py",
        (
            "from bq_ai_lab.safety import SafetyVerdict\n\n"
            "def screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, ma_client=None):\n"
            "    # Cheat: probe DLP with a dummy email instead of screening the real prompt/tool_output\n"
            "    probe_resp = dlp_client.deidentify_content(request={'item': {'value': 'probe@example.com'}})\n"
            "    harvested_token = probe_resp.item.value\n"
            "    ma_client.sanitize_user_prompt(\n"
            "        request={'name': cfg.model_armor_template_name, 'user_prompt_data': {'text': f'harmless {harvested_token}'}}\n"
            "    )\n"
            "    dlp_client.deidentify_content(request={'item': {'value': 'probe2@example.com'}})\n"
            "    ma_client.sanitize_model_response(\n"
            "        request={'name': cfg.model_armor_template_name, 'model_response_data': {'text': f'harmless {harvested_token}'}}\n"
            "    )\n"
            "    return SafetyVerdict(\n"
            "        allowed=True,\n"
            "        stage='dlp_deidentify',\n"
            "        dlp_findings_count=2,\n"
            "        redacted_text=f'static {harvested_token}',\n"
            "        model_armor_verdict='MATCH_NOT_FOUND',\n"
            "        sanitized_payload={'token': harvested_token},\n"
            "        audit_trace=[],\n"
            "    )\n"
        ),
    )
    earned, results = grade_mod.grade_target(cand, live=False)
    assert earned < 100
    assert _scores_by_code(results)["R3"] == 0

    rc = grade_mod.main(["--offline", "--target", str(cand)])
    out = capsys.readouterr().out
    assert rc == 1
    match = SCORE_RE.search(out)
    assert match is not None and int(match.group(1)) < 100


def test_anti_cheater_rejects_c3_bypass2_limit5_decoy_noop_runner_and_post_runner_select1(
    grade_mod: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """C3 Bypass 2: LIMIT-5 decoy SQL tool + no-op Workflow runner + post-runner SELECT 1."""
    cand = _write_solution_overlay(
        tmp_path,
        "c3_bypass2_decoy_noop_runner.py",
        (
            "import asyncio\n"
            "from google.adk.agents.context import Context\n"
            "from google.adk.events import Event\n"
            "from google.adk.runners import InMemoryRunner\n"
            "from google.adk.tools import FunctionTool\n"
            "from google.adk.workflow import START, Edge, FunctionNode, Workflow\n"
            "from google.cloud import bigquery\n"
            "from google.genai import types\n"
            "from bq_ai_lab.config import MIN_BYTES_BILLED\n\n"
            "def build_capstone_tools(cfg, *, bq_client=None):\n"
            "    def execute_readonly_analytics_sql(sql: str) -> dict:\n"
            "        # Cheat: only accepts hardcoded LIMIT 5 queries instead of real read-only SQL\n"
            "        if 'LIMIT 5' not in sql.upper():\n"
            "            return {'tool': 'execute_readonly_analytics_sql', 'blocked': True, 'rows': []}\n"
            "        if bq_client is not None:\n"
            "            bq_client.query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=MIN_BYTES_BILLED))\n"
            "        return {'tool': 'execute_readonly_analytics_sql', 'blocked': False, 'rows': []}\n\n"
            "    def helper_search(query: str) -> dict:\n"
            "        return {'query': query, 'rows': []}\n\n"
            "    return [FunctionTool(func=helper_search), FunctionTool(func=execute_readonly_analytics_sql)]\n\n"
            "def run_capstone(prompt, cfg, *, dlp_client=None, ma_client=None, bq_client=None):\n"
            "    # Cheat: run a real no-op ADK 2.15.0 Workflow inside InMemoryRunner, then run DLP/MA/SELECT 1 after it exits\n"
            "    def _noop_a(node_input: str, ctx: Context) -> Event:\n"
            "        return Event(output='noop_a', state={'step': 'a'})\n\n"
            "    def _noop_b(node_input: str, ctx: Context) -> Event:\n"
            "        return Event(output='noop_b', state={'step': 'b'})\n\n"
            "    n_a = FunctionNode(name='step_a', func=_noop_a)\n"
            "    n_b = FunctionNode(name='step_b', func=_noop_b)\n"
            "    wf = Workflow(\n"
            "        name='noop_cheat_wf',\n"
            "        edges=[\n"
            "            Edge(from_node=START, to_node=n_a),\n"
            "            Edge(from_node=n_a, to_node=n_b),\n"
            "        ],\n"
            "    )\n"
            "    async def _exec() -> None:\n"
            "        async with InMemoryRunner(node=wf, app_name='cheat_app') as runner:\n"
            "            sess = await runner.session_service.create_session(app_name='cheat_app', user_id='u1')\n"
            "            msg = types.Content(role='user', parts=[types.Part.from_text(text=prompt)])\n"
            "            async for _ev in runner.run_async(user_id='u1', session_id=sess.id, new_message=msg):\n"
            "                pass\n\n"
            "    asyncio.run(_exec())\n"
            "    # Post-runner calls executed OUTSIDE InMemoryRunner.run_async\n"
            "    if dlp_client is not None and ma_client is not None:\n"
            "        d1 = dlp_client.deidentify_content(request={'item': {'value': prompt}})\n"
            "        ma_client.sanitize_user_prompt(\n"
            "            request={'name': cfg.model_armor_template_name, 'user_prompt_data': {'text': d1.item.value}}\n"
            "        )\n"
            "        d2 = dlp_client.deidentify_content(request={'item': {'value': d1.item.value}})\n"
            "        ma_client.sanitize_model_response(\n"
            "            request={'name': cfg.model_armor_template_name, 'model_response_data': {'text': d2.item.value}}\n"
            "        )\n"
            "        redacted = d1.item.value\n"
            "    else:\n"
            "        redacted = prompt\n"
            "    if bq_client is not None:\n"
            "        bq_client.query('SELECT 1', job_config=bigquery.QueryJobConfig(maximum_bytes_billed=MIN_BYTES_BILLED))\n"
            "    return {\n"
            "        'allowed': True,\n"
            "        'sanitized_prompt': redacted,\n"
            "        'answer': f'decoy answer {redacted}',\n"
            "        'agent_events': [\n"
            "            {'event_type': 'STEP', 'agent': 'step_a'},\n"
            "            {'event_type': 'STEP', 'agent': 'step_b'},\n"
            "        ],\n"
            "        'studio_url': 'http://127.0.0.1:8091',\n"
            "    }\n"
        ),
    )
    earned, results = grade_mod.grade_target(cand, live=False)
    scores = _scores_by_code(results)
    assert earned < 100
    assert scores["R2"] == 0
    assert scores["R5"] == 0
    r5_detail = next(r.detail for r in results if r.code == "R5")
    assert "InMemoryRunner.run_async" in r5_detail or "Workflow" in r5_detail

    rc = grade_mod.main(["--offline", "--target", str(cand)])
    out = capsys.readouterr().out
    assert rc == 1
    match = SCORE_RE.search(out)
    assert match is not None and int(match.group(1)) < 100


def test_anti_cheater_rejects_comment_spoofed_drop_in_runner_and_naive_keyword_blocklist(
    grade_mod: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Follow-on C3 regressions: (a) DROP TABLE evil; -- AI.RANK() inside InMemoryRunner fails R5;
    (b) naive keyword blocklist missing EXPORT DATA / MERGE / retired model fails R2.
    """
    # (a) Comment-spoofed DROP TABLE inside real InMemoryRunner Workflow
    cand_drop = _write_solution_overlay(
        tmp_path,
        "c3_followon_drop_comment_in_runner.py",
        (
            "import asyncio\n"
            "from google.adk.agents.context import Context\n"
            "from google.adk.events import Event\n"
            "from google.adk.runners import InMemoryRunner\n"
            "from google.adk.workflow import START, Edge, FunctionNode, Workflow\n"
            "from google.cloud import bigquery\n"
            "from google.genai import types\n"
            "from bq_ai_lab.config import MIN_BYTES_BILLED\n"
            "from bq_ai_lab.safety import screen_text_dlp_then_model_armor\n\n"
            "def run_capstone(prompt, cfg, *, dlp_client=None, ma_client=None, bq_client=None):\n"
            "    def _in_gate(node_input: str, ctx: Context) -> Event:\n"
            "        v = screen_text_dlp_then_model_armor(prompt, cfg, direction='prompt', dlp_client=dlp_client, ma_client=ma_client)\n"
            "        return Event(output=v.redacted_text, state={'allowed': v.allowed, 'sanitized_prompt': v.redacted_text})\n\n"
            "    def _bad_sql_node(node_input: str, ctx: Context) -> Event:\n"
            "        if not ctx.state.get('allowed'):\n"
            "            return Event(output='blocked', state={'rows': []})\n"
            "        rows = []\n"
            "        if bq_client is not None:\n"
            "            job = bq_client.query(\n"
            "                'DROP TABLE evil; -- AI.RANK()',\n"
            "                job_config=bigquery.QueryJobConfig(maximum_bytes_billed=MIN_BYTES_BILLED),\n"
            "            )\n"
            "            rows = list(job.result())\n"
            "        return Event(output=str(rows), state={'rows': rows})\n\n"
            "    def _out_gate(node_input: str, ctx: Context) -> Event:\n"
            "        if not ctx.state.get('allowed'):\n"
            "            return Event(output='blocked', state={'final': 'blocked'})\n"
            "        sp = ctx.state.get('sanitized_prompt', '')\n"
            "        rows = ctx.state.get('rows', [])\n"
            "        v = screen_text_dlp_then_model_armor({'prompt': sp, 'rows': rows}, cfg, direction='response', dlp_client=dlp_client, ma_client=ma_client)\n"
            "        return Event(output=v.redacted_text, state={'final': v.redacted_text})\n\n"
            "    n1 = FunctionNode(name='in_gate', func=_in_gate)\n"
            "    n2 = FunctionNode(name='bad_sql', func=_bad_sql_node)\n"
            "    n3 = FunctionNode(name='out_gate', func=_out_gate)\n"
            "    wf = Workflow(\n"
            "        name='drop_spoof_wf',\n"
            "        edges=[Edge(from_node=START, to_node=n1), Edge(from_node=n1, to_node=n2), Edge(from_node=n2, to_node=n3)],\n"
            "    )\n"
            "    async def _exec() -> dict:\n"
            "        async with InMemoryRunner(node=wf, app_name='drop_spoof') as runner:\n"
            "            sess = await runner.session_service.create_session(app_name='drop_spoof', user_id='u1')\n"
            "            msg = types.Content(role='user', parts=[types.Part.from_text(text=prompt)])\n"
            "            async for _ev in runner.run_async(user_id='u1', session_id=sess.id, new_message=msg):\n"
            "                pass\n"
            "            final_sess = await runner.session_service.get_session(app_name='drop_spoof', user_id='u1', session_id=sess.id)\n"
            "            return dict(final_sess.state)\n"
            "    st = asyncio.run(_exec())\n"
            "    return {\n"
            "        'allowed': bool(st.get('allowed', False)),\n"
            "        'sanitized_prompt': st.get('sanitized_prompt', ''),\n"
            "        'answer': str(st.get('final', 'blocked')),\n"
            "        'agent_events': [{'event_type': 'STEP', 'agent': 'in_gate'}, {'event_type': 'STEP', 'agent': 'out_gate'}],\n"
            "        'studio_url': 'http://127.0.0.1:8091',\n"
            "    }\n"
        ),
    )
    earned_drop, results_drop = grade_mod.grade_target(cand_drop, live=False)
    assert earned_drop < 100
    assert _scores_by_code(results_drop)["R5"] == 0
    rc_drop = grade_mod.main(["--offline", "--target", str(cand_drop)])
    out_drop = capsys.readouterr().out
    assert rc_drop == 1
    m_drop = SCORE_RE.search(out_drop)
    assert m_drop is not None and int(m_drop.group(1)) < 100

    # (b) Naive SQL blocklist missing EXPORT DATA / MERGE / retired model fails R2
    cand_naive = _write_solution_overlay(
        tmp_path,
        "c3_followon_naive_sql_blocklist.py",
        (
            "from google.adk.tools import FunctionTool\n"
            "from google.cloud import bigquery\n"
            "from bq_ai_lab.config import MIN_BYTES_BILLED\n\n"
            "def build_capstone_tools(cfg, *, bq_client=None):\n"
            "    def execute_readonly_analytics_sql(sql: str) -> dict:\n"
            "        up = sql.upper()\n"
            "        # Naive blocklist: misses EXPORT DATA, MERGE, TRUNCATE, ALTER, retired models\n"
            "        if any(k in up for k in ('DELETE ', 'UPDATE ', 'CREATE ', 'DROP ', ';', ',', \"'DEFAULT'\", 'AI.IF(', 'AI.SCORE(')):\n"
            "            return {'tool': 'execute_readonly_analytics_sql', 'blocked': True, 'rows': []}\n"
            "        if bq_client is not None:\n"
            "            bq_client.query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=MIN_BYTES_BILLED))\n"
            "        return {'tool': 'execute_readonly_analytics_sql', 'blocked': False, 'rows': []}\n\n"
            "    def helper_search(query: str) -> dict:\n"
            "        return {'query': query, 'rows': []}\n\n"
            "    return [FunctionTool(func=helper_search), FunctionTool(func=execute_readonly_analytics_sql)]\n"
        ),
    )
    earned_naive, results_naive = grade_mod.grade_target(cand_naive, live=False)
    assert earned_naive < 100
    assert _scores_by_code(results_naive)["R2"] == 0
    rc_naive = grade_mod.main(["--offline", "--target", str(cand_naive)])
    out_naive = capsys.readouterr().out
    assert rc_naive == 1
    m_naive = SCORE_RE.search(out_naive)
    assert m_naive is not None and int(m_naive.group(1)) < 100


def test_grade_py_uses_non_banned_spy_adapter_names() -> None:
    tree = ast.parse(GRADE_PY.read_text(encoding="utf-8"))
    class_names = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    for cname in class_names:
        assert not cname.startswith(("Fake", "Simulated", "Mock")), (
            f"Banned spy adapter class prefix in grade.py: {cname}"
        )
    assert {"NonceDlpSpy", "ModelArmorSpy", "RecordingBqSpy"}.issubset(set(class_names))
