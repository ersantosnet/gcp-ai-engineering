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
"""Frozen opaque-box helper library shared across all 4 ADK E2E test tiers.

All workshop runtime checks (`adk_lab`, ADK 2.15 `NestedAgentLoader` / `AgentLoader`,
FastAPI `TestClient`, PyYAML) are delegated into the target workshop `.venv/bin/python`
subprocess so the host runner uses ONLY Python stdlib + `pytest` + `tests.conftest`.
"""

from __future__ import annotations

import ast
import atexit
import fnmatch
import functools
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import tokenize
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT: Path = Path(__file__).resolve().parent.parent.parent
GIT_BIN: str = shutil.which("git") or "/usr/bin/git"
TERRAFORM_BIN: str = shutil.which("terraform") or "terraform"

ADK_WORKSHOPS: tuple[str, ...] = (
    "google-adk-basics",
    "google-adk-intermediate",
    "google-adk-advanced",
    "google-adk-agentcli",
)

ALL_11_WORKSHOPS: tuple[str, ...] = (
    "agent-platform-mlops",
    "ai-native-harness-engineering",
    "apache-spark-ml",
    "bigquery-ai-ml-bigframes",
    "bigquery-graph",
    "machine-learning",
    "model-armor",
    "google-adk-basics",
    "google-adk-intermediate",
    "google-adk-advanced",
    "google-adk-agentcli",
)

SHARED_WORKSHOP_DIR: Path = REPO_ROOT / "workshops" / "google-adk-shared"

_TOOLS_VENV_PY = REPO_ROOT / "tools" / ".venv" / "bin" / "python"
TOOLS_PYTHON: Path = _TOOLS_VENV_PY if _TOOLS_VENV_PY.is_file() else Path(sys.executable)

EXPECTED_LESSON_COUNTS: dict[str, int] = {
    "google-adk-basics": 23,
    "google-adk-intermediate": 25,
    "google-adk-advanced": 26,
    "google-adk-agentcli": 16,
}

EXPECTED_STUB_COUNTS: dict[str, int] = {
    "google-adk-basics": 18,
    "google-adk-intermediate": 15,
    "google-adk-advanced": 23,
    "google-adk-agentcli": 9,
}

TARGET_LESSONS: dict[str, tuple[str, ...]] = {
    "google-adk-basics": (
        "m01_agent_foundations/l01_1_hello_agent_on_vertex_ai",
        "m01_agent_foundations/l01_2_runner_sessions_and_events",
        "m01_agent_foundations/l01_3_generation_config_and_labels",
        "m01_agent_foundations/l01_4_app_and_adk_cli",
        "m02_structured_contracts/l02_1_output_schema_and_output_key",
        "m02_structured_contracts/l02_2_input_schema_validation",
        "m03_tools_on_google_cloud/l03_1_function_tools_over_bigquery",
        "m03_tools_on_google_cloud/l03_2_bigquery_toolset",
        "m03_tools_on_google_cloud/l03_3_agents_as_tools",
        "m03_tools_on_google_cloud/l03_4_google_search_and_vertex_ai_search",
        "m03_tools_on_google_cloud/l03_5_code_execution",
        "m04_state_sessions_artifacts/l04_1_session_state_and_templating",
        "m04_state_sessions_artifacts/l04_2_dynamic_instructions",
        "m04_state_sessions_artifacts/l04_3_persistent_sessions",
        "m04_state_sessions_artifacts/l04_4_artifacts_on_cloud_storage",
        "m05_model_context_protocol/l05_1_local_mcp_stdio",
        "m05_model_context_protocol/l05_2_remote_mcp_on_cloud_run",
        "m05_model_context_protocol/l05_3_google_cloud_managed_mcp",
        "m05_model_context_protocol/l05_4_mcp_toolbox_for_databases",
        "m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents",
        "m06_config_testing_and_first_deploy/l06_2_testing_agents",
        "m06_config_testing_and_first_deploy/l06_3_first_deploy_to_agent_runtime",
        "m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst",
    ),
    "google-adk-intermediate": (
        "m01_workflow_graphs/l01_1_sequential_workflow",
        "m01_workflow_graphs/l01_2_data_passing_and_state",
        "m01_workflow_graphs/l01_3_parallel_fan_out_and_join",
        "m01_workflow_graphs/l01_4_conditional_routing",
        "m01_workflow_graphs/l01_5_loops_and_self_correction",
        "m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers",
        "m02_dynamic_and_resilient_graphs/l02_2_retries_timeouts_and_errors",
        "m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input",
        "m02_dynamic_and_resilient_graphs/l02_4_testing_workflows",
        "m03_multi_agent_delegation/l03_1_llm_routing_with_transfer",
        "m03_multi_agent_delegation/l03_2_task_mode_delegation",
        "m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix",
        "m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks",
        "m04_callbacks_and_guardrails/l04_2_tool_guardrails",
        "m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache",
        "m04_callbacks_and_guardrails/l04_4_event_actions_and_state_deltas",
        "m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog",
        "m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume",
        "m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs",
        "m05_hitl_and_async_tools/l05_3_parallel_tool_calling",
        "m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc",
        "m06_capstone/l06_1_daily_kpi_workflow",
        "m90_appendix_legacy_agent_migration/l90_1_sequential_agent",
        "m90_appendix_legacy_agent_migration/l90_2_parallel_agent",
        "m90_appendix_legacy_agent_migration/l90_3_loop_agent",
    ),
    "google-adk-advanced": (
        "m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade",
        "m01_advanced_agents_and_durable_orchestration/l01_2_durable_resumable_graphs",
        "m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals",
        "m02_protocols_openapi_mcp_a2a/l02_1_openapi_toolset_for_cloud_run_apis",
        "m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server",
        "m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run",
        "m02_protocols_openapi_mcp_a2a/l02_4_a2a_client_via_agent_registry",
        "m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction",
        "m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics",
        "m03_context_engineering_and_extensibility/l03_3_agent_skills_and_skill_registry",
        "m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution",
        "m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing",
        "m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions",
        "m04_state_memory_and_knowledge/l04_2_memory_bank",
        "m04_state_memory_and_knowledge/l04_3_rag_engine_grounding",
        "m04_state_memory_and_knowledge/l04_4_conversational_analytics_data_agents",
        "m04_state_memory_and_knowledge/l04_5_spanner_operational_data_and_vector_search",
        "m05_governance_and_security/l05_1_agent_identity_and_least_privilege",
        "m05_governance_and_security/l05_2_agent_registry_and_bindings",
        "m05_governance_and_security/l05_3_agent_gateway_ingress_and_egress",
        "m05_governance_and_security/l05_4_model_armor_defense_in_depth",
        "m06_multimodal_and_event_driven_agents/l06_1_live_voice_agent",
        "m06_multimodal_and_event_driven_agents/l06_2_generative_ui",
        "m06_multimodal_and_event_driven_agents/l06_3_ambient_agents_pubsub_eventarc",
        "m07_quality_and_capstone/l07_1_agent_evaluation_with_adk",
        "m07_quality_and_capstone/l07_2_capstone_governed_data_agent",
    ),
    "google-adk-agentcli": (
        "m01_spec_driven_scaffolding/l01_1_skills_and_environment",
        "m01_spec_driven_scaffolding/l01_2_spec_and_scaffold_prototype",
        "m01_spec_driven_scaffolding/l01_3_development_inner_loop",
        "m02_quality_flywheel/l02_1_eval_datasets_and_metrics",
        "m02_quality_flywheel/l02_2_eval_compare_and_synthesize",
        "m02_quality_flywheel/l02_3_optimize_with_gepa",
        "m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform",
        "m03_production_infrastructure/l03_2_cicd_with_workload_identity_federation",
        "m04_deployment_targets/l04_1_deploy_to_agent_runtime",
        "m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers",
        "m04_deployment_targets/l04_3_deploy_to_gke",
        "m05_publish_observe_operate/l05_1_publish_to_gemini_enterprise_and_registry",
        "m05_publish_observe_operate/l05_2_observability_trace_and_bigquery_analytics",
        "m05_publish_observe_operate/l05_3_online_evaluation_and_quality_alerts",
        "m05_publish_observe_operate/l05_4_finops_and_teardown",
        "m05_publish_observe_operate/l05_5_capstone_production_ops_console",
    ),
}

LEGACY_STUB_FOLDERS: dict[str, tuple[str, ...]] = {
    "google-adk-basics": (
        "artifacts_00_session_artifacts",
        "config_00_generation_params",
        "config_01_declarative_yaml",
        "instruction_00_dynamic_callable",
        "mcp_server_00_custom",
        "mcp_server_01_remote_sse",
        "mcp_server_02_remote_streamablehttp",
        "schema_00_output",
        "schema_01_input",
        "schema_02_input_output",
        "sessions_00_database",
        "simple_agent_00",
        "simple_agent_01_noweb",
        "state_00_session_state",
        "tools_00_functiontool",
        "tools_01_agenttool",
        "tools_02_builtin_search",
        "tools_03_code_execution",
    ),
    "google-adk-intermediate": (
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
    ),
    "google-adk-advanced": (
        "a2a_00_server",
        "a2a_01_client",
        "a2ui_00_generative_ui",
        "agent_platform_00_gemini_enterprise",
        "ambient_00_event_triggers",
        "context_00_caching_and_compaction",
        "custom_agent_00_base_agent",
        "deploy_00_fastapi_server",
        "evaluation_00_agent_evaluator",
        "governance_00_gateway_and_policies",
        "hitl_01_payload_confirmation",
        "live_00_audio_voice_streaming",
        "mcp_00_client_toolset",
        "mcp_01_server",
        "memory_00_long_term_memory",
        "openapi_00_rest_toolset",
        "plugins_00_global_plugins",
        "sandbox_00_agent_sandbox",
        "security_00_model_armor",
        "sessions_00_database_persistence",
        "skills_00_skill_toolset",
        "task_mode_00_delegation",
        "workflow_01_complex_graph_suspension",
    ),
    "google-adk-agentcli": (
        "modules/module_00_skills_onboarding",
        "modules/module_01_scaffold_prototype",
        "modules/module_02_dev_inner_loop",
        "modules/module_03_eval_quality_flywheel",
        "modules/module_04_scaffold_enhance",
        "modules/module_05_deploy_agent_runtime",
        "modules/module_05_deploy_cloud_run",
        "modules/module_06_publish_enterprise",
        "modules/module_07_observability_telemetry",
    ),
}

EXPECTED_HUB_COUNTS: dict[str, dict[str, int]] = {
    "google-adk-basics": {
        "lectures": 6,
        "architectures": 7,
        "cheatsheets": 6,
        "slides": 3,
        "modules": 6,
    },
    "google-adk-intermediate": {
        "lectures": 6,
        "architectures": 7,
        "cheatsheets": 6,
        "slides": 3,
        "modules": 7,
    },
    "google-adk-advanced": {
        "lectures": 7,
        "architectures": 8,
        "cheatsheets": 7,
        "slides": 3,
        "modules": 7,
    },
    "google-adk-agentcli": {
        "lectures": 5,
        "architectures": 6,
        "cheatsheets": 5,
        "slides": 3,
        "modules": 5,
    },
}

CAPSTONE_LESSONS: dict[str, str] = {
    "google-adk-basics": "m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst",
    "google-adk-intermediate": "m06_capstone/l06_1_daily_kpi_workflow",
    "google-adk-advanced": "m07_quality_and_capstone/l07_2_capstone_governed_data_agent",
    "google-adk-agentcli": "m05_publish_observe_operate/l05_5_capstone_production_ops_console",
}

DEPR_APPENDIX_LESSONS: tuple[str, ...] = (
    "l90_1_sequential_agent",
    "l90_2_parallel_agent",
    "l90_3_loop_agent",
)

PREVIEW_LESSONS: dict[str, tuple[str, ...]] = {
    "google-adk-advanced": (
        "m03_context_engineering_and_extensibility/l03_3_agent_skills_and_skill_registry",
        "m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution",
        "m05_governance_and_security/l05_3_agent_gateway_ingress_and_egress",
    ),
    "google-adk-agentcli": (
        "m04_deployment_targets/l04_3_deploy_to_gke",
    ),
}

LIVE_SMOKE_FORBIDDEN_LESSONS: dict[str, tuple[str, ...]] = {
    "google-adk-advanced": (
        "l04_5_spanner_operational_data_and_vector_search",
    ),
    "google-adk-agentcli": (
        "l04_3_deploy_to_gke",
        "l05_1_publish_to_gemini_enterprise_and_registry",
    ),
}

ERI_COPYRIGHT_SUBSTRING: str = (
    "Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)"
)

MODULE_DIR_RE: re.Pattern[str] = re.compile(r"^m\d{2}_[a-z0-9_]+$")
LESSON_DIR_RE: re.Pattern[str] = re.compile(r"^l\d{2}_\d+_[a-z0-9_]+$")
COPY_ENV_RE: re.Pattern[str] = re.compile(
    r"""^[ \t]*(?:ONBUILD[ \t]+)?(?:COPY|ADD)\b[^\r\n]*[ \t"'/]\.env(?:[ \t\r]|$|["'/*?\[]|\.(?!example(?:[ \t\r]|$|["'])))""",
    re.IGNORECASE | re.MULTILINE,
)


def catalog_count_pattern(expected_count: int) -> re.Pattern[str]:
    """Return a compiled regex matching a standalone catalog count token.

    Rejects adjacent word characters (letters, digits, underscores), dots, and
    hyphens so version strings (``v1.16``, ``2.16``, ``16.0``), larger integers
    (``2016``, ``116``, ``160``), identifiers (``l16_1``, ``16px``), and
    hyphenated dates/slugs (``16-04``, ``16-agents-and-tool-use``) never
    false-match, while matching ``| 16 |``, ``16 lessons``, ``**16**``,
    `` `16` ``, and ``(16)``.
    """
    return re.compile(rf"(?<![\w.\-]){int(expected_count)}(?![\w.\-])")


# Dynamic concatenation prevents verbatim banned needles from appearing in tests/adk_e2e/.
BANNED_NEEDLES: dict[str, str] = {
    "personal_prj": "-".join(("erisantos", "prj", "dev")),
    "prj_dev": "-".join(("prj", "dev")),
    "argolis_prj": "-".join(("eri", "bq", "work")),
    "proj_num": "".join(("9466", "5458", "7252")),
    "corp_host": ".".join(("internal", "enterprise", "corp")),
    "corp_email": "@" + "google" + ".com",
    "retired_slug_25": "-".join(("gemini", "2.5", "flash")),
    "retired_display_25": " ".join(("Gemini", "2.5", "Flash")),
    "retired_display_20": " ".join(("Gemini", "2.0", "Flash")),
    "retired_display_15": " ".join(("Gemini", "1.5", "Pro")),
    "google_llc": " ".join(("Google", "LLC")),
    "workstation_abs": "/" + "usr/" + "local/" + "google/",
}

_EXCLUDED_DIR_NAMES: frozenset[str] = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        ".adk",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".terraform",
        "node_modules",
    }
)
_CONCURRENT_ISOLATED_PREFIX: str = "ai-apps/" + "stride/"

_FENCED_CODE_RE = re.compile(
    r"(?m)^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?^[ \t]*\1[ \t]*$",
    re.DOTALL,
)
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_HTML_HREF_RE = re.compile(r'<a\b[^>]*?\bhref=["\']([^"\']+)["\']', re.IGNORECASE)
_HTML_SRC_RE = re.compile(r'<img\b[^>]*?\bsrc=["\']([^"\']+)["\']', re.IGNORECASE)
_ADK_HTTP_URL_RE = re.compile(r"https?://[^\s\)\]'\"<>`,;|]+")

ADK_BUILTIN_FASTAPI_ROUTES: frozenset[str] = frozenset(
    {
        "/",
        "/openapi.json",
        "/docs",
        "/docs/oauth2-redirect",
        "/redoc",
        "/health",
        "/list-apps",
        "/version",
        "/config/telemetry",
        "/dev-ui",
        "/dev-ui/config",
        "/dev-ui/assets/config/runtime-config.json",
    }
)

ADK_BUILTIN_FASTAPI_POST_ROUTES: frozenset[str] = frozenset(
    {
        "/run",
        "/run_sse",
        "/agent-identity/finalize",
        "/config/telemetry",
    }
)

_CRED_ENV_KEYS: tuple[str, ...] = (
    "GOOGLE_CLOUD_PROJECT",
    "GCLOUD_PROJECT",
    "GCP_PROJECT",
    "PROJECT_ID",
    "GCP_PROJECT_ID",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "GOOGLE_API_KEY",
    "GEMINI_API_KEY",
    "ADK_OFFLINE",
    "CLOUDSDK_CORE_PROJECT",
    "CLOUDSDK_AUTH_ACCESS_TOKEN",
    "DOTENV_PATH",
)

_TEMP_NOCREDS_DIRS: list[Path] = []


def _cleanup_temp_nocreds() -> None:
    for d in _TEMP_NOCREDS_DIRS:
        shutil.rmtree(d, ignore_errors=True)
    _TEMP_NOCREDS_DIRS.clear()


atexit.register(_cleanup_temp_nocreds)


def _alloc_nocreds_home(tmp_home: Path | None = None) -> Path:
    if tmp_home is None:
        home_dir = Path(tempfile.mkdtemp(prefix="adk_e2e_nocreds_"))
        _TEMP_NOCREDS_DIRS.append(home_dir)
    else:
        home_dir = tmp_home
        home_dir.mkdir(parents=True, exist_ok=True)
    return home_dir


def _points_inside_host_home(val: str | None, host_home: str) -> bool:
    if not val:
        return True
    if not host_home:
        return False
    norm_host = os.path.normpath(host_home)
    norm_val = os.path.normpath(val)
    if norm_host == "/":
        return norm_val.startswith("/")
    return norm_val == norm_host or norm_val.startswith(norm_host + "/")


@dataclass(frozen=True)
class CommandResult:
    """Captured result from an opaque-box subprocess invocation."""

    returncode: int
    stdout: str
    stderr: str
    elapsed_sec: float
    cmd: tuple[str, ...]

    @property
    def combined_output(self) -> str:
        """Return concatenated stdout and stderr for assertion inspection."""
        if self.stdout and self.stderr:
            return f"{self.stdout}\n{self.stderr}"
        return self.stdout or self.stderr


def workshop_dir(slug: str) -> Path:
    """Return absolute path to `workshops/<slug>`."""
    return REPO_ROOT / "workshops" / slug


def workshop_python(slug: str) -> Path:
    """Return `workshops/<slug>/.venv/bin/python`; fail explicitly if absent."""
    py_path = workshop_dir(slug) / ".venv" / "bin" / "python"
    if not py_path.is_file():
        pytest.fail(
            f"Workshop virtualenv interpreter missing for '{slug}': {py_path}. "
            f"Ensure `uv sync --directory workshops/{slug}` has been completed."
        )
    return py_path


def clean_env(
    extra: dict[str, str] | None = None,
    strip_gcp_creds: bool = False,
    tmp_home: Path | None = None,
) -> dict[str, str]:
    """Build deterministic subprocess env with BLAS caps and optional credential stripping."""
    env = os.environ.copy()
    env.update(
        {
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "VECLIB_MAXIMUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
            "LOKY_MAX_CPU_COUNT": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "MPLBACKEND": "Agg",
        }
    )
    if strip_gcp_creds:
        for key in _CRED_ENV_KEYS:
            env.pop(key, None)
        home_dir = _alloc_nocreds_home(tmp_home)
        env["HOME"] = str(home_dir)
        env["CLOUDSDK_CONFIG"] = str(home_dir / "gcloud")
        env["XDG_CONFIG_HOME"] = str(home_dir / "xdg")
        env["NO_GCE_CHECK"] = "true"
        env["GCE_METADATA_HOST"] = "127.0.0.1:1"
    if extra:
        env.update(extra)
    return env


def _normalize_env(
    env: dict[str, str] | None,
    *,
    strip_gcp_creds: bool = False,
) -> dict[str, str]:
    """Accept either a partial override dict or a full environment mapping."""
    if env is None:
        return clean_env(strip_gcp_creds=strip_gcp_creds)
    if "PATH" in env:
        merged = env.copy()
        merged["PYTHONDONTWRITEBYTECODE"] = "1"
        if strip_gcp_creds:
            for key in _CRED_ENV_KEYS:
                merged.pop(key, None)
            merged["NO_GCE_CHECK"] = "true"
            merged["GCE_METADATA_HOST"] = "127.0.0.1:1"
            host_home = os.environ.get("HOME", "")
            cur_home = merged.get("HOME", "")
            if not cur_home or (
                host_home and os.path.normpath(cur_home) == os.path.normpath(host_home)
            ):
                home_dir = _alloc_nocreds_home()
                merged["HOME"] = str(home_dir)
                merged["CLOUDSDK_CONFIG"] = str(home_dir / "gcloud")
                merged["XDG_CONFIG_HOME"] = str(home_dir / "xdg")
            else:
                isolated_home = Path(cur_home)
                if _points_inside_host_home(merged.get("CLOUDSDK_CONFIG"), host_home):
                    merged["CLOUDSDK_CONFIG"] = str(isolated_home / "gcloud")
                if _points_inside_host_home(merged.get("XDG_CONFIG_HOME"), host_home):
                    merged["XDG_CONFIG_HOME"] = str(isolated_home / "xdg")
        return merged
    return clean_env(extra=env, strip_gcp_creds=strip_gcp_creds)


def run_cmd(
    cmd: Sequence[str],
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 120,
    *,
    input_text: str | None = None,
) -> CommandResult:
    """Execute a subprocess command capturing UTF-8 stdout/stderr and wall-clock time."""
    cmd_tuple = tuple(str(part) for part in cmd)
    run_env = _normalize_env(env)
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd_tuple,
            cwd=str(cwd or REPO_ROOT),
            env=run_env,
            input=input_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return CommandResult(
            returncode=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            elapsed_sec=round(time.monotonic() - t0, 3),
            cmd=cmd_tuple,
        )
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return CommandResult(
            returncode=-1,
            stdout=out,
            stderr=f"{err}\nTimed out after {timeout}s".strip(),
            elapsed_sec=round(time.monotonic() - t0, 3),
            cmd=cmd_tuple,
        )


def run_in_workshop_venv(
    slug: str,
    args: Sequence[str],
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    strip_gcp_creds: bool = False,
    timeout: int = 120,
) -> CommandResult:
    """Run `[workshop_python(slug), *args]` inside `slug`'s virtualenv."""
    py_bin = workshop_python(slug)
    run_env = _normalize_env(env, strip_gcp_creds=strip_gcp_creds)
    return run_cmd(
        [str(py_bin), *(str(a) for a in args)],
        cwd=cwd or workshop_dir(slug),
        env=run_env,
        timeout=timeout,
    )


def run_python_snippet(
    slug: str,
    code: str,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    strip_gcp_creds: bool = False,
    timeout: int = 60,
) -> CommandResult:
    """Execute inline Python snippet inside `slug`'s virtualenv via `-c`."""
    return run_in_workshop_venv(
        slug,
        ["-c", textwrap.dedent(code)],
        cwd=cwd or workshop_dir(slug),
        env=env,
        strip_gcp_creds=strip_gcp_creds,
        timeout=timeout,
    )


def run_verify_workshop(
    target: str,
    *extra_args: str,
    env: dict[str, str] | None = None,
    timeout: int = 300,
) -> CommandResult:
    """Execute `tools/verify_workshop.py <target> [*extra_args]` via `TOOLS_PYTHON`."""
    return run_cmd(
        [str(TOOLS_PYTHON), str(REPO_ROOT / "tools" / "verify_workshop.py"), target, *extra_args],
        cwd=REPO_ROOT,
        env=env,
        timeout=timeout,
    )


def run_workshop_scripts_cli(
    workshop: str,
    *extra_args: str,
    json_report: Path | None = None,
    timeout: int = 300,
) -> CommandResult:
    """Execute `tools/run_workshop_scripts.py --workshop <workshop>` with optional JSON output."""
    cmd: list[str] = [
        str(TOOLS_PYTHON),
        str(REPO_ROOT / "tools" / "run_workshop_scripts.py"),
        "--workshop",
        workshop,
        *extra_args,
    ]
    if json_report is not None:
        cmd.extend(["--json-report", str(json_report)])
    return run_cmd(cmd, cwd=REPO_ROOT, timeout=timeout)


@functools.lru_cache(maxsize=16)
def cached_workshop_script_report(workshop: str) -> dict[str, Any]:
    """Execute `run_workshop_scripts.py` once per session for `workshop` and return parsed JSON."""
    with tempfile.NamedTemporaryFile(
        prefix=f"adk_e2e_report_{workshop}_",
        suffix=".json",
        delete=False,
    ) as tmp_f:
        report_path = Path(tmp_f.name)
    try:
        res = run_workshop_scripts_cli(
            workshop,
            "--workers",
            "4",
            json_report=report_path,
            timeout=600,
        )
        if not report_path.is_file() or report_path.stat().st_size == 0:
            pytest.fail(
                f"run_workshop_scripts.py did not emit JSON report for '{workshop}' "
                f"(rc={res.returncode}):\n{res.combined_output}"
            )
        data = json.loads(report_path.read_text(encoding="utf-8"))
        if isinstance(data, list) and data:
            return dict(data[0])
        if not isinstance(data, dict):
            pytest.fail(f"Unexpected report structure for '{workshop}': {type(data).__name__}")
        return data
    finally:
        report_path.unlink(missing_ok=True)


def git_ls_files(pathspec: str = "") -> list[Path]:
    """List git-tracked and non-ignored files under `pathspec`, excluding isolated concurrent tracks."""
    cmd = [GIT_BIN, "ls-files", "--cached", "--others", "--exclude-standard", "-z"]
    if pathspec:
        cmd.extend(["--", pathspec])
    proc = subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        capture_output=True,
        check=True,
    )
    entries = proc.stdout.decode("utf-8", errors="replace").split("\0")
    result: list[Path] = []
    for rel in entries:
        if not rel or rel.startswith(_CONCURRENT_ISOLATED_PREFIX):
            continue
        full = REPO_ROOT / rel
        if full.is_file():
            result.append(full)
    result.sort()
    return result


def _is_excluded_path(path: Path) -> bool:
    return any(part in _EXCLUDED_DIR_NAMES for part in path.parts)


def iter_adk_py_files(slug: str) -> list[Path]:
    """Return sorted non-ignored `.py` files under `workshops/<slug>/`."""
    return [
        p
        for p in git_ls_files(f"workshops/{slug}")
        if p.suffix == ".py" and not _is_excluded_path(p)
    ]


def iter_adk_md_files(slug: str) -> list[Path]:
    """Return sorted non-ignored `.md` files under `workshops/<slug>/`."""
    return [
        p
        for p in git_ls_files(f"workshops/{slug}")
        if p.suffix == ".md" and not _is_excluded_path(p)
    ]


def parse_yaml_via_venv(path: Path, slug: str = "google-adk-shared") -> Any:
    """Parse YAML via `yaml.safe_load` in a workshop virtualenv and return JSON-decoded object."""
    target_slug = slug
    if not (workshop_dir(target_slug) / ".venv" / "bin" / "python").is_file():
        for fallback in ADK_WORKSHOPS:
            if (workshop_dir(fallback) / ".venv" / "bin" / "python").is_file():
                target_slug = fallback
                break
    snippet = f"""
    import json
    from pathlib import Path
    import yaml

    data = yaml.safe_load(Path({str(path)!r}).read_text(encoding="utf-8"))
    print(json.dumps(data, default=str))
    """
    res = run_python_snippet(target_slug, snippet, timeout=30)
    assert res.returncode == 0, f"YAML parse failed for {path}:\n{res.combined_output}"
    return json.loads(res.stdout)


def parse_env_example(path: Path) -> dict[str, str]:
    """Parse `KEY=VALUE` entries from a `.env.example` file ignoring comments and blank lines."""
    entries: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, raw_val = line.split("=", 1)
        key = key.strip()
        val = raw_val.strip()
        if val and val[0] in ("'", '"') and len(val) >= 2:
            quote = val[0]
            end_idx = val.find(quote, 1)
            if end_idx != -1:
                val = val[1:end_idx]
        else:
            val = val.split(" #", 1)[0].strip()
        if key:
            entries[key] = val
    return entries


def extract_markdown_links(md_path: Path) -> list[str]:
    """Strip fenced code blocks and inline code spans, returning Markdown/HTML link targets."""
    raw = md_path.read_text(encoding="utf-8")
    cleaned = _INLINE_CODE_RE.sub("", _FENCED_CODE_RE.sub("", raw))
    spans: list[tuple[int, str]] = []
    for regex in (_MD_LINK_RE, _HTML_HREF_RE, _HTML_SRC_RE):
        for match in regex.finditer(cleaned):
            spans.append((match.start(), match.group(1).strip().strip("<>")))
    spans.sort(key=lambda item: item[0])
    return [target for _, target in spans if target]


def count_logical_lines(py_path: Path) -> int:
    """Count non-blank, non-comment, non-docstring logical lines in a Python source file."""
    source = py_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(py_path))
    doc_lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (
                node.body
                and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)
            ):
                doc_node = node.body[0]
                end_lineno = getattr(doc_node, "end_lineno", doc_node.lineno)
                doc_lines.update(range(doc_node.lineno, end_lineno + 1))

    count = 0
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.NEWLINE and tok.start[0] not in doc_lines:
            count += 1
    return count


def probe_agent_loader(
    slug: str,
    lesson_rel_paths: Sequence[str],
    mode: str = "nested",
    timeout: int = 120,
) -> dict[str, Any]:
    """Invoke ADK's `NestedAgentLoader` or flat `AgentLoader` inside `slug`'s `.venv`."""
    wdir = workshop_dir(slug)
    rel_list = list(lesson_rel_paths)
    snippet = f"""
    import json
    import sys
    from pathlib import Path

    from google.adk.cli.utils.agent_loader import AgentLoader
    try:
        from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
    except ImportError:
        from google.adk.cli.utils.agent_loader import NestedAgentLoader  # type: ignore[attr-defined]

    wdir = Path({str(wdir)!r})
    rel_paths = {rel_list!r}
    mode = {mode!r}
    results = {{}}

    def _extract_name(obj):
        name = getattr(obj, "name", None)
        if name:
            return str(name)
        root = getattr(obj, "root_agent", None)
        if root is not None and getattr(root, "name", None):
            return str(root.name)
        return type(obj).__name__

    def _norm_agent_name(raw_name):
        return str(raw_name).strip().strip("/\\\\").replace("\\\\", ".").replace("/", ".")

    nested_loader = NestedAgentLoader(str(wdir)) if mode == "nested" else None
    listed_norm = (
        {{_norm_agent_name(n) for n in nested_loader.list_agents()}}
        if nested_loader is not None
        else set()
    )

    for rel in rel_paths:
        rel_clean = str(rel).strip().strip("/\\\\")
        dotted = _norm_agent_name(rel_clean)
        target = wdir / rel_clean
        try:
            if mode == "nested":
                if not target.is_dir():
                    raise FileNotFoundError(f"Lesson directory does not exist: {{target}}")
                has_direct_agent = (
                    (target / "agent.py").is_file() or (target / "root_agent.yaml").is_file()
                )
                if has_direct_agent:
                    if dotted not in listed_norm:
                        raise RuntimeError(
                            f"NestedAgentLoader.list_agents() did not discover '{{dotted}}' "
                            f"(listed={{sorted(listed_norm)[:10]}})"
                        )
                    agent = nested_loader.load_agent(dotted)
                    results[rel] = {{"ok": True, "name": _extract_name(agent), "error": None}}
                else:
                    sub_loader = NestedAgentLoader(str(target))
                    discovered = [_norm_agent_name(n) for n in sub_loader.list_agents()]
                    if discovered:
                        loaded_names = []
                        for agent_name in discovered:
                            saved_path = list(sys.path)
                            top_pkg = agent_name.split(".", 1)[0]
                            pre_mods = set(sys.modules)
                            try:
                                if str(target) not in sys.path:
                                    sys.path.insert(0, str(target))
                                if hasattr(sub_loader, "remove_agent_from_cache"):
                                    sub_loader.remove_agent_from_cache(agent_name)
                                loaded = sub_loader.load_agent(agent_name)
                                loaded_names.append(_extract_name(loaded))
                            finally:
                                if hasattr(sub_loader, "remove_agent_from_cache"):
                                    sub_loader.remove_agent_from_cache(agent_name)
                                for mod_k in list(sys.modules):
                                    if mod_k not in pre_mods and (
                                        mod_k == top_pkg or mod_k.startswith(top_pkg + ".")
                                    ):
                                        sys.modules.pop(mod_k, None)
                                sys.path[:] = saved_path
                        results[rel] = {{"ok": True, "name": ",".join(loaded_names), "error": None}}
                    elif (target / "__init__.py").is_file():
                        agent = nested_loader.load_agent(dotted)
                        results[rel] = {{"ok": True, "name": _extract_name(agent), "error": None}}
                    else:
                        raise RuntimeError(f"No agents discovered under {{rel}}")
            elif mode == "flat":
                if not target.is_dir():
                    raise FileNotFoundError(f"Lesson directory does not exist: {{target}}")
                flat_loader = AgentLoader(str(target.parent))
                agent = flat_loader.load_agent(target.name)
                results[rel] = {{"ok": True, "name": _extract_name(agent), "error": None}}
            else:
                raise ValueError(f"Unsupported mode: {{mode}}")
        except Exception as exc:
            results[rel] = {{"ok": False, "name": None, "error": f"{{type(exc).__name__}}: {{exc}}"}}

    print("___ADK_LOADER_JSON___")
    print(json.dumps(results))
    """
    res = run_python_snippet(
        slug,
        snippet,
        cwd=wdir,
        env={"ADK_OFFLINE": "1"},
        timeout=timeout,
    )
    assert res.returncode == 0, (
        f"AgentLoader subprocess failed for '{slug}' (mode={mode}, rc={res.returncode}):\n"
        f"{res.combined_output}"
    )
    marker = "___ADK_LOADER_JSON___"
    assert marker in res.stdout, f"Missing JSON output marker from AgentLoader probe:\n{res.combined_output}"
    payload = res.stdout.split(marker, 1)[1].strip()
    return json.loads(payload)


def probe_fastapi_app(
    slug: str,
    app_dir_rel: str,
    requests: Sequence[tuple[str, str, dict[str, Any] | list[Any] | str | None]],
    timeout: int = 60,
) -> list[dict[str, Any]]:
    """Load a workshop FastAPI app inside `slug`'s `.venv` and run `TestClient` requests."""
    wdir = workshop_dir(slug)
    app_dir = wdir / app_dir_rel
    req_list = [(str(m), str(p), b) for m, p, b in requests]
    snippet = f"""
    import importlib
    import importlib.util
    import json
    import sys
    from pathlib import Path
    from starlette.testclient import TestClient

    wdir = Path({str(wdir)!r})
    app_dir = Path({str(app_dir)!r})
    requests_spec = {req_list!r}

    if not app_dir.is_dir():
        raise FileNotFoundError(f"App directory does not exist: {{app_dir}}")

    for p in (str(wdir), str(app_dir)):
        if p not in sys.path:
            sys.path.insert(0, p)

    def _find_fastapi_app():
        candidates = [
            (app_dir.name + ".app", app_dir / "app.py"),
            (app_dir.name + ".main", app_dir / "main.py"),
            (app_dir.name + ".server", app_dir / "server.py"),
            (app_dir.name, app_dir / "__init__.py"),
        ]
        last_err = None
        for mod_name, file_path in candidates:
            if not file_path.is_file():
                continue
            try:
                if (app_dir / "__init__.py").is_file():
                    mod = importlib.import_module(mod_name)
                else:
                    spec = importlib.util.spec_from_file_location(mod_name.replace(".", "_"), file_path)
                    mod = importlib.util.module_from_spec(spec)
                    assert spec.loader is not None
                    spec.loader.exec_module(mod)
                for attr in ("app", "fastapi_app"):
                    obj = getattr(mod, attr, None)
                    if obj is not None and hasattr(obj, "routes"):
                        return obj
                for factory in ("create_app", "build_app", "get_app"):
                    fn = getattr(mod, factory, None)
                    if callable(fn):
                        obj = fn()
                        if obj is not None and hasattr(obj, "routes"):
                            return obj
            except Exception as exc:
                last_err = exc
        raise RuntimeError(f"Could not load FastAPI app from {{app_dir}} (last_err={{last_err!r}})")

    app = _find_fastapi_app()
    outputs = []
    with TestClient(app, raise_server_exceptions=False) as client:
        for method, path, body in requests_spec:
            kwargs = {{}}
            if body is not None:
                if isinstance(body, str):
                    kwargs["content"] = body
                    kwargs["headers"] = {{"content-type": "application/json"}}
                else:
                    kwargs["json"] = body
            resp = client.request(method, path, **kwargs)
            parsed_json = None
            try:
                parsed_json = resp.json()
            except Exception:
                parsed_json = None
            outputs.append(
                {{
                    "method": method,
                    "path": path,
                    "status": resp.status_code,
                    "content_type": resp.headers.get("content-type", ""),
                    "text": resp.text,
                    "json": parsed_json,
                }}
            )

    print("___ADK_FASTAPI_JSON___")
    print(json.dumps(outputs))
    """
    res = run_python_snippet(
        slug,
        snippet,
        cwd=wdir,
        env={"ADK_OFFLINE": "1"},
        timeout=timeout,
    )
    assert res.returncode == 0, (
        f"FastAPI probe failed for '{slug}/{app_dir_rel}' (rc={res.returncode}):\n"
        f"{res.combined_output}"
    )
    marker = "___ADK_FASTAPI_JSON___"
    assert marker in res.stdout, f"Missing JSON output marker from FastAPI probe:\n{res.combined_output}"
    payload = res.stdout.split(marker, 1)[1].strip()
    return json.loads(payload)


def terraform_validate(infra_dir: Path, timeout: int = 120) -> CommandResult:
    """Execute read-only `terraform -chdir=<infra_dir> validate -no-color`."""
    return run_cmd(
        [TERRAFORM_BIN, f"-chdir={infra_dir}", "validate", "-no-color"],
        cwd=REPO_ROOT,
        timeout=timeout,
    )


def find_non_venv_files(root: Path, pattern: str = "*") -> list[Path]:
    """Walk `root` matching `fnmatch` `pattern` while pruning `_EXCLUDED_DIR_NAMES` in-place."""
    if not root.is_dir():
        return []
    matches: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in _EXCLUDED_DIR_NAMES)
        base = Path(dirpath)
        for fname in sorted(filenames):
            if fnmatch.fnmatch(fname, pattern):
                fpath = base / fname
                if fpath.is_file():
                    matches.append(fpath)
    matches.sort()
    return matches


def iter_workshop_notebooks(wdir: Path) -> list[Path]:
    """Return all `.ipynb` files under `wdir`, excluding `.venv`, `.git`, `.terraform`, and caches."""
    return find_non_venv_files(wdir, "*.ipynb")


def load_adk_manifest_urls(manifest_path: Path) -> list[str]:
    """Read curated URLs from `data/adk_docs_urls.json` (`payload['urls']` only; never walks `seed_url`)."""
    assert manifest_path.is_file(), f"Missing doc URL manifest: {manifest_path}"
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    if isinstance(payload, dict) and isinstance(payload.get("urls"), list):
        raw_urls = payload["urls"]
    elif isinstance(payload, list):
        raw_urls = payload
    else:
        pytest.fail(f"Manifest {manifest_path} must contain a non-empty 'urls' list")
    return list(dict.fromkeys(str(u).strip() for u in raw_urls if str(u).strip()))


def collect_markdown_urls(md_files: Sequence[Path]) -> tuple[set[str], set[str]]:
    """Return `(exact_urls, no_frag_urls)` matching `tools/verify_workshop.py` URL coverage rules."""
    exact: set[str] = set()
    no_frag: set[str] = set()
    for md in md_files:
        if not md.is_file():
            continue
        text = md.read_text(encoding="utf-8", errors="ignore")
        for raw_u in _ADK_HTTP_URL_RE.findall(text):
            cleaned = raw_u.rstrip(".,;:)")
            exact.add(cleaned)
            exact.add(cleaned.rstrip("/"))
            base = cleaned.split("#", 1)[0]
            no_frag.add(base)
            no_frag.add(base.rstrip("/"))
    return exact, no_frag


def find_missing_manifest_urls(
    manifest_urls: Sequence[str],
    md_files: Sequence[Path],
) -> list[str]:
    """Return manifest URLs not covered by `md_files`, matching `tools/verify_workshop.py`."""
    exact, no_frag = collect_markdown_urls(md_files)
    missing: list[str] = []
    for u in manifest_urls:
        if "#" in u:
            covered = u in exact or u.rstrip("/") in exact
        else:
            covered = (
                u in exact
                or u.rstrip("/") in exact
                or u in no_frag
                or u.rstrip("/") in no_frag
            )
        if not covered:
            missing.append(u)
    return missing


def parse_teardown_dry_run_json(stdout: str) -> dict[str, Any]:
    """Parse and strictly validate the JSON payload from `infra/teardown.py --dry-run`."""
    decoder = json.JSONDecoder()
    parsed_objects: list[dict[str, Any]] = []
    idx = 0
    while idx < len(stdout):
        brace = stdout.find("{", idx)
        if brace == -1:
            break
        try:
            obj, end = decoder.raw_decode(stdout, brace)
        except json.JSONDecodeError:
            idx = brace + 1
            continue
        if isinstance(obj, dict):
            parsed_objects.append(obj)
        idx = end

    assert parsed_objects, f"teardown.py --dry-run did not emit a valid JSON object:\n{stdout}"
    payload = parsed_objects[-1]
    required_lists = ("deleted", "skipped", "errors")
    missing = [k for k in ("remaining_active", *required_lists) if k not in payload]
    assert not missing, (
        f"teardown.py --dry-run JSON missing required keys {missing} "
        f"(got {sorted(payload)}):\n{stdout}"
    )
    rem = payload["remaining_active"]
    assert isinstance(rem, int) and not isinstance(rem, bool), (
        f"'remaining_active' must be an int, got {rem!r}"
    )
    for key in required_lists:
        assert isinstance(payload[key], list), (
            f"'{key}' must be a list, got {type(payload[key]).__name__}"
        )
    if "dry_run" in payload:
        assert payload["dry_run"] is True, f"Expected dry_run=True, got {payload['dry_run']!r}"
    return payload


def discover_fastapi_routes(
    slug: str,
    app_dir_rel: str,
    *,
    method: str = "get",
    exclude_builtin: bool = True,
    include_parameterized: bool = False,
    timeout: int = 60,
) -> list[str]:
    """Discover OpenAPI routes for `method`, optionally excluding ADK built-ins and path params."""
    resp = probe_fastapi_app(slug, app_dir_rel, [("GET", "/openapi.json", None)], timeout=timeout)[0]
    assert resp["status"] == 200 and isinstance(resp["json"], dict), (
        f"Failed to fetch /openapi.json from {slug}/{app_dir_rel}: status={resp['status']}"
    )
    method_low = method.lower()
    paths = resp["json"].get("paths", {})
    routes: list[str] = []
    for route_path, methods in paths.items():
        if not isinstance(methods, dict) or method_low not in methods:
            continue
        rstr = str(route_path)
        if not include_parameterized and "{" in rstr:
            continue
        if exclude_builtin:
            if rstr in ADK_BUILTIN_FASTAPI_ROUTES or rstr.startswith("/dev-ui/"):
                continue
            if method_low == "post" and rstr in ADK_BUILTIN_FASTAPI_POST_ROUTES:
                continue
        routes.append(rstr)
    return sorted(routes)


def probe_fastapi_custom_views(
    slug: str,
    app_dir_rel: str,
    expected_view_keywords: dict[str, tuple[str, ...]],
    *,
    not_found_path: str | None = None,
    require_distinct_routes: bool = True,
    timeout: int = 60,
) -> dict[str, dict[str, Any]]:
    """Probe custom FastAPI views via OpenAPI with zero built-in route or root fallback bleed."""
    init_reqs: list[tuple[str, str, dict[str, Any] | list[Any] | str | None]] = [
        ("GET", "/", None),
        ("GET", "/openapi.json", None),
    ]
    if not_found_path is not None:
        init_reqs.append(("GET", not_found_path, None))

    init_resps = probe_fastapi_app(slug, app_dir_rel, init_reqs, timeout=timeout)
    root_resp = init_resps[0]
    openapi_resp = init_resps[1]
    assert root_resp["status"] == 200 and len((root_resp["text"] or "").strip()) > 20, (
        f"{slug}/{app_dir_rel} GET / failed: status={root_resp['status']}"
    )
    assert openapi_resp["status"] == 200 and isinstance(openapi_resp["json"], dict), (
        f"{slug}/{app_dir_rel} GET /openapi.json failed: status={openapi_resp['status']}"
    )
    if not_found_path is not None:
        nf_resp = init_resps[2]
        assert nf_resp["status"] == 404, (
            f"{slug}/{app_dir_rel} GET {not_found_path} expected 404, got {nf_resp['status']}"
        )
        assert "Traceback (most recent call last)" not in (nf_resp["text"] or ""), (
            f"{slug}/{app_dir_rel} leaked Python traceback on 404"
        )

    paths = openapi_resp["json"].get("paths", {})
    custom_paths = sorted(
        str(p)
        for p, methods in paths.items()
        if isinstance(methods, dict)
        and "get" in methods
        and "{" not in str(p)
        and str(p) not in ADK_BUILTIN_FASTAPI_ROUTES
        and not str(p).startswith("/dev-ui/")
    )
    assert len(custom_paths) >= len(expected_view_keywords), (
        f"{slug}/{app_dir_rel} exposes only {len(custom_paths)} custom GET routes {custom_paths} "
        f"(need >= {len(expected_view_keywords)} for {sorted(expected_view_keywords)})"
    )

    probed = probe_fastapi_app(
        slug,
        app_dir_rel,
        [("GET", p, None) for p in custom_paths],
        timeout=timeout,
    )
    ok_responses = [
        r
        for r in probed
        if r["status"] == 200 and (r["json"] is not None or len((r["text"] or "").strip()) > 20)
    ]
    assert len(ok_responses) >= len(expected_view_keywords), (
        f"{slug}/{app_dir_rel} returned only {len(ok_responses)} healthy custom views "
        f"out of {custom_paths}"
    )

    candidates: dict[str, list[int]] = {}
    for view_name, keywords in expected_view_keywords.items():
        kws = tuple(k.lower() for k in keywords)
        matched_idxs = [
            idx
            for idx, resp in enumerate(ok_responses)
            if any(kw in (resp["path"] + "\n" + (resp["text"] or "")).lower() for kw in kws)
        ]
        assert matched_idxs, (
            f"{slug}/{app_dir_rel} missing custom view {view_name!r} matching {keywords}; "
            f"probed healthy custom routes: {[r['path'] for r in ok_responses]}"
        )
        candidates[view_name] = matched_idxs

    if not require_distinct_routes:
        return {v: ok_responses[idxs[0]] for v, idxs in candidates.items()}

    ordered_views = sorted(candidates, key=lambda v: len(candidates[v]))
    assignment: dict[str, int] = {}
    used: set[int] = set()

    def _assign(pos: int) -> bool:
        if pos == len(ordered_views):
            return True
        vname = ordered_views[pos]
        for idx in candidates[vname]:
            if idx in used:
                continue
            used.add(idx)
            assignment[vname] = idx
            if _assign(pos + 1):
                return True
            used.remove(idx)
            assignment.pop(vname, None)
        return False

    assert _assign(0), (
        f"{slug}/{app_dir_rel} could not map distinct custom routes to all views "
        f"{sorted(expected_view_keywords)}; candidate indices={candidates}, "
        f"routes={[r['path'] for r in ok_responses]}"
    )
    return {v: ok_responses[assignment[v]] for v in expected_view_keywords}


def _run_tools_json_probe(
    code: str,
    payload: dict[str, Any],
    *,
    timeout: int = 120,
) -> dict[str, Any]:
    """Run an isolated `TOOLS_PYTHON` snippet with JSON stdin/stdout (zero host `tools` imports)."""
    res = run_cmd(
        [str(TOOLS_PYTHON), "-c", textwrap.dedent(code)],
        cwd=REPO_ROOT,
        env=clean_env(extra={"PYTHONPATH": str(REPO_ROOT)}),
        timeout=timeout,
        input_text=json.dumps(payload),
    )
    assert res.returncode == 0, (
        f"TOOLS_PYTHON probe failed (rc={res.returncode}):\n{res.combined_output}"
    )
    lines = [ln for ln in res.stdout.splitlines() if ln.strip()]
    assert lines, f"TOOLS_PYTHON probe emitted empty stdout:\n{res.combined_output}"
    return json.loads(lines[-1])


def probe_adk_gold_standard_flags(*, timeout: int = 30) -> dict[str, bool]:
    """Read public `ADK_GOLD_STANDARD` workshop flags via an isolated `TOOLS_PYTHON` subprocess."""
    code = """
    import importlib, json
    mod = importlib.import_module("tools.verify_workshop")
    flags = {str(k): bool(v) for k, v in mod.ADK_GOLD_STANDARD.items()}
    print(json.dumps({"flags": flags}))
    """
    data = _run_tools_json_probe(code, {}, timeout=timeout)
    return {str(k): bool(v) for k, v in data["flags"].items()}


def probe_static_guards(
    paths: Sequence[Path],
    *,
    strict_runtime_hygiene: bool = True,
    timeout: int = 60,
) -> list[str]:
    """Invoke public `check_workshop_static_guards` via an isolated `TOOLS_PYTHON` subprocess."""
    code = """
    import importlib, json, sys
    from pathlib import Path
    req = json.loads(sys.stdin.read())
    mod = importlib.import_module("tools.verify_workshop")
    findings = mod.check_workshop_static_guards(
        [Path(p) for p in req["paths"]],
        strict_runtime_hygiene=bool(req["strict_runtime_hygiene"]),
    )
    print(json.dumps({"findings": [str(f) for f in findings]}))
    """
    data = _run_tools_json_probe(
        code,
        {"paths": [str(p) for p in paths], "strict_runtime_hygiene": bool(strict_runtime_hygiene)},
        timeout=timeout,
    )
    return [str(f) for f in data["findings"]]


def probe_adk_gold_standard(
    wname: str,
    wdir: Path,
    tracked_paths: Sequence[Path] | None = None,
    *,
    run_agent_loader: bool = False,
    timeout: int = 120,
) -> list[str]:
    """Invoke public `check_adk_gold_standard` via an isolated `TOOLS_PYTHON` subprocess."""
    paths_list = list(tracked_paths) if tracked_paths is not None else find_non_venv_files(wdir, "*")
    code = """
    import importlib, json, sys
    from pathlib import Path
    req = json.loads(sys.stdin.read())
    mod = importlib.import_module("tools.verify_workshop")
    errors = mod.check_adk_gold_standard(
        req["wname"],
        Path(req["wdir"]),
        [Path(p) for p in req["tracked_paths"]],
        run_agent_loader=bool(req["run_agent_loader"]),
    )
    print(json.dumps({"errors": [str(e) for e in errors]}))
    """
    data = _run_tools_json_probe(
        code,
        {
            "wname": wname,
            "wdir": str(wdir),
            "tracked_paths": [str(p) for p in paths_list],
            "run_agent_loader": bool(run_agent_loader),
        },
        timeout=timeout,
    )
    return [str(e) for e in data["errors"]]


def probe_discover_workshop_scripts(
    slug: str,
    *,
    timeout: int = 60,
) -> list[dict[str, Any]]:
    """Invoke public `discover_scripts` in `tools.run_workshop_scripts` via a `TOOLS_PYTHON` subprocess."""
    code = """
    import importlib, json, sys
    from pathlib import Path
    req = json.loads(sys.stdin.read())
    repo_root = Path(req["repo_root"])
    mod = importlib.import_module("tools.run_workshop_scripts")
    items = mod.discover_scripts(Path(req["wdir"]))
    out = []
    for p, extra_args, allow_stub in items:
        try:
            rel = p.relative_to(repo_root).as_posix()
        except ValueError:
            rel = p.as_posix()
        out.append({
            "script": str(p),
            "rel": rel,
            "name": p.name,
            "args": [str(a) for a in extra_args],
            "allow_stub": bool(allow_stub),
        })
    print(json.dumps({"items": out}))
    """
    data = _run_tools_json_probe(
        code,
        {"wdir": str(workshop_dir(slug)), "repo_root": str(REPO_ROOT)},
        timeout=timeout,
    )
    return list(data["items"])


_SHELL_PREFIX_KEYWORDS = frozenset({"do", "then", "else", "elif", "!"})
_SHELL_ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_VERIFY_RUNNER_PREFIXES = ("python", "uv", "env", "timeout", "nice", "time")
_VERIFY_VALUE_FLAGS = frozenset({"--workers", "-w", "--timeout", "--output", "-o", "--format"})


def _strip_shell_comment(line: str) -> str:
    """Strip an unquoted POSIX shell `#` comment while preserving `#` inside quotes or words."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and not in_single:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            continue
        if ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1] in " \t;|&()":
                return line[:idx]
    return line


def _has_line_continuation(code: str) -> bool:
    """Return True when `code` ends with an odd number of trailing backslashes."""
    count = 0
    for ch in reversed(code):
        if ch == "\\":
            count += 1
        else:
            break
    return (count % 2) == 1


def _extract_active_shell_lines(script: str) -> list[str]:
    """Skip `#`-comment lines before folding trailing `\\` continuations into logical lines."""
    active_lines: list[str] = []
    buf = ""
    for raw in script.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            if buf:
                active_lines.append(buf.strip())
                buf = ""
            continue
        code_only = _strip_shell_comment(stripped).rstrip()
        if not code_only:
            if buf:
                active_lines.append(buf.strip())
                buf = ""
            continue
        if _has_line_continuation(code_only):
            buf += code_only[:-1].rstrip() + " "
        else:
            active_lines.append((buf + code_only).strip())
            buf = ""
    if buf.strip():
        active_lines.append(buf.strip())
    return active_lines


def _split_shell_segments(line: str) -> list[str]:
    """Split a logical shell line into command segments on unquoted `&&`, `||`, `;`, and `|`."""
    segments: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    escaped = False
    idx = 0
    length = len(line)
    while idx < length:
        ch = line[idx]
        if escaped:
            buf.append(ch)
            escaped = False
            idx += 1
            continue
        if ch == "\\" and not in_single:
            buf.append(ch)
            escaped = True
            idx += 1
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            buf.append(ch)
            idx += 1
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            buf.append(ch)
            idx += 1
            continue
        if not in_single and not in_double:
            two = line[idx : idx + 2]
            if two in ("&&", "||"):
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf = []
                idx += 2
                continue
            if ch in (";", "|"):
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf = []
                idx += 1
                continue
        buf.append(ch)
        idx += 1
    tail = "".join(buf).strip()
    if tail:
        segments.append(tail)
    return segments


def _tokenize_shell_segment(segment: str) -> list[str]:
    """Tokenize a shell command segment via `shlex.split` with whitespace fallback."""
    try:
        return shlex.split(segment, comments=False, posix=True)
    except ValueError:
        return segment.split()


def _extract_verify_args(tokens: list[str]) -> list[str] | None:
    """Return CLI argument tokens after `verify-workshop`/`verify_workshop.py`, or None."""
    idx = 0
    while idx < len(tokens) and (
        tokens[idx] in _SHELL_PREFIX_KEYWORDS or _SHELL_ENV_ASSIGN_RE.match(tokens[idx])
    ):
        idx += 1
    cmd_tokens = tokens[idx:]
    if not cmd_tokens:
        return None

    head_name = Path(cmd_tokens[0]).name
    if head_name in {"verify-workshop", "verify_workshop.py"}:
        return cmd_tokens[1:]

    if not any(head_name == prefix or head_name.startswith(prefix) for prefix in _VERIFY_RUNNER_PREFIXES):
        return None

    for pos, tok in enumerate(cmd_tokens[1:], start=1):
        tok_name = Path(tok).name
        if tok_name in {"verify-workshop", "verify_workshop.py"}:
            return cmd_tokens[pos + 1 :]
        if tok == "tools.verify_workshop" and cmd_tokens[pos - 1] == "-m":
            return cmd_tokens[pos + 1 :]
    return None


def _extract_verify_positionals(verify_args: list[str]) -> list[str]:
    """Extract non-flag positional arguments from `verify_workshop` CLI tokens."""
    positionals: list[str] = []
    skip_next = False
    for tok in verify_args:
        if skip_next:
            skip_next = False
            continue
        if tok in _VERIFY_VALUE_FLAGS:
            skip_next = True
            continue
        if tok.startswith("-"):
            continue
        positionals.append(tok)
    return positionals


def inspect_ci_adk_runs(ci_yaml: dict[str, Any] | str) -> tuple[list[str], list[str]]:
    """Inspect parsed ci.yml (or YAML text) active `run:` commands (excluding `#` comments).

    Returns `(missing_strict_slugs, live_gcp_violations)`.
    """
    if isinstance(ci_yaml, str):
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".yml",
            encoding="utf-8",
            delete=False,
        ) as tmp:
            tmp.write(ci_yaml)
            tmp_path = Path(tmp.name)
        try:
            ci_yaml = parse_yaml_via_venv(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)
    if not isinstance(ci_yaml, dict):
        return list(ADK_WORKSHOPS), []

    covered: set[str] = set()
    live_violations: list[str] = []

    jobs = ci_yaml.get("jobs") or {}
    if not isinstance(jobs, dict):
        return list(ADK_WORKSHOPS), []

    for job_name, job in jobs.items():
        if not isinstance(job, dict):
            continue
        matrix_vals: set[str] = set()
        strategy = job.get("strategy")
        if isinstance(strategy, dict) and isinstance(strategy.get("matrix"), dict):
            def _walk_matrix(node: Any) -> None:
                if isinstance(node, str):
                    matrix_vals.add(node)
                elif isinstance(node, list):
                    for item in node:
                        _walk_matrix(item)
                elif isinstance(node, dict):
                    for key, val in node.items():
                        if key == "exclude":
                            continue
                        _walk_matrix(val)

            _walk_matrix(strategy["matrix"])

        for step in job.get("steps") or []:
            if not isinstance(step, dict) or not isinstance(step.get("run"), str):
                continue
            active_lines = _extract_active_shell_lines(step["run"])
            strict_verify_segments: list[list[str]] = []
            non_verify_segments: list[str] = []

            for ln in active_lines:
                for seg in _split_shell_segments(ln):
                    if "--live-gcp" in seg:
                        live_violations.append(f"{job_name}: {seg}")
                    tokens = _tokenize_shell_segment(seg)
                    verify_args = _extract_verify_args(tokens)
                    if verify_args is None:
                        non_verify_segments.append(seg)
                        continue
                    if "--strict-docs" in verify_args:
                        strict_verify_segments.append(verify_args)

            if not strict_verify_segments:
                continue

            non_verify_blob = "\n".join(non_verify_segments)
            for verify_args in strict_verify_segments:
                positionals = _extract_verify_positionals(verify_args)
                if "all" in positionals:
                    covered.update(ADK_WORKSHOPS)
                    continue
                has_var_ref = any("$" in tok for tok in verify_args)
                for slug in ADK_WORKSHOPS:
                    if slug in positionals:
                        covered.add(slug)
                    elif has_var_ref and (
                        slug in matrix_vals
                        or re.search(rf"(?<![A-Za-z0-9_-]){re.escape(slug)}(?![A-Za-z0-9_-])", non_verify_blob)
                    ):
                        covered.add(slug)

    missing = [slug for slug in ADK_WORKSHOPS if slug not in covered]
    return missing, live_violations
