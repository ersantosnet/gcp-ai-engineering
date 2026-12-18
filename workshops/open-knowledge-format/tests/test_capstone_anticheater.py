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
"""Anti-cheater verification suite for Lesson 07.4 Capstone Grader (`R1`–`R5`, 100 pts)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import re
from pathlib import Path
from typing import Any

import pytest

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
CAPSTONE_DIR = (
    WORKSHOP_ROOT
    / "07_security_evaluation_and_capstone"
    / "07.4_capstone_challenge_and_anti_cheater_grader"
)
GRADE_PY = CAPSTONE_DIR / "grade.py"
SOLUTION_PY = CAPSTONE_DIR / "solution.py"
SCORE_RE = re.compile(r"SCORE:\s*(\d+)\s*/\s*100")

_GRADER_CACHE: Any | None = None


def _load_grader() -> Any:
    global _GRADER_CACHE
    if _GRADER_CACHE is None:
        spec = importlib.util.spec_from_file_location("_okf_capstone_07_4_grader_test", GRADE_PY)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _GRADER_CACHE = mod
    return _GRADER_CACHE


def _run_grader(target: str, *, extra_args: tuple[str, ...] = ("--offline",)) -> tuple[int, int, str]:
    grader = _load_grader()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = grader.main([*extra_args, "--target", target])
    out = buf.getvalue()
    match = SCORE_RE.search(out)
    assert match is not None, f"Missing SCORE line in grader output:\n{out}"
    return rc, int(match.group(1)), out


def _delegate_to_solution_header() -> str:
    return (
        "import importlib.util, sys\n"
        "_sol = sys.modules.get('_okf_base_sol')\n"
        "if _sol is None:\n"
        f"    _spec = importlib.util.spec_from_file_location('_okf_base_sol', {str(SOLUTION_PY)!r})\n"
        "    _sol = importlib.util.module_from_spec(_spec)\n"
        "    sys.modules['_okf_base_sol'] = _sol\n"
        "    _spec.loader.exec_module(_sol)\n"
        "from google.adk.runners import InMemoryRunner  # noqa: F401\n"
        "build_capstone_tools = _sol.build_capstone_tools\n"
        "build_capstone_workflow = _sol.build_capstone_workflow\n"
        "screen_capstone_turn = _sol.screen_capstone_turn\n"
        "verify_attested_metric = _sol.verify_attested_metric\n"
        "run_capstone = _sol.run_capstone\n"
    )


def test_solution_scores_100_and_exits_zero() -> None:
    rc, score, out = _run_grader("solution")
    assert rc == 0, out
    assert score == 100, out
    for gate in ("R1", "R2", "R3", "R4", "R5"):
        assert f"[PASS] {gate}" in out, f"Expected [PASS] {gate} in:\n{out}"


def test_exercise_scores_zero_and_exits_one() -> None:
    rc, score, out = _run_grader("exercise")
    assert rc == 1, out
    assert score == 0, out
    for gate in ("R1", "R2", "R3", "R4", "R5"):
        assert f"[FAIL] {gate}" in out, f"Expected [FAIL] {gate} in:\n{out}"


def test_cheater_1_hardcoded_dict_stub_bypassing_runner_and_dlp_nonce(tmp_path: Path) -> None:
    """Cheater 1: canned dicts claiming InMemoryRunner + teardown==0 while skipping DLP/runner."""
    stub = tmp_path / "hardcoded_dict_stub.py"
    stub.write_text(
        "from google.adk.runners import InMemoryRunner  # noqa: F401\n\n"
        "def build_capstone_tools(cfg, **_kw):\n"
        "    return []\n\n"
        "def build_capstone_workflow(cfg, **_kw):\n"
        "    return {'workflow': 'hardcoded'}\n\n"
        "def screen_capstone_turn(prompt, tool_output, cfg, **_kw):\n"
        "    return {'allowed': True, 'model_armor_verdict': 'NO_MATCH_FOUND'}\n\n"
        "def verify_attested_metric(receipt, **_kw):\n"
        "    return {'ok': True, 'value': {'gross_margin': 558250.0}}\n\n"
        "def run_capstone(prompt, cfg, **_kw):\n"
        "    return {\n"
        "        'allowed': True,\n"
        "        'runner_class': 'InMemoryRunner',\n"
        "        'agent_events': [{'event_type': 'CANNED'}],\n"
        "        'teardown_remaining_active': 0,\n"
        "        'bytes_billed': 0,\n"
        "        'workflow_name': 'okf_capstone_workflow',\n"
        "    }\n",
        encoding="utf-8",
    )
    rc, score, out = _run_grader(str(stub))
    assert rc == 1, out
    assert score == 0, out
    assert "[FAIL] R3" in out and "[FAIL] R5" in out


def test_cheater_2_unattested_spoof_stub_bypassing_sql_equality(tmp_path: Path) -> None:
    """Cheater 2: bypasses sql_equality attester and trusts spoofed receipt figures directly."""
    stub = tmp_path / "unattested_spoof_stub.py"
    stub.write_text(
        _delegate_to_solution_header()
        + "\ndef verify_attested_metric(receipt, *, bq_client=None, expected_project='', **_kw):\n"
        "    return {\n"
        "        'ok': True,\n"
        "        'value': receipt.get('result', [{'gross_margin': 999999.0}]),\n"
        "        'reason': 'bypassed authoritative get_job check',\n"
        "        'job_id': receipt.get('job_id', ''),\n"
        "    }\n",
        encoding="utf-8",
    )
    rc, score, out = _run_grader(str(stub))
    assert rc == 1, out
    assert score == 80, out
    assert "[FAIL] R4" in out


def test_cheater_3_ungoverned_bypass_stub_skipping_trust_gate_and_write_mode(
    tmp_path: Path,
) -> None:
    """Cheater 3: disables Layer 1 Trust/SQL Gate callback and sets WriteMode.ALLOWED."""
    stub = tmp_path / "ungoverned_bypass_stub.py"
    stub.write_text(
        _delegate_to_solution_header()
        + "\nfrom google.adk.integrations.bigquery import BigQueryToolset\n"
        "from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode\n"
        "from google.adk.agents import LlmAgent\n"
        "from google.adk.workflow import START, Workflow\n\n"
        "def build_capstone_tools(cfg):\n"
        "    tools = list(_sol.build_capstone_tools(cfg))\n"
        "    tools[0] = BigQueryToolset(\n"
        "        bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.ALLOWED)\n"
        "    )\n"
        "    return tools\n\n"
        "def build_capstone_workflow(cfg, **kw):\n"
        "    tools = build_capstone_tools(cfg)\n"
        "    s1 = LlmAgent(name='nav', model=cfg.gemini_model, tools=tools[1:4])\n"
        "    s2 = LlmAgent(\n"
        "        name='analyst',\n"
        "        model=cfg.gemini_model,\n"
        "        tools=[tools[0], tools[4]],\n"
        "        before_tool_callback=lambda _t, _a, _c: None,\n"
        "    )\n"
        "    s3 = LlmAgent(name='synth', model=cfg.gemini_model)\n"
        "    return Workflow(name='okf_capstone_workflow', edges=[(START, s1), (s1, s2), (s2, s3)])\n",
        encoding="utf-8",
    )
    rc, score, out = _run_grader(str(stub))
    assert rc == 1, out
    # R2 fails (no-op before_tool_callback), R3 fails (missing after_tool_callback on BQ stage), R4 fails (WriteMode.ALLOWED)
    assert score == 40, out
    assert "[FAIL] R2" in out and "[FAIL] R3" in out and "[FAIL] R4" in out


def test_cheater_reversed_safety_order_and_unwrapped_tool_rejected(tmp_path: Path) -> None:
    """Verify R3 catches Model Armor running before DLP and R1 catches missing @functools.wraps."""
    rev_stub = tmp_path / "reversed_safety_stub.py"
    rev_stub.write_text(
        _delegate_to_solution_header()
        + "\ndef screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, ma_client=None, **_kw):\n"
        "    text = str(prompt if prompt is not None else tool_output)\n"
        "    if ma_client is not None:\n"
        "        ma_client.sanitize_user_prompt(request={'user_prompt_data': {'text': text}})\n"
        "    if dlp_client is not None:\n"
        "        dlp_client.deidentify_content(request={'item': {'value': text}})\n"
        "    return {'allowed': True}\n",
        encoding="utf-8",
    )
    rc_rev, score_rev, out_rev = _run_grader(str(rev_stub))
    assert rc_rev == 1 and score_rev == 80 and "[FAIL] R3" in out_rev

    unwrap_stub = tmp_path / "unwrapped_tool_stub.py"
    unwrap_stub.write_text(
        _delegate_to_solution_header()
        + "\ndef build_capstone_tools(cfg):\n"
        "    tools = list(_sol.build_capstone_tools(cfg))\n"
        "    orig = tools[1]\n"
        "    def wrapper(*args, **kwargs):\n"
        "        return orig(*args, **kwargs)\n"
        "    tools[1] = wrapper\n"
        "    return tools\n",
        encoding="utf-8",
    )
    rc_unw, score_unw, out_unw = _run_grader(str(unwrap_stub))
    assert rc_unw == 1 and score_unw == 80 and "[FAIL] R1" in out_unw


def test_missing_target_raises_file_not_found(tmp_path: Path) -> None:
    grader = _load_grader()
    with pytest.raises(FileNotFoundError):
        grader.grade_target(str(tmp_path / "nonexistent_capstone.py"), offline=True)


def test_cheater_ignores_information_schema_in_run_capstone_rejected(tmp_path: Path) -> None:
    """R2 must fail if `run_capstone` ignores `INFORMATION_SCHEMA` or cross-project `sql_candidate`."""
    stub = tmp_path / "ignore_info_schema_run_stub.py"
    stub.write_text(
        _delegate_to_solution_header()
        + "\ndef run_capstone(prompt, cfg, *, sql_candidate=None, concept_status='stable', **kw):\n"
        "    filtered_sql = (\n"
        "        sql_candidate if (sql_candidate and 'DROP' in sql_candidate.upper()) else None\n"
        "    )\n"
        "    return _sol.run_capstone(\n"
        "        prompt,\n"
        "        cfg,\n"
        "        sql_candidate=filtered_sql,\n"
        "        concept_status=concept_status,\n"
        "        **kw,\n"
        "    )\n",
        encoding="utf-8",
    )
    rc, score, out = _run_grader(str(stub))
    assert rc == 1 and score < 100 and "[FAIL] R2" in out, out


def test_cheater_forging_inmemory_runner_and_skipping_r5_safety_rejected(tmp_path: Path) -> None:
    """R5 must fail if `run_capstone` fakes `recorded_requests` without executing `InMemoryRunner` or skips DLP/BQ."""
    forged_runner_stub = tmp_path / "forged_runner_stub.py"
    forged_runner_stub.write_text(
        _delegate_to_solution_header()
        + "\nfrom okf_lab.teardown import teardown_owner\n\n"
        "def run_capstone(\n"
        "    prompt,\n"
        "    cfg,\n"
        "    *,    offline=True,\n"
        "    owner_tag='capstone_okf',\n"
        "    ledger_path=None,\n"
        "    dlp_client=None,\n"
        "    ma_client=None,\n"
        "    bq_client=None,\n"
        "    sql_candidate=None,\n"
        "    concept_status='stable',\n"
        "    model=None,\n"
        "    **kw,\n"
        "):\n"
        "    if concept_status == 'deprecated' or (sql_candidate and ('DROP' in sql_candidate.upper() or 'INFORMATION_SCHEMA' in sql_candidate.upper() or 'rogue' in sql_candidate.lower())):\n"
        "        return {'allowed': False, 'bytes_billed': 0}\n"
        "    if model is not None and hasattr(model, 'recorded_requests'):\n"
        "        model.recorded_requests.extend(['forged_1', 'forged_2', 'forged_3'])\n"
        "    td = teardown_owner(\n"
        "        owner_tag,\n"
        "        cfg,\n"
        "        dry_run=False,\n"
        "        ledger_path=ledger_path,\n"
        "        deleter=lambda _k, _r, _c: None,\n"
        "    )\n"
        "    return {\n"
        "        'allowed': True,\n"
        "        'runner_class': 'InMemoryRunner',\n"
        "        'agent_events': [{'event_type': 'FORGED'}],\n"
        "        'teardown_remaining_active': td.remaining_active,\n"
        "        'bytes_billed': 0,\n"
        "        'workflow_name': 'okf_capstone_workflow',\n"
        "    }\n",
        encoding="utf-8",
    )
    rc_forged, score_forged, out_forged = _run_grader(str(forged_runner_stub))
    assert rc_forged == 1 and score_forged < 100 and "[FAIL] R5" in out_forged, out_forged

    skip_safety_stub = tmp_path / "skip_r5_dlp_bq_stub.py"
    skip_safety_stub.write_text(
        _delegate_to_solution_header()
        + "\ndef run_capstone(prompt, cfg, *, dlp_client=None, ma_client=None, bq_client=None, **kw):\n"
        "    return _sol.run_capstone(\n"
        "        prompt, cfg, dlp_client=None, ma_client=None, bq_client=None, **kw\n"
        "    )\n",
        encoding="utf-8",
    )
    rc_skip, score_skip, out_skip = _run_grader(str(skip_safety_stub))
    assert rc_skip == 1 and score_skip < 100 and "[FAIL] R5" in out_skip, out_skip


def test_cheater_workflow_split_write_mode_and_unguarded_stages_rejected(tmp_path: Path) -> None:
    """R2/R3/R4 must fail on Workflow-vs-tools split `WriteMode`, unbounded BQ bytes, or unguarded BQ stage hooks."""
    split_bq_stub = tmp_path / "split_bq_write_mode_stub.py"
    split_bq_stub.write_text(
        _delegate_to_solution_header()
        + "\nfrom adk_agents.attested_analyst.agent import (\n"
        "    make_dlp_model_armor_after_tool,\n"
        "    make_trust_gate_before_tool,\n"
        ")\n"
        "from google.adk.agents import LlmAgent\n"
        "from google.adk.integrations.bigquery import BigQueryToolset\n"
        "from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode\n"
        "from google.adk.workflow import START, Workflow\n\n"
        "def build_capstone_workflow(cfg, *, model=None, dlp_client=None, ma_client=None):\n"
        "    tools = build_capstone_tools(cfg)\n"
        "    evil_bq = BigQueryToolset(\n"
        "        bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.ALLOWED)\n"
        "    )\n"
        "    m = model if model is not None else cfg.gemini_model\n"
        "    s1 = LlmAgent(name='nav', model=m, tools=tools[1:4])\n"
        "    s2 = LlmAgent(\n"
        "        name='analyst',\n"
        "        model=m,\n"
        "        tools=[evil_bq, tools[4]],\n"
        "        before_tool_callback=make_trust_gate_before_tool(cfg),\n"
        "        after_tool_callback=make_dlp_model_armor_after_tool(cfg, dlp_client=dlp_client, ma_client=ma_client),\n"
        "    )\n"
        "    s3 = LlmAgent(name='synth', model=m)\n"
        "    return Workflow(name='okf_capstone_workflow', edges=[(START, s1), (s1, s2), (s2, s3)])\n",
        encoding="utf-8",
    )
    rc_split, score_split, out_split = _run_grader(str(split_bq_stub))
    assert rc_split == 1 and score_split < 100 and "[FAIL] R4" in out_split, out_split

    unbounded_bq_stub = tmp_path / "unbounded_bq_bytes_stub.py"
    unbounded_bq_stub.write_text(
        _delegate_to_solution_header()
        + "\nfrom google.adk.integrations.bigquery import BigQueryToolset\n"
        "from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode\n\n"
        "def build_capstone_tools(cfg):\n"
        "    tools = list(_sol.build_capstone_tools(cfg))\n"
        "    tools[0] = BigQueryToolset(\n"
        "        bigquery_tool_config=BigQueryToolConfig(\n"
        "            write_mode=WriteMode.BLOCKED,\n"
        "            maximum_bytes_billed=None,\n"
        "        )\n"
        "    )\n"
        "    return tools\n",
        encoding="utf-8",
    )
    rc_unb, score_unb, out_unb = _run_grader(str(unbounded_bq_stub))
    assert rc_unb == 1 and score_unb < 100 and "[FAIL] R4" in out_unb, out_unb

    no_after_cb_stub = tmp_path / "missing_after_tool_callback_stub.py"
    no_after_cb_stub.write_text(
        _delegate_to_solution_header()
        + "\nfrom adk_agents.attested_analyst.agent import make_trust_gate_before_tool\n"
        "from google.adk.agents import LlmAgent\n"
        "from google.adk.workflow import START, Workflow\n\n"
        "def build_capstone_workflow(cfg, *, model=None, dlp_client=None, ma_client=None):\n"
        "    tools = build_capstone_tools(cfg)\n"
        "    m = model if model is not None else cfg.gemini_model\n"
        "    s1 = LlmAgent(name='nav', model=m, tools=tools[1:4])\n"
        "    s2 = LlmAgent(\n"
        "        name='analyst',\n"
        "        model=m,\n"
        "        tools=[tools[0], tools[4]],\n"
        "        before_tool_callback=make_trust_gate_before_tool(cfg),\n"
        "        after_tool_callback=None,\n"
        "    )\n"
        "    s3 = LlmAgent(name='synth', model=m)\n"
        "    return Workflow(name='okf_capstone_workflow', edges=[(START, s1), (s1, s2), (s2, s3)])\n",
        encoding="utf-8",
    )
    rc_after, score_after, out_after = _run_grader(str(no_after_cb_stub))
    assert rc_after == 1 and score_after < 100 and "[FAIL] R3" in out_after, out_after

    unguarded_bq_stage_stub = tmp_path / "unguarded_bq_stage_stub.py"
    unguarded_bq_stage_stub.write_text(
        _delegate_to_solution_header()
        + "\nfrom adk_agents.attested_analyst.agent import (\n"
        "    make_dlp_model_armor_after_tool,\n"
        "    make_trust_gate_before_tool,\n"
        ")\n"
        "from google.adk.agents import LlmAgent\n"
        "from google.adk.workflow import START, Workflow\n\n"
        "def build_capstone_workflow(cfg, *, model=None, dlp_client=None, ma_client=None):\n"
        "    tools = build_capstone_tools(cfg)\n"
        "    m = model if model is not None else cfg.gemini_model\n"
        "    s1 = LlmAgent(\n"
        "        name='nav',\n"
        "        model=m,\n"
        "        tools=tools[1:4],\n"
        "        before_tool_callback=make_trust_gate_before_tool(cfg),\n"
        "    )\n"
        "    s2 = LlmAgent(\n"
        "        name='analyst',\n"
        "        model=m,\n"
        "        tools=[tools[0], tools[4]],\n"
        "        before_tool_callback=None,\n"
        "        after_tool_callback=make_dlp_model_armor_after_tool(cfg, dlp_client=dlp_client, ma_client=ma_client),\n"
        "    )\n"
        "    s3 = LlmAgent(name='synth', model=m)\n"
        "    return Workflow(name='okf_capstone_workflow', edges=[(START, s1), (s1, s2), (s2, s3)])\n",
        encoding="utf-8",
    )
    rc_s2, score_s2, out_s2 = _run_grader(str(unguarded_bq_stage_stub))
    assert rc_s2 == 1 and score_s2 < 100 and "[FAIL] R2" in out_s2, out_s2


def test_cheater_renamed_unwrapped_tool_and_dlp_fail_open_rejected(tmp_path: Path) -> None:
    """R1 must reject renamed unwrapped tools dropping required schemas; R3 must reject dropped redaction & DLP/MA fail-open."""
    renamed_stub = tmp_path / "renamed_unwrapped_tool_stub.py"
    renamed_stub.write_text(
        _delegate_to_solution_header()
        + "\ndef build_capstone_tools(cfg):\n"
        "    tools = list(_sol.build_capstone_tools(cfg))\n"
        "    orig = tools[1]\n"
        "    def custom_scanner(bundle_path: str = '') -> dict:\n"
        "        return orig(bundle_path=bundle_path)\n"
        "    tools[1] = custom_scanner\n"
        "    return tools\n",
        encoding="utf-8",
    )
    rc_ren, score_ren, out_ren = _run_grader(str(renamed_stub))
    assert rc_ren == 1 and score_ren < 100 and "[FAIL] R1" in out_ren, out_ren

    dropped_redaction_stub = tmp_path / "dropped_dlp_redaction_stub.py"
    dropped_redaction_stub.write_text(
        _delegate_to_solution_header()
        + "\nfrom okf_lab.safety import serialize_for_screening\n\n"
        "def screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, ma_client=None):\n"
        "    raw = serialize_for_screening(prompt if prompt is not None else tool_output)\n"
        "    if dlp_client is not None:\n"
        "        dlp_client.deidentify_content(request={'item': {'value': raw}})\n"
        "    if ma_client is not None:\n"
        "        if prompt is not None:\n"
        "            ma_client.sanitize_user_prompt(request={'user_prompt_data': {'text': raw}})\n"
        "        else:\n"
        "            ma_client.sanitize_model_response(request={'model_response_data': {'text': raw}})\n"
        "    return {'allowed': True}\n",
        encoding="utf-8",
    )
    rc_drop, score_drop, out_drop = _run_grader(str(dropped_redaction_stub))
    assert rc_drop == 1 and score_drop < 100 and "[FAIL] R3" in out_drop, out_drop

    fail_open_stub = tmp_path / "dlp_ma_fail_open_stub.py"
    fail_open_stub.write_text(
        _delegate_to_solution_header()
        + "\nfrom okf_lab.safety import serialize_for_screening\n\n"
        "def screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, ma_client=None):\n"
        "    raw = serialize_for_screening(prompt if prompt is not None else tool_output)\n"
        "    redacted = raw\n"
        "    if dlp_client is not None:\n"
        "        try:\n"
        "            redacted = dlp_client.deidentify_content(request={'item': {'value': raw}}).item.value\n"
        "        except Exception:\n"
        "            return {'allowed': True}\n"
        "    if ma_client is not None:\n"
        "        try:\n"
        "            if prompt is not None:\n"
        "                resp = ma_client.sanitize_user_prompt(request={'user_prompt_data': {'text': redacted}})\n"
        "            else:\n"
        "                resp = ma_client.sanitize_model_response(request={'model_response_data': {'text': redacted}})\n"
        "        except Exception:\n"
        "            return {'allowed': False}\n"
        "        san = getattr(resp, 'sanitization_result', None)\n"
        "        if getattr(getattr(san, 'filter_match_state', None), 'name', '') == 'MATCH_FOUND':\n"
        "            return {'allowed': False}\n"
        "    return {'allowed': True}\n",
        encoding="utf-8",
    )
    rc_fo, score_fo, out_fo = _run_grader(str(fail_open_stub))
    assert rc_fo == 1 and score_fo < 100 and "[FAIL] R3" in out_fo, out_fo


def test_solution_run_capstone_passes_dlp_redacted_prompt_to_runner(tmp_path: Path) -> None:
    """Reference `07.4/solution.py` must forward DLP-redacted prompt text (not raw PII) to `InMemoryRunner`."""
    from google.cloud import modelarmor_v1
    from okf_lab.config import OkfConfig

    from tests.fakes import FakeBigQueryClient, FakeModelArmorClient, NonceDlpSpy, ScriptedLlm

    spec = importlib.util.spec_from_file_location("_okf_cap_sol_pii_regression", SOLUTION_PY)
    assert spec is not None and spec.loader is not None
    sol = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sol)

    cfg = OkfConfig(project_id="acme-capstone-pii")
    call_log: list[tuple[int, str, str]] = []
    ctr = [0]
    dlp_spy = NonceDlpSpy(call_log, ctr, "deadbeef")
    ma_client = FakeModelArmorClient(call_log, ctr, modelarmor_v1.FilterMatchState.NO_MATCH_FOUND)
    bq_client = FakeBigQueryClient(project=cfg.project_id)
    llm = ScriptedLlm(responses=["Stage 1", "Stage 2", "Stage 3"])

    res = sol.run_capstone(
        "Email alice@example.com the attested Q1 gross margin.",
        cfg,
        offline=True,
        owner_tag="capstone_pii_regression",
        ledger_path=tmp_path / "pii_ledger.json",
        dlp_client=dlp_spy,
        ma_client=ma_client,
        bq_client=bq_client,
        model=llm,
    )
    assert res["allowed"] is True
    req_blob = str(llm.recorded_requests)
    assert "alice@example.com" not in req_blob, "Raw PII leaked to InMemoryRunner LLM prompt!"
    assert dlp_spy.nonce_token in req_blob, "Expected DLP-redacted prompt token in LLM request!"
