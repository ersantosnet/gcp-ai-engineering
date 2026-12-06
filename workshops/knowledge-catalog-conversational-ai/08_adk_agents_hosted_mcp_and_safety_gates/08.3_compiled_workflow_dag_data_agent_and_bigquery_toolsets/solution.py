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
"""Lesson 08.3 reference solution: read-only toolsets & compiled ADK 2.15 `Workflow` DAG."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.adk.agents import LlmAgent  # noqa: E402
from google.adk.integrations.bigquery import BigQueryToolset, get_bigquery_skill  # noqa: E402
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode  # noqa: E402
from google.adk.tools.data_agent import DataAgentToolConfig, DataAgentToolset  # noqa: E402
from google.adk.workflow import START, Workflow  # noqa: E402
from kc_ai_lab.ca_client import build_ca_job_labels  # noqa: E402
from kc_ai_lab.config import MIN_BYTES_BILLED, KcAiConfig, load_config  # noqa: E402


def build_readonly_data_agent_toolset() -> DataAgentToolset:
    """Return read-only `DataAgentToolset` (`enable_data_agent_modification=False`)."""
    return DataAgentToolset(
        data_agent_tool_config=DataAgentToolConfig(enable_data_agent_modification=False)
    )


def build_readonly_bigquery_toolset(cfg: KcAiConfig) -> BigQueryToolset:
    """Return read-only `BigQueryToolset` (`WriteMode.BLOCKED`, `>= 50 MiB` cap, FinOps labels)."""
    if cfg.max_bytes_billed < MIN_BYTES_BILLED:
        raise ValueError(f"`max_bytes_billed` must be >= {MIN_BYTES_BILLED} (50 MiB).")
    return BigQueryToolset(
        bigquery_tool_config=BigQueryToolConfig(
            write_mode=WriteMode.BLOCKED,
            maximum_bytes_billed=cfg.max_bytes_billed,
            job_labels=build_ca_job_labels(data_agent_id="kc-ai-bq-analyst"),
        )
    )


def build_analytics_workflow(cfg: KcAiConfig) -> Workflow:
    """Compose 3 `LlmAgent` stages directly inside an ADK 2.15 `Workflow` DAG."""
    discover = LlmAgent(
        name="discover",
        model=cfg.gemini_model,
        description="Resolves certified GOLD tables and Business Glossary terms.",
        instruction="Select certified GOLD tables only and surface canonical KPI filters.",
    )
    analyze = LlmAgent(
        name="analyze",
        model=cfg.gemini_model,
        description="Executes read-only queries via DataAgentToolset and BigQueryToolset.",
        instruction="Prefer published Data Agents; enforce read-only SQL within byte caps.",
        tools=[build_readonly_data_agent_toolset(), build_readonly_bigquery_toolset(cfg)],
    )
    synthesize = LlmAgent(
        name="synthesize",
        model=cfg.gemini_model,
        description="Synthesizes citation-backed executive answers.",
        instruction="Cite table FQNs and Business Glossary terms for every figure.",
    )
    return Workflow(
        name="governed_analytics_workflow",
        description="Three-stage compiled read-only Knowledge Catalog analytics DAG.",
        edges=[(START, discover), (discover, analyze), (analyze, synthesize)],
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan.")
    parser.add_argument("--dry-run", action="store_true", help="Self-verify solution offline.")
    parser.parse_args(list(argv) if argv is not None else None)

    cfg = load_config()
    da = build_readonly_data_agent_toolset()
    bq = build_readonly_bigquery_toolset(cfg)
    wf = build_analytics_workflow(cfg)
    da_names = [t.name for t in asyncio.run(da.get_tools())]
    skill = get_bigquery_skill("bigquery-ai-ml")

    assert da._tool_settings.enable_data_agent_modification is False
    assert bq._tool_settings.write_mode == WriteMode.BLOCKED
    assert isinstance(wf, Workflow) and len(wf.edges) == 3
    assert len(da_names) == 3

    print(
        json.dumps(
            {
                "lesson": "08.3",
                "status": "verified",
                "workflow_name": wf.name,
                "edge_count": len(wf.edges),
                "data_agent_tools": da_names,
                "bigquery_write_mode": bq._tool_settings.write_mode.value,
                "skill_loaded": skill.name,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
