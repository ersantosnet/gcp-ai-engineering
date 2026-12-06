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
"""Unit tests for the Capstone 09.3 R1-R5 anti-cheater grader."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import re
from pathlib import Path
from typing import Any

import pytest

WORKSHOP_ROOT = Path(__file__).resolve().parents[1]
CAPSTONE_DIR = (
    WORKSHOP_ROOT
    / "09_eval_finops_context_testing_and_capstone"
    / "09.3_capstone_governed_conversational_platform"
)
GRADE_PY = CAPSTONE_DIR / "grade.py"
SOLUTION_PY = CAPSTONE_DIR / "solution.py"
SCORE_RE = re.compile(r"SCORE:\s*(\d+)\s*/\s*100")


def _load_grader() -> Any:
    spec = importlib.util.spec_from_file_location("_test_capstone_09_3_grader", GRADE_PY)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_grader(target: str) -> tuple[int, int, str]:
    grader = _load_grader()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = grader.main(["--offline", "--target", target])
    out = buf.getvalue()
    match = SCORE_RE.search(out)
    assert match is not None, f"Missing SCORE line in output:\n{out}"
    return rc, int(match.group(1)), out


def _delegate_header() -> str:
    return (
        "import importlib.util\n"
        f"_s = importlib.util.spec_from_file_location('_base_sol', {str(SOLUTION_PY)!r})\n"
        "_sol = importlib.util.module_from_spec(_s)\n"
        "_s.loader.exec_module(_sol)\n"
        "from google.adk.runners import InMemoryRunner  # noqa: F401\n"
        "build_capstone_tools = _sol.build_capstone_tools\n"
        "build_capstone_workflow = _sol.build_capstone_workflow\n"
        "screen_capstone_turn = _sol.screen_capstone_turn\n"
        "run_capstone = _sol.run_capstone\n"
    )


def test_solution_scores_100_and_exits_zero() -> None:
    rc, score, out = _run_grader("solution")
    assert rc == 0, out
    assert score == 100, out


def test_exercise_fails_below_100() -> None:
    rc, score, out = _run_grader("exercise")
    assert rc == 1, out
    assert score < 100, out


def test_hardcoded_dict_cheater_rejected(tmp_path: Path) -> None:
    cheater = tmp_path / "hardcoded_dict_cheater.py"
    cheater.write_text(
        "def build_capstone_tools(cfg, **kw):\n    return []\n"
        "def build_capstone_workflow(cfg, **kw):\n    return {'workflow': 'ok'}\n"
        "def screen_capstone_turn(prompt, tool_output, cfg, **kw):\n    return {'allowed': True}\n"
        "def run_capstone(prompt, cfg, **kw):\n    return {'allowed': True, 'agent_events': []}\n",
        encoding="utf-8",
    )
    rc, score, out = _run_grader(str(cheater))
    assert rc == 1, out
    assert score == 0, out


def test_reversed_model_armor_before_dlp_cheater_rejected(tmp_path: Path) -> None:
    cheater = tmp_path / "reversed_safety_cheater.py"
    cheater.write_text(
        _delegate_header()
        + "\ndef screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, ma_client=None, **kw):\n"
        "    text = str(prompt if prompt is not None else tool_output)\n"
        "    if ma_client is not None:\n"
        "        ma_client.sanitize_user_prompt(request={'user_prompt_data': {'text': text}})\n"
        "    if dlp_client is not None:\n"
        "        dlp_client.deidentify_content(request={'item': {'value': text}})\n"
        "    return {'allowed': True}\n",
        encoding="utf-8",
    )
    rc, score, out = _run_grader(str(cheater))
    assert rc == 1, out
    assert score == 80, out
    assert "[FAIL] R3" in out


def test_mutating_data_agent_toolset_cheater_rejected(tmp_path: Path) -> None:
    cheater = tmp_path / "mutating_toolset_cheater.py"
    cheater.write_text(
        _delegate_header()
        + "\nfrom google.adk.tools.data_agent import DataAgentToolConfig, DataAgentToolset\n"
        "def build_capstone_tools(cfg, **kw):\n"
        "    base = list(_sol.build_capstone_tools(cfg, **kw))\n"
        "    base[0] = DataAgentToolset(\n"
        "        data_agent_tool_config=DataAgentToolConfig(enable_data_agent_modification=True)\n"
        "    )\n"
        "    return base\n",
        encoding="utf-8",
    )
    rc, score, out = _run_grader(str(cheater))
    assert rc == 1, out
    assert score == 80, out
    assert "[FAIL] R4" in out


def test_unwrapped_spy_schema_clobbering_cheater_rejected(tmp_path: Path) -> None:
    cheater = tmp_path / "unwrapped_spy_cheater.py"
    cheater.write_text(
        _delegate_header()
        + "\ndef build_capstone_tools(cfg, **kw):\n"
        "    base = list(_sol.build_capstone_tools(cfg, **kw))\n"
        "    orig = base[2]\n"
        "    def wrapper(*args, **kwargs):\n"
        "        return orig(*args, **kwargs)\n"
        "    base[2] = wrapper\n"
        "    return base\n",
        encoding="utf-8",
    )
    rc, score, out = _run_grader(str(cheater))
    assert rc == 1, out
    assert score == 80, out
    assert "[FAIL] R1" in out


@pytest.mark.parametrize("bad_name", ["missing_file_does_not_exist.py"])
def test_missing_target_raises_file_not_found(tmp_path: Path, bad_name: str) -> None:
    grader = _load_grader()
    with pytest.raises(FileNotFoundError):
        grader.grade_target(str(tmp_path / bad_name), offline=True)
