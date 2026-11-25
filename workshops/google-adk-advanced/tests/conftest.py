# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Shared pytest constants and offline isolation helpers for workshops/google-adk-advanced/tests/."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from adk_lab.offline import activate_offline_mode

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
MANIFESTS_DIR = WORKSHOP_DIR / "infra" / "manifests"

M01_M03_LESSONS: tuple[tuple[str, str], ...] = (
    ("m01_advanced_agents_and_durable_orchestration", "l01_1_custom_base_agent_model_cascade"),
    ("m01_advanced_agents_and_durable_orchestration", "l01_2_durable_resumable_graphs"),
    ("m01_advanced_agents_and_durable_orchestration", "l01_3_structured_payload_approvals"),
    ("m02_protocols_openapi_mcp_a2a", "l02_1_openapi_toolset_for_cloud_run_apis"),
    ("m02_protocols_openapi_mcp_a2a", "l02_2_expose_agent_as_mcp_server"),
    ("m02_protocols_openapi_mcp_a2a", "l02_3_a2a_server_on_cloud_run"),
    ("m02_protocols_openapi_mcp_a2a", "l02_4_a2a_client_via_agent_registry"),
    ("m03_context_engineering_and_extensibility", "l03_1_context_caching_and_compaction"),
    ("m03_context_engineering_and_extensibility", "l03_2_plugins_and_bigquery_agent_analytics"),
    ("m03_context_engineering_and_extensibility", "l03_3_agent_skills_and_skill_registry"),
    ("m03_context_engineering_and_extensibility", "l03_4_agent_sandbox_code_execution"),
    ("m03_context_engineering_and_extensibility", "l03_5_consumption_tiers_and_model_routing"),
)

M04_M07_LESSONS: tuple[tuple[str, str], ...] = (
    ("m04_state_memory_and_knowledge", "l04_1_agent_runtime_sessions"),
    ("m04_state_memory_and_knowledge", "l04_2_memory_bank"),
    ("m04_state_memory_and_knowledge", "l04_3_rag_engine_grounding"),
    ("m04_state_memory_and_knowledge", "l04_4_conversational_analytics_data_agents"),
    ("m04_state_memory_and_knowledge", "l04_5_spanner_operational_data_and_vector_search"),
    ("m05_governance_and_security", "l05_1_agent_identity_and_least_privilege"),
    ("m05_governance_and_security", "l05_2_agent_registry_and_bindings"),
    ("m05_governance_and_security", "l05_3_agent_gateway_ingress_and_egress"),
    ("m05_governance_and_security", "l05_4_model_armor_defense_in_depth"),
    ("m06_multimodal_and_event_driven_agents", "l06_1_live_voice_agent"),
    ("m06_multimodal_and_event_driven_agents", "l06_2_generative_ui"),
    ("m06_multimodal_and_event_driven_agents", "l06_3_ambient_agents_pubsub_eventarc"),
    ("m07_quality_and_capstone", "l07_1_agent_evaluation_with_adk"),
    ("m07_quality_and_capstone", "l07_2_capstone_governed_data_agent"),
)

ALL_26_LESSONS: tuple[tuple[str, str], ...] = M01_M03_LESSONS + M04_M07_LESSONS

LEGACY_STUB_DIRS: tuple[str, ...] = (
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
)


@pytest.fixture(autouse=True)
def _force_offline_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep all unit tests deterministic with zero live GCP calls."""
    monkeypatch.setenv("ADK_OFFLINE", "1")
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    monkeypatch.setenv("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "false")
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    activate_offline_mode(True)
    yield
    activate_offline_mode(os.getenv("ADK_OFFLINE", "0") == "1")
