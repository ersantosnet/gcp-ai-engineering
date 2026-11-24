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
"""Shared pytest fixtures and curriculum constants for workshops/google-adk-basics/."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from adk_lab.offline import offline_mode_context

WORKSHOP_DIR: Path = Path(__file__).resolve().parent.parent

ALL_23_LESSONS: tuple[tuple[str, str], ...] = (
    # Module 01 — Agent Foundations
    ("m01_agent_foundations", "l01_1_hello_agent_on_vertex_ai"),
    ("m01_agent_foundations", "l01_2_runner_sessions_and_events"),
    ("m01_agent_foundations", "l01_3_generation_config_and_labels"),
    ("m01_agent_foundations", "l01_4_app_and_adk_cli"),
    # Module 02 — Structured Contracts
    ("m02_structured_contracts", "l02_1_output_schema_and_output_key"),
    ("m02_structured_contracts", "l02_2_input_schema_validation"),
    # Module 03 — Tools on Google Cloud
    ("m03_tools_on_google_cloud", "l03_1_function_tools_over_bigquery"),
    ("m03_tools_on_google_cloud", "l03_2_bigquery_toolset"),
    ("m03_tools_on_google_cloud", "l03_3_agents_as_tools"),
    ("m03_tools_on_google_cloud", "l03_4_google_search_and_vertex_ai_search"),
    ("m03_tools_on_google_cloud", "l03_5_code_execution"),
    # Module 04 — State, Sessions & Artifacts
    ("m04_state_sessions_artifacts", "l04_1_session_state_and_templating"),
    ("m04_state_sessions_artifacts", "l04_2_dynamic_instructions"),
    ("m04_state_sessions_artifacts", "l04_3_persistent_sessions"),
    ("m04_state_sessions_artifacts", "l04_4_artifacts_on_cloud_storage"),
    # Module 05 — Model Context Protocol
    ("m05_model_context_protocol", "l05_1_local_mcp_stdio"),
    ("m05_model_context_protocol", "l05_2_remote_mcp_on_cloud_run"),
    ("m05_model_context_protocol", "l05_3_google_cloud_managed_mcp"),
    ("m05_model_context_protocol", "l05_4_mcp_toolbox_for_databases"),
    # Module 06 — Config, Testing & First Deploy
    ("m06_config_testing_and_first_deploy", "l06_1_declarative_yaml_agents"),
    ("m06_config_testing_and_first_deploy", "l06_2_testing_agents"),
    ("m06_config_testing_and_first_deploy", "l06_3_first_deploy_to_agent_runtime"),
    ("m06_config_testing_and_first_deploy", "l06_4_capstone_thelook_analyst"),
)

LEGACY_18_STUBS: tuple[str, ...] = (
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
)


@pytest.fixture(autouse=True)
def isolated_adk_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Apply clean ADK 2.15 environment defaults and isolated temp state per test."""
    monkeypatch.setenv("GOOGLE_GENAI_USE_ENTERPRISE", "TRUE")
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
    monkeypatch.setenv("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "false")
    monkeypatch.setenv("ADK_LAB_LEDGER_PATH", str(tmp_path / ".adk_lab_state.json"))
    monkeypatch.setenv("MPLBACKEND", "Agg")
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")


@pytest.fixture
def offline_env() -> Iterator[None]:
    """Activate in-process `adk_lab` offline mode for deterministic tests."""
    with offline_mode_context(True):
        yield
