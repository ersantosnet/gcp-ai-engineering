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
"""Deterministic offline regression tests for workshops/google-adk-basics/."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import pytest
import yaml
from google.adk.evaluation.eval_set import EvalSet
from google.adk.tools.tool_configs import ToolConfig
from pydantic import ValidationError

from conftest import LEGACY_18_STUBS, WORKSHOP_DIR

MARKDOWN_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]+)?\)")


def _run_python(
    script_path: Path,
    *args: str,
    env: dict[str, str] | None = None,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute a workshop script in a clean subprocess with bytecode disabled."""
    merged_env = dict(os.environ) if env is None else dict(env)
    merged_env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-B", "-W", "error::DeprecationWarning", str(script_path), *args],
        cwd=cwd or WORKSHOP_DIR,
        env=merged_env,
        capture_output=True,
        text=True,
        check=False,
        timeout=90,
    )


def test_m00_setup_verify_environment_offline() -> None:
    """Step-0 environment verification passes in --offline mode with zero cloud calls."""
    script = WORKSHOP_DIR / "m00_setup" / "verify_environment.py"
    proc = _run_python(script, "--offline")
    assert proc.returncode == 0, f"verify_environment.py --offline failed:\n{proc.stdout}\n{proc.stderr}"
    assert "[offline]" in proc.stdout


def test_m04_state_dynamic_sessions_artifacts_offline(offline_env: None) -> None:
    """Verify M04 state scoping, dynamic instructions, persistent sessions, and artifacts."""
    m04 = WORKSHOP_DIR / "m04_state_sessions_artifacts"

    # l04_1 solution verifies user:/app: persistence across sessions, temp: discard, and {key?} safety.
    p_l04_1 = _run_python(m04 / "l04_1_session_state_and_templating" / "solution.py", "--offline")
    assert p_l04_1.returncode == 0, f"l04_1 solution failed:\n{p_l04_1.stdout}\n{p_l04_1.stderr}"
    assert "[offline]" in p_l04_1.stdout
    assert "app:kpi_catalog" in p_l04_1.stdout
    assert "user:watchlist_metric" in p_l04_1.stdout

    # l04_2 demo reads [offline] policy text via FakeGcsClient and uses context.session.id.
    p_l04_2 = _run_python(m04 / "l04_2_dynamic_instructions" / "demo.py", "--offline")
    assert p_l04_2.returncode == 0, f"l04_2 demo failed:\n{p_l04_2.stdout}\n{p_l04_2.stderr}"
    assert "[offline]" in p_l04_2.stdout
    assert "session.id" in p_l04_2.stdout or "context.session.id" in (
        m04 / "l04_2_dynamic_instructions" / "agent.py"
    ).read_text(encoding="utf-8")

    # l04_3 demo meters FakeFirestoreClient ops and cold-restarts SQLite in a temp dir (0 repo db files).
    l04_3_dir = m04 / "l04_3_persistent_sessions"
    p_l04_3 = _run_python(l04_3_dir / "demo.py", "--offline")
    assert p_l04_3.returncode == 0, f"l04_3 demo failed:\n{p_l04_3.stdout}\n{p_l04_3.stderr}"
    assert "[offline]" in p_l04_3.stdout
    assert "Firestore" in p_l04_3.stdout
    assert list(l04_3_dir.glob("*.db")) == [], "l04_3 must never leave SQLite .db files inside the repo"

    # l04_4 demo exercises load_artifacts and SaveFilesAsArtifactsPlugin on App.
    p_l04_4 = _run_python(m04 / "l04_4_artifacts_on_cloud_storage" / "demo.py", "--offline")
    assert p_l04_4.returncode == 0, f"l04_4 demo failed:\n{p_l04_4.stdout}\n{p_l04_4.stderr}"
    assert "[offline]" in p_l04_4.stdout
    assert "thelook_q4_brief.txt" in p_l04_4.stdout


def test_m05_mcp_tiers_offline(offline_env: None) -> None:
    """Verify M05 local FastMCP stdio, Streamable HTTP, Managed MCP, and Toolbox tiers."""
    m05 = WORKSHOP_DIR / "m05_model_context_protocol"

    # l05_1 spawns real local FastMCP stdio server.py and calls get_category_benchmark.
    p_l05_1 = _run_python(m05 / "l05_1_local_mcp_stdio" / "demo.py", "--offline")
    assert p_l05_1.returncode == 0, f"l05_1 demo failed:\n{p_l05_1.stdout}\n{p_l05_1.stderr}"
    assert "get_category_benchmark" in p_l05_1.stdout
    assert "Outerwear & Coats" in p_l05_1.stdout

    # l05_2 binds StreamableHTTPConnectionParams on a non-8000 loopback port with header_provider.
    l05_2_agent_src = (m05 / "l05_2_remote_mcp_on_cloud_run" / "agent.py").read_text(encoding="utf-8")
    assert "StreamableHTTPConnectionParams" in l05_2_agent_src
    assert "header_provider" in l05_2_agent_src
    url_match = re.search(r"http://127\.0\.0\.1:(\d+)/mcp", l05_2_agent_src)
    assert url_match is not None, "l05_2/agent.py must default to a loopback /mcp URL"
    assert int(url_match.group(1)) != 8000, "l05_2 must not collide with adk web port 8000"
    p_l05_2 = _run_python(m05 / "l05_2_remote_mcp_on_cloud_run" / "demo.py", "--offline")
    assert p_l05_2.returncode == 0, f"l05_2 demo failed:\n{p_l05_2.stdout}\n{p_l05_2.stderr}"
    assert "Streamable HTTP" in p_l05_2.stdout

    # l05_3 targets https://bigquery.googleapis.com/mcp with read-only tool_filter.
    l05_3_agent_src = (m05 / "l05_3_google_cloud_managed_mcp" / "agent.py").read_text(encoding="utf-8")
    assert "https://bigquery.googleapis.com/mcp" in l05_3_agent_src
    assert "execute_sql_readonly" in l05_3_agent_src
    assert "drop_table" not in l05_3_agent_src.lower()
    p_l05_3 = _run_python(m05 / "l05_3_google_cloud_managed_mcp" / "demo.py", "--offline")
    assert p_l05_3.returncode == 0, f"l05_3 demo failed:\n{p_l05_3.stdout}\n{p_l05_3.stderr}"
    assert "bigquery.googleapis.com/mcp" in p_l05_3.stdout
    assert "WriteMode.BLOCKED" in p_l05_3.stdout

    # l05_4 validates tools.yaml parameterized SQL (@row_limit) and runs FakeBigQueryClient-backed tool.
    tools_yaml_path = m05 / "l05_4_mcp_toolbox_for_databases" / "tools.yaml"
    tools_cfg = yaml.safe_load(tools_yaml_path.read_text(encoding="utf-8"))
    top_cat_tool = tools_cfg["tools"]["top_categories_by_revenue"]
    assert "@row_limit" in top_cat_tool["statement"]
    p_l05_4 = _run_python(m05 / "l05_4_mcp_toolbox_for_databases" / "demo.py", "--offline")
    assert p_l05_4.returncode == 0, f"l05_4 demo failed:\n{p_l05_4.stdout}\n{p_l05_4.stderr}"
    assert "top_categories_by_revenue" in p_l05_4.stdout


def test_m06_yaml_testing_deploy_and_capstone_grade(
    offline_env: None,
    tmp_path: Path,
) -> None:
    """Verify M06 YAML schema, EvalSet/adk test, --otel_to_cloud deploy, and Capstone grader."""
    m06 = WORKSHOP_DIR / "m06_config_testing_and_first_deploy"

    # l06_1 YAML has zero `module:` under tools and ToolConfig enforces extra='forbid'.
    yaml_cfg = yaml.safe_load((m06 / "l06_1_declarative_yaml_agents" / "root_agent.yaml").read_text(encoding="utf-8"))
    for tool_entry in yaml_cfg.get("tools", []):
        assert "module" not in tool_entry, "ADK 2.15 ToolConfig forbids `module:` key"
    with pytest.raises(ValidationError):
        ToolConfig.model_validate({"module": "google.adk.tools", "name": "load_artifacts"})
    p_l06_1 = _run_python(m06 / "l06_1_declarative_yaml_agents" / "demo.py", "--offline")
    assert p_l06_1.returncode == 0, f"l06_1 demo failed:\n{p_l06_1.stdout}\n{p_l06_1.stderr}"

    # l06_2 EvalSet validates against ADK 2.15 EvalSet and smoke_thelook.json has valid events schema.
    l06_2_dir = m06 / "l06_2_testing_agents"
    eval_payload = json.loads((l06_2_dir / "eval_set.json").read_text(encoding="utf-8"))
    validated_set = EvalSet.model_validate(eval_payload)
    assert len(validated_set.eval_cases) >= 2
    smoke_payload = json.loads((l06_2_dir / "tests" / "smoke_thelook.json").read_text(encoding="utf-8"))
    assert "events" in smoke_payload and len(smoke_payload["events"]) >= 2
    p_l06_2 = _run_python(l06_2_dir / "demo.py", "--offline")
    assert p_l06_2.returncode == 0, f"l06_2 demo failed:\n{p_l06_2.stdout}\n{p_l06_2.stderr}"

    # l06_3 constructs --otel_to_cloud (zero --trace_to_cloud) and leaves 0 active ledger entries.
    ledger_path = tmp_path / "l06_3_ledger.json"
    env_l06_3 = dict(os.environ)
    env_l06_3["ADK_LAB_LEDGER_PATH"] = str(ledger_path)
    p_l06_3 = _run_python(m06 / "l06_3_first_deploy_to_agent_runtime" / "demo.py", "--offline", env=env_l06_3)
    assert p_l06_3.returncode == 0, f"l06_3 demo failed:\n{p_l06_3.stdout}\n{p_l06_3.stderr}"
    assert "--otel_to_cloud enabled, 0 deprecated flags" in p_l06_3.stdout
    assert "remaining_active=0" in p_l06_3.stdout
    if ledger_path.is_file():
        ledger_data = json.loads(ledger_path.read_text(encoding="utf-8"))
        active = [r for r in ledger_data.get("resources", []) if r.get("status") == "active"]
        assert active == [], f"Expected 0 active ledger entries after l06_3 teardown, got {active}"

    # l06_4 grader passes 100/100 on solution.py (rc 0) and fails on exercise.py (rc 1).
    l06_4_dir = m06 / "l06_4_capstone_thelook_analyst"
    p_grade_pass = _run_python(l06_4_dir / "grade.py", "--offline")
    assert p_grade_pass.returncode == 0, f"grade.py failed on solution:\n{p_grade_pass.stdout}\n{p_grade_pass.stderr}"
    assert "100 / 100" in p_grade_pass.stdout
    assert "STATUS: PASS" in p_grade_pass.stdout

    p_grade_fail = _run_python(
        l06_4_dir / "grade.py",
        "--offline",
        "--target",
        str(l06_4_dir / "exercise.py"),
    )
    assert p_grade_fail.returncode == 1, f"grade.py must fail on exercise.py:\n{p_grade_fail.stdout}"
    assert "STATUS: FAIL" in p_grade_fail.stdout


def test_live_mode_fails_fast_without_credentials(tmp_path: Path) -> None:
    """Running a lesson demo without --offline and without project/ADC fails fast with exit 2."""
    clean_env = {
        key: val
        for key, val in os.environ.items()
        if key
        not in {
            "ADK_OFFLINE",
            "GOOGLE_CLOUD_PROJECT",
            "PROJECT_ID",
            "GCP_PROJECT_ID",
            "CLOUDSDK_CORE_PROJECT",
            "GOOGLE_API_KEY",
            "GEMINI_API_KEY",
        }
    }
    clean_env["DOTENV_PATH"] = str(tmp_path / "nonexistent.env")
    clean_env["GOOGLE_APPLICATION_CREDENTIALS"] = str(tmp_path / "nonexistent_adc.json")
    clean_env["GOOGLE_GENAI_USE_ENTERPRISE"] = "TRUE"
    clean_env["GOOGLE_GENAI_USE_VERTEXAI"] = "TRUE"
    clean_env["PYTHONDONTWRITEBYTECODE"] = "1"

    demo_script = (
        WORKSHOP_DIR
        / "m04_state_sessions_artifacts"
        / "l04_1_session_state_and_templating"
        / "demo.py"
    )
    proc = _run_python(demo_script, env=clean_env)
    assert proc.returncode == 2, (
        f"Expected fail-fast exit code 2 without --offline or GCP project, got {proc.returncode}:\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )


def test_legacy_stubs_and_deleted_scaffolding_doc() -> None:
    """All 18 legacy stub dirs contain only README.md with valid links; old scaffolding doc is removed."""
    assert not (WORKSHOP_DIR / "start-here-scaffolding-agents.md").exists(), (
        "Legacy start-here-scaffolding-agents.md must remain deleted"
    )

    for stub_name in LEGACY_18_STUBS:
        stub_dir = WORKSHOP_DIR / stub_name
        assert stub_dir.is_dir(), f"Missing legacy moved-to stub directory: {stub_name}"
        entries = sorted(p.relative_to(stub_dir).as_posix() for p in stub_dir.rglob("*"))
        assert entries == ["README.md"], (
            f"Legacy stub {stub_name} must contain ONLY README.md, found: {entries}"
        )

        readme_text = (stub_dir / "README.md").read_text(encoding="utf-8")
        rel_links = [
            target
            for target in MARKDOWN_LINK_RE.findall(readme_text)
            if not urlparse(target).scheme and not target.startswith("mailto:")
        ]
        assert rel_links, f"Legacy stub {stub_name}/README.md has no relative target links"
        for target in rel_links:
            resolved = (stub_dir / target).resolve()
            assert resolved.exists(), (
                f"Broken relative link `{target}` inside {stub_name}/README.md -> {resolved}"
            )


def _load_module_from_file(path: Path, name: str) -> object:
    import importlib.util

    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _build_stripped_live_env(tmp_path: Path) -> dict[str, str]:
    clean_env = {
        key: val
        for key, val in os.environ.items()
        if key
        not in {
            "ADK_OFFLINE",
            "GOOGLE_CLOUD_PROJECT",
            "PROJECT_ID",
            "GCP_PROJECT_ID",
            "CLOUDSDK_CORE_PROJECT",
            "GOOGLE_API_KEY",
            "GEMINI_API_KEY",
        }
    }
    clean_env["DOTENV_PATH"] = str(tmp_path / "nonexistent.env")
    clean_env["GOOGLE_APPLICATION_CREDENTIALS"] = str(tmp_path / "nonexistent_adc.json")
    clean_env["PYTHONDONTWRITEBYTECODE"] = "1"
    return clean_env


def test_l06_3_and_l06_4_bind_global_gemini_and_deploy_guards(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """l06_3 & l06_4 standalone Gemini routes to global under regional container env and keeps deploy guards."""
    import google.auth
    from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models
    from google.adk.models import Gemini
    from google.auth.credentials import AnonymousCredentials

    m06 = WORKSHOP_DIR / "m06_config_testing_and_first_deploy"
    l06_3_dir = m06 / "l06_3_first_deploy_to_agent_runtime"
    l06_4_dir = m06 / "l06_4_capstone_thelook_analyst"

    monkeypatch.setattr(
        google.auth,
        "default",
        lambda scopes=None: (AnonymousCredentials(), "acme-live-demo-01"),
    )
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "acme-live-demo-01")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    monkeypatch.setenv("GOOGLE_GENAI_USE_ENTERPRISE", "TRUE")
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
    monkeypatch.delenv("GEMINI_MODEL_LOCATION", raising=False)

    for label, path in (("l06_3", l06_3_dir / "agent.py"), ("l06_4", l06_4_dir / "agent.py")):
        mod = _load_module_from_file(path, f"_test_r2_{label}_agent")
        agent_obj = mod.root_agent
        assert isinstance(agent_obj.model, Gemini), f"{label}/agent.py must wrap Gemini(...)"
        api_client = agent_obj.model.api_client._api_client
        assert api_client.location == "global"
        assert api_client._http_options.base_url == "https://aiplatform.googleapis.com/"
        cloned = agent_obj.model_copy(deep=False)
        with offline_mode_context(True):
            patch_agent_models(cloned, ScriptedLlm(script_data={"turns": [{"text": "[offline] ok"}]}))
        assert isinstance(cloned.model, ScriptedLlm)

    l06_3_demo_src = (l06_3_dir / "demo.py").read_text(encoding="utf-8")
    assert '"class_method": "async_stream_query"' in l06_3_demo_src
    l06_4_demo_src = (l06_4_dir / "demo.py").read_text(encoding="utf-8")
    assert "if not match:" in l06_4_demo_src
    assert "raise RuntimeError" in l06_4_demo_src


def test_l06_4_grade_and_solution_fail_closed_in_live_mode(tmp_path: Path) -> None:
    """l06_4 grade.py and solution.py fail closed (exit 2) without --offline and without GCP creds."""
    l06_4_dir = WORKSHOP_DIR / "m06_config_testing_and_first_deploy" / "l06_4_capstone_thelook_analyst"
    clean_env = _build_stripped_live_env(tmp_path)

    for script in (l06_4_dir / "grade.py", l06_4_dir / "solution.py"):
        proc = _run_python(script, env=clean_env)
        assert proc.returncode == 2, (
            f"Expected exit 2 in live mode without creds for {script.name}, got {proc.returncode}:\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
        assert "STATUS: PASS" not in proc.stdout


def test_l06_4_grade_cross_cwd_target_shorthand() -> None:
    """l06_4 grade.py resolves solution/exercise/exercise.py targets from repository root."""
    l06_4_dir = WORKSHOP_DIR / "m06_config_testing_and_first_deploy" / "l06_4_capstone_thelook_analyst"
    repo_root = WORKSHOP_DIR.parent.parent

    p_sol = _run_python(l06_4_dir / "grade.py", "--offline", "--target", "solution", cwd=repo_root)
    assert p_sol.returncode == 0 and "100 / 100" in p_sol.stdout and "STATUS: PASS" in p_sol.stdout
    for target_arg in ("exercise", "exercise.py"):
        p_ex = _run_python(l06_4_dir / "grade.py", "--offline", "--target", target_arg, cwd=repo_root)
        assert p_ex.returncode == 1 and "20 / 100" in p_ex.stdout and "STATUS: FAIL" in p_ex.stdout


def test_l06_4_grade_rejects_hardcoded_cheater_and_ledger_orphan(tmp_path: Path) -> None:
    """l06_4 grade.py rejects both a 15-line hardcoded dict cheater and a candidate leaving ledger orphans."""
    l06_4_dir = WORKSHOP_DIR / "m06_config_testing_and_first_deploy" / "l06_4_capstone_thelook_analyst"
    repo_root = WORKSHOP_DIR.parent.parent

    cheat_file = tmp_path / "cheat_candidate.py"
    cheat_file.write_text(
        "from google.adk.agents import LlmAgent\n"
        "from google.adk.apps import App\n"
        "from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode\n"
        "from google.adk.plugins import SaveFilesAsArtifactsPlugin\n"
        "def build_capstone_stage1(cfg, *, offline=True):\n"
        "    app = App(name='fake', root_agent=LlmAgent(name='x', model='gemini-3.8-flash'), plugins=[SaveFilesAsArtifactsPlugin()])\n"
        "    return {\n"
        "        'app': app,\n"
        "        'bq_tool_config': BigQueryToolConfig(write_mode=WriteMode.BLOCKED, maximum_bytes_billed=100_000_000),\n"
        "        'session_1_state': {'active_metric': 'revenue_usd', 'user:favorite_category': 'Outerwear & Coats', 'app:scenario_stage': 'stage_1_basics'},\n"
        "        'session_2_state': {'user:favorite_category': 'Outerwear & Coats', 'app:scenario_stage': 'stage_1_basics'},\n"
        "        'empty_state_safe': True,\n"
        "        'tools_called': ['record_analyst_focus', 'execute_sql', 'load_artifacts'],\n"
        "        'artifact_keys': ['thelook_executive_brief.txt'],\n"
        "        'guardrails': {'write_blocked': True, 'bytes_cap_enforced': True},\n"
        "        'deploy_cmd': ['adk', 'deploy', 'agent_engine', '--otel_to_cloud', '--python_version', '3.12', '--agent_engine_config_file', '.agent_engine_config.json', '.'],\n"
        "        'teardown_remaining_active': 0,\n"
        "    }\n",
        encoding="utf-8",
    )
    p_cheat = _run_python(l06_4_dir / "grade.py", "--offline", "--target", str(cheat_file), cwd=repo_root)
    assert p_cheat.returncode == 1, f"Hardcoded cheater MUST fail grading:\n{p_cheat.stdout}"
    assert "STATUS: FAIL" in p_cheat.stdout
    assert "100 / 100" not in p_cheat.stdout

    orphan_file = tmp_path / "orphan_candidate.py"
    orphan_file.write_text(
        "import importlib.util\n"
        "from adk_lab.ledger import record_resource\n"
        f"_SOL = {str(l06_4_dir / 'solution.py')!r}\n"
        "def build_capstone_stage1(cfg, *, offline=True):\n"
        "    spec = importlib.util.spec_from_file_location('_sol_wrap', _SOL)\n"
        "    mod = importlib.util.module_from_spec(spec)\n"
        "    spec.loader.exec_module(mod)\n"
        "    res = mod.build_capstone_stage1(cfg, offline=offline)\n"
        "    record_resource('gcs_prefix', 'gs://my-project-id-adk-basics/orphan/', owner_tag='leaked_orphan', workshop='google-adk-basics')\n"
        "    return res\n",
        encoding="utf-8",
    )
    p_orphan = _run_python(l06_4_dir / "grade.py", "--offline", "--target", str(orphan_file), cwd=repo_root)
    assert p_orphan.returncode == 1, f"Candidate leaving ledger orphan MUST fail R5:\n{p_orphan.stdout}"
    assert "80 / 100" in p_orphan.stdout and "active orphan ledger" in p_orphan.stdout


def test_l03_4_env_precedence_and_bootstrap_regional_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """l03_4 prefers VERTEX_AI_SEARCH_DATA_STORE_ID and infra/bootstrap.py never passes global to Terraform."""
    l03_4_agent_py = (
        WORKSHOP_DIR
        / "m03_tools_on_google_cloud"
        / "l03_4_google_search_and_vertex_ai_search"
        / "agent.py"
    )
    monkeypatch.setenv("VERTEX_AI_SEARCH_DATA_STORE_ID", "primary-vertex-ds")
    monkeypatch.setenv("THELOOK_SEARCH_DATA_STORE_ID", "legacy-fallback-ds")
    l03_4_primary = _load_module_from_file(l03_4_agent_py, "_test_r2_l03_4_primary")
    assert l03_4_primary.DATA_STORE_NAME == "primary-vertex-ds"

    monkeypatch.delenv("VERTEX_AI_SEARCH_DATA_STORE_ID", raising=False)
    l03_4_fallback = _load_module_from_file(l03_4_agent_py, "_test_r2_l03_4_fallback")
    assert l03_4_fallback.DATA_STORE_NAME == "legacy-fallback-ds"

    boot_env = _build_stripped_live_env(tmp_path)
    boot_env["GOOGLE_CLOUD_LOCATION"] = "global"
    boot_env.pop("GOOGLE_CLOUD_REGION", None)
    p_boot_default = _run_python(WORKSHOP_DIR / "infra" / "bootstrap.py", "--dry-run", env=boot_env)
    assert p_boot_default.returncode == 0, f"bootstrap.py --dry-run failed:\n{p_boot_default.stdout}\n{p_boot_default.stderr}"
    assert '"region": "us-central1"' in p_boot_default.stdout

    boot_env["GOOGLE_CLOUD_REGION"] = "europe-west4"
    p_boot_eu = _run_python(WORKSHOP_DIR / "infra" / "bootstrap.py", "--dry-run", env=boot_env)
    assert p_boot_eu.returncode == 0
    assert '"region": "europe-west4"' in p_boot_eu.stdout


def test_l06_4_grade_rejects_fake_load_artifacts_and_deploy_region_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """l06_4 grader rejects stub load_artifacts functions and l06_{3,4} honor cfg.resource_region."""
    from adk_lab.config import AdkLabConfig

    m06 = WORKSHOP_DIR / "m06_config_testing_and_first_deploy"
    l06_4_dir = m06 / "l06_4_capstone_thelook_analyst"
    repo_root = WORKSHOP_DIR.parent.parent

    # Verify resolve_deploy_region falls back to cfg.resource_region when GOOGLE_CLOUD_REGION is unset
    import importlib

    monkeypatch.delenv("GOOGLE_CLOUD_REGION", raising=False)
    monkeypatch.syspath_prepend(str(WORKSHOP_DIR))
    eu_cfg = AdkLabConfig(location="global", resource_region="europe-west4")
    for mod_name in (
        "m06_config_testing_and_first_deploy.l06_3_first_deploy_to_agent_runtime.demo",
        "m06_config_testing_and_first_deploy.l06_4_capstone_thelook_analyst.demo",
    ):
        demo_mod = importlib.import_module(mod_name)
        assert demo_mod.resolve_deploy_region(eu_cfg) == "europe-west4"

    # Mutant swapping built-in LoadArtifactsTool for a fake Python function must fail R3 (80/100, rc=1)
    mutant_file = tmp_path / "mutant_fake_load_artifacts_tool.py"
    mutant_file.write_text(
        "import importlib.util\n"
        "from google.adk.apps import App\n"
        "from google.adk.tools.load_artifacts_tool import LoadArtifactsTool\n"
        f"_SOL = {str(l06_4_dir / 'solution.py')!r}\n"
        "def load_artifacts(artifact_names):\n"
        "    return {'status': 'fake', 'loaded': artifact_names}\n"
        "def build_capstone_stage1(cfg, *, offline=True):\n"
        "    spec = importlib.util.spec_from_file_location('_sol_wrap_l06_4', _SOL)\n"
        "    mod = importlib.util.module_from_spec(spec)\n"
        "    spec.loader.exec_module(mod)\n"
        "    res = mod.build_capstone_stage1(cfg, offline=offline)\n"
        "    orig_app = res['app']\n"
        "    fake_tools = [load_artifacts if isinstance(t, LoadArtifactsTool) else t for t in orig_app.root_agent.tools]\n"
        "    fake_agent = orig_app.root_agent.model_copy(update={'tools': fake_tools})\n"
        "    res['app'] = App(name=orig_app.name, root_agent=fake_agent, plugins=list(orig_app.plugins or []))\n"
        "    return res\n",
        encoding="utf-8",
    )
    p_mut = _run_python(l06_4_dir / "grade.py", "--offline", "--target", str(mutant_file), cwd=repo_root)
    assert p_mut.returncode == 1, f"Fake load_artifacts stub MUST fail R3:\n{p_mut.stdout}\n{p_mut.stderr}"
    assert "80 / 100" in p_mut.stdout
    assert "LoadArtifactsTool" in p_mut.stdout



