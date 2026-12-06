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
"""Offline tests for the 5 ADK 2.15 agent packages and 3-endpoint Remote MCP allowlist."""

from __future__ import annotations

import importlib

from google.adk.workflow import Workflow
from kc_ai_lab.catalog_ops import HOSTED_MCP_ENDPOINTS


def test_all_five_adk_agents_import_without_credentials() -> None:
    expected = (
        "discovery_agent",
        "enrichment_agent",
        "conversational_analyst",
        "guarded_analyst",
        "capstone_workflow",
    )
    for pkg in expected:
        mod = importlib.import_module(f"adk_agents.{pkg}")
        root = mod.agent.root_agent
        assert root is not None and getattr(root, "name", "")

    wf_mod = importlib.import_module("adk_agents.capstone_workflow.agent")
    assert isinstance(wf_mod.root_agent, Workflow)
    assert len(wf_mod.root_agent.edges) == 3


def test_guarded_and_capstone_metadata_callbacks_block_at_zero_bytes() -> None:
    guarded = importlib.import_module("adk_agents.guarded_analyst.agent")
    for bad_sql in (
        "SELECT * FROM kc_ai_workshop.thelook_users_copy LIMIT 5",
        "SELECT * FROM kc_ai_workshop.tmp_retail_revenue_dump_v2 LIMIT 5",
        "SELECT * FROM kc_ai_workshop.ins_claims_txn LIMIT 5",
        "SELECT * FROM kc_ai_workshop.INFORMATION_SCHEMA.TABLES",
        "DROP TABLE kc_ai_workshop.retail_fct_orders_certified",
    ):
        res = guarded.metadata_first_before_tool(None, {"query": bad_sql}, None)
        assert isinstance(res, dict) and res["blocked"] is True and res["bytes_billed"] == 0

    ok = guarded.metadata_first_before_tool(
        None,
        {"query": "SELECT region, SUM(gross_margin_usd) FROM kc_ai_workshop.retail_fct_orders_certified GROUP BY region"},
        None,
    )
    assert ok is None


def test_hosted_mcp_three_endpoints_fifteen_unique_tools() -> None:
    assert set(HOSTED_MCP_ENDPOINTS.keys()) == {
        "https://dataplex.googleapis.com/mcp",
        "https://dataplex.googleapis.com/mcp/data-products",
        "https://datalineage.googleapis.com/mcp",
    }
    unique = {tool for tools in HOSTED_MCP_ENDPOINTS.values() for tool in tools}
    assert len(unique) == 15
    assert "search_lineage" in HOSTED_MCP_ENDPOINTS["https://datalineage.googleapis.com/mcp"]
