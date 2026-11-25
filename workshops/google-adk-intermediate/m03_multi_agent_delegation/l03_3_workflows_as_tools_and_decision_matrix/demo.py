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
"""6-stage demo runner for Lesson l03_3: Workflows as Tools (NodeTool) & AgentTool."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from google.adk.agents import BaseAgent, LlmAgent
from google.adk.workflow import Workflow
from pydantic import ValidationError

if __package__:
    from .agent import MODEL_ID, configure_clients, kpi_workflow, root_agent
else:
    from agent import MODEL_ID, configure_clients, kpi_workflow, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l03_3_workflows_as_tools_and_decision_matrix"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Configure live or offline BigQuery client and return the hybrid orchestrator."""
    cfg.apply_warning_free_env()
    configure_clients(bq_client=FakeBigQueryClient(project=cfg.project_id) if offline else None)
    return root_agent


def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Prove Workflow is not a BaseAgent (fails in sub_agents) and must be passed in tools=[wf] (NodeTool)."""
    is_base_agent = issubclass(Workflow, BaseAgent)
    assert is_base_agent is False, "Workflow must subclass BaseNode, not BaseAgent."

    tool_types = [type(t).__name__ for t in root_agent.tools]
    assert tool_types == ["NodeTool", "AgentTool"], f"Expected ['NodeTool', 'AgentTool'], got {tool_types}"

    sub_agent_err = ""
    invalid_children: list[Any] = [kpi_workflow]
    try:
        LlmAgent(
            name="broken_sub_agent_host",
            model=MODEL_ID,
            sub_agents=invalid_children,  # type: ignore[arg-type]
        )
    except ValidationError as exc:
        sub_agent_err = f"{type(exc).__name__}: {exc.errors()[0]['msg']}"
    assert sub_agent_err, "Expected Pydantic ValidationError passing Workflow in sub_agents."

    prefix = "[offline] " if offline else ""
    return (
        f"{prefix}Break-It verified Workflow-as-Tool invariants:\n"
        f"  1. issubclass(Workflow, BaseAgent) == {is_base_agent} -> passing Workflow via sub_agents "
        f"raised {sub_agent_err}.\n"
        f"  2. Passing tools=[kpi_workflow, AgentTool(..., include_plugins=False)] compiled {tool_types} "
        "with zero deprecation warnings."
    )


def main(argv: list[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Run the KPI workflow for Outerwear & Coats and define return rate."],
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
