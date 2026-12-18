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
"""Compiled ADK 2.15 `Workflow` DAG wiring read-only OKF navigation -> attested BigQuery analysis -> citation synthesis."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_agents.attested_analyst.agent import (
    build_bigquery_toolset,
    make_dlp_model_armor_after_tool,
    make_trust_gate_before_tool,
    make_verify_sql_attestation_tool,
    verify_sql_attestation,
)
from adk_agents.bundle_navigator.agent import (
    build_navigator_tools,
    inspect_okf_concept,
    list_hosted_mcp_allowlist,
    scan_okf_concepts,
)
from google.adk.agents import LlmAgent
from google.adk.workflow import START, Workflow
from okf_lab.config import DEFAULT_GEMINI_MODEL, DEFAULT_MAX_BYTES_BILLED, OkfConfig


def build_workflow(
    model: Any | None = None,
    *,
    cfg: OkfConfig | None = None,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
    name: str = "okf_capstone_workflow",
    allowed_roots: Sequence[Path] | None = None,
    allow_unverified: bool = False,
) -> Workflow:
    """Build the 3-stage OKF v0.3 ADK 2.15 `Workflow` using direct `LlmAgent` edges."""
    stage_model = (
        model
        if model is not None
        else (cfg.gemini_model if cfg is not None else DEFAULT_GEMINI_MODEL)
    )
    max_bytes = cfg.max_bytes_billed if cfg is not None else DEFAULT_MAX_BYTES_BILLED

    nav_tools = (
        [scan_okf_concepts, inspect_okf_concept, list_hosted_mcp_allowlist]
        if allowed_roots is None
        else list(build_navigator_tools(allowed_roots=allowed_roots))
    )
    verify_tool = (
        verify_sql_attestation
        if allowed_roots is None
        else make_verify_sql_attestation_tool(allowed_roots=allowed_roots)
    )

    navigate_stage = LlmAgent(
        name="navigate_okf_bundle",
        model=stage_model,
        description=(
            "Stage 1: Read-only OKF v0.3 progressive-disclosure bundle navigator and hosted MCP "
            "allowlist explorer (zero BigQuery execution tools)."
        ),
        instruction=(
            "Discover candidate OKF v0.3 concepts with `scan_okf_concepts`, resolve full trust "
            "tiers, freshness, and `superseded_by` chains via `inspect_okf_concept`, and confirm "
            "available read-only Knowledge Catalog Remote MCP tools via "
            "`list_hosted_mcp_allowlist`. Exclude deprecated or unverified concepts before "
            "handing off to the attested analyst stage."
        ),
        tools=nav_tools,
    )

    analyst_stage = LlmAgent(
        name="attested_bq_analyst",
        model=stage_model,
        description=(
            "Stage 2: Read-only BigQuery analyst (`WriteMode.BLOCKED`) protected by Layer 1 Trust "
            "Gate (0 B), Cloud DLP v2, Regional Model Armor REP, and deterministic SQL attestation."
        ),
        instruction=(
            "Run strictly read-only parameterized BigQuery queries matching sanctioned OKF "
            "`Attested Computation` contracts through `BigQueryToolset` (`WriteMode.BLOCKED`), "
            "then verify the authoritative job and result rows with `verify_sql_attestation`. "
            "Never report a number whose attestation fails or is blocked by Layer 1–3 safety."
        ),
        tools=[
            build_bigquery_toolset(max_bytes_billed=max_bytes),
            verify_tool,
        ],
        before_tool_callback=make_trust_gate_before_tool(
            cfg,
            allow_unverified=allow_unverified,
            allowed_roots=allowed_roots,
        ),
        after_tool_callback=make_dlp_model_armor_after_tool(
            cfg,
            dlp_client=dlp_client,
            ma_client=ma_client,
        ),
    )

    synthesize_stage = LlmAgent(
        name="citation_synthesizer",
        model=stage_model,
        description=(
            "Stage 3: Produces concise, citation-backed executive answers with OKF concept IDs, "
            "trust tiers, staleness disclaimers, and attested BigQuery job IDs."
        ),
        instruction=(
            "Synthesize the final answer solely from verified OKF concepts and attested BigQuery "
            "outputs produced by earlier stages. Cite every concept ID, trust tier, staleness "
            "caveat, and authoritative BigQuery `job_id`. Never fabricate numbers when a query "
            "was blocked or failed attestation."
        ),
    )

    return Workflow(
        name=name,
        description=(
            "End-to-end governed Open Knowledge Format (OKF v0.3) ADK 2.15 Workflow: "
            "read-only navigation -> attested BigQuery analysis -> citation synthesis."
        ),
        edges=[
            (START, navigate_stage),
            (navigate_stage, analyst_stage),
            (analyst_stage, synthesize_stage),
        ],
    )


root_agent: Workflow = build_workflow()
