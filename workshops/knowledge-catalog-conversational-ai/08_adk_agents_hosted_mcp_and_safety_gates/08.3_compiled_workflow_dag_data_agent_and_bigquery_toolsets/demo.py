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
"""Lesson 08.3 demo: Compiled ADK 2.15 `Workflow` DAG, `DataAgentToolset` & `BigQueryToolset`."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from adk_agents.conversational_analyst.agent import (  # noqa: E402
    root_agent as conversational_analyst,
)
from google.adk import workflow as adk_workflow  # noqa: E402
from google.adk.agents import LlmAgent  # noqa: E402
from google.adk.integrations.bigquery import (  # noqa: E402
    BigQueryToolset,
    data_insights_tool,
    get_bigquery_skill,
    search_tool,
)
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode  # noqa: E402
from google.adk.tools.data_agent import DataAgentToolConfig, DataAgentToolset  # noqa: E402
from google.adk.workflow import START, FunctionNode, Workflow  # noqa: E402
from kc_ai_lab.ca_client import build_ca_job_labels  # noqa: E402
from kc_ai_lab.config import MIN_BYTES_BILLED, KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402


def build_readonly_toolsets(cfg: KcAiConfig) -> tuple[DataAgentToolset, BigQueryToolset]:
    """Instantiate strictly read-only `DataAgentToolset` and `BigQueryToolset`."""
    if cfg.max_bytes_billed < MIN_BYTES_BILLED:
        raise ValueError(f"max_bytes_billed must be >= {MIN_BYTES_BILLED}")
    da_toolset = DataAgentToolset(
        data_agent_tool_config=DataAgentToolConfig(enable_data_agent_modification=False)
    )
    bq_toolset = BigQueryToolset(
        bigquery_tool_config=BigQueryToolConfig(
            write_mode=WriteMode.BLOCKED,
            maximum_bytes_billed=cfg.max_bytes_billed,
            job_labels=build_ca_job_labels(data_agent_id="kc-ai-workflow-analyst"),
        )
    )
    return da_toolset, bq_toolset


def build_compiled_workflow(cfg: KcAiConfig) -> Workflow:
    """Build a 3-stage compiled ADK 2.15 `Workflow` composing `LlmAgent` instances directly."""
    da_toolset, bq_toolset = build_readonly_toolsets(cfg)

    discover_node = LlmAgent(
        name="discover_catalog_context",
        model=cfg.gemini_model,
        description="Resolves certified GOLD tables and glossary terms before querying.",
        instruction="Identify certified GOLD tables and canonical KPI filters.",
    )
    analyze_node = LlmAgent(
        name="readonly_sql_analyst",
        model=cfg.gemini_model,
        description="Runs read-only Data Agent and BigQuery queries within the byte cap.",
        instruction=(
            "Use DataAgentToolset for BigQuery/Looker Chat (v1) and read-only BigQueryToolset "
            "(WriteMode.BLOCKED). Never query INFORMATION_SCHEMA."
        ),
        tools=[da_toolset, bq_toolset],
    )
    synthesize_node = LlmAgent(
        name="executive_synthesizer",
        model=cfg.gemini_model,
        description="Produces concise answers citing glossary terms and source table FQNs.",
        instruction="Summarize verified metrics with table FQNs and glossary definitions.",
    )
    return Workflow(
        name="kc_ai_lesson_08_3_workflow",
        description="Compiled 3-stage read-only analytics DAG.",
        edges=[
            (START, discover_node),
            (discover_node, analyze_node),
            (analyze_node, synthesize_node),
        ],
    )


async def inspect_runtime_contracts(cfg: KcAiConfig) -> dict[str, Any]:
    """Inspect compiled `Workflow`, async `get_tools()` surfaces, and BigQuery skills offline."""
    da_toolset, bq_toolset = build_readonly_toolsets(cfg)
    da_tools = [t.name for t in await da_toolset.get_tools()]
    bq_tools = [t.name for t in await bq_toolset.get_tools()]
    wf = build_compiled_workflow(cfg)
    ai_ml_skill = get_bigquery_skill("bigquery-ai-ml")
    graph_skill = get_bigquery_skill("bigquery-graph")

    assert not hasattr(adk_workflow, "AgentNode"), "AgentNode must not exist in ADK 2.15"
    assert FunctionNode is not None
    assert callable(search_tool.search_catalog)
    assert callable(data_insights_tool.ask_data_insights)
    assert len(da_tools) == 3

    return {
        "lesson": "08.3",
        "workflow_class": type(wf).__name__,
        "workflow_name": wf.name,
        "workflow_edge_count": len(wf.edges),
        "has_agent_node": hasattr(adk_workflow, "AgentNode"),
        "embedded_analyst_name": conversational_analyst.name,
        "data_agent_modification_enabled": da_toolset._tool_settings.enable_data_agent_modification,
        "data_agent_readonly_tools": da_tools,
        "bigquery_write_mode": str(bq_toolset._tool_settings.write_mode.value),
        "bigquery_max_bytes_billed": bq_toolset._tool_settings.maximum_bytes_billed,
        "bigquery_readonly_tools": bq_tools,
        "bigquery_skills": [ai_ml_skill.name, graph_skill.name],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print Workflow & toolset plan.")
    parser.add_argument("--dry-run", action="store_true", help="Inspect toolsets & DAG offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        print(json.dumps(asyncio.run(inspect_runtime_contracts(cfg)), indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(
            check_live_apis=True,
            required_apis=(
                "bigquery.googleapis.com",
                "geminidataanalytics.googleapis.com",
                "dataplex.googleapis.com",
            ),
        )
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    summary = asyncio.run(inspect_runtime_contracts(cfg))
    summary["live_apis_verified"] = True
    summary["project_masked"] = cfg.masked_project_id
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
