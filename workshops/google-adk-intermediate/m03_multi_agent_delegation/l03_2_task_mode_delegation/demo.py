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
"""6-stage demo runner for Lesson l03_2: Type-Safe Task Mode Delegation (mode='task')."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from google.adk.flows.llm_flows.agent_transfer import _get_transfer_targets

if __package__:
    from .agent import configure_clients, root_agent, sql_audit_worker
else:
    from agent import configure_clients, root_agent, sql_audit_worker

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l03_2_task_mode_delegation"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Configure BigQuery dry-run client and return the task-delegating manager."""
    cfg.apply_warning_free_env()
    configure_clients(bq_client=FakeBigQueryClient(project=cfg.project_id) if offline else None)
    return root_agent


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Verify real ADK 2.15 task-mode tool synthesis, SingleFlow leaf isolation, and FinishTaskTool validation."""
    coord_tools = [getattr(t, "name", type(t).__name__) for t in root_agent.tools]
    assert coord_tools == ["sql_audit_worker"], (
        f"Expected strictly synthesized ['sql_audit_worker'] tool matching sub_agent.name, got {coord_tools}"
    )

    worker_tools = [getattr(t, "name", getattr(t, "__name__", type(t).__name__)) for t in sql_audit_worker.tools]
    assert "finish_task" in worker_tools, f"Expected 'finish_task' on worker, got {worker_tools}"

    flow_name = type(sql_audit_worker._llm_flow).__name__
    transfer_targets = list(_get_transfer_targets(sql_audit_worker))
    assert flow_name == "SingleFlow", f"Expected SingleFlow leaf isolation, got {flow_name}"
    assert transfer_targets == [], f"Expected zero transfer targets on task leaf, got {transfer_targets}"

    finish_tool = next(t for t in sql_audit_worker.tools if getattr(t, "name", "") == "finish_task")
    # Pass an invalid finish_task payload missing required `approved` field
    bad_result = await finish_tool.run_async(
        args={"estimated_mb": 238.4, "issues": ["missing approved field"]},
        tool_context=None,  # type: ignore[arg-type]
    )
    assert isinstance(bad_result, dict) and (
        "error" in str(bad_result).lower() or "validation" in str(bad_result).lower()
    ), f"Expected structured FinishTaskTool validation error, got {bad_result!r}"

    prefix = "[offline] " if offline else ""
    return (
        f"{prefix}Break-It verified three ADK 2.15 task-mode contracts:\n"
        f"  1. Coordinator synthesized tool `{coord_tools}` (strictly matching worker.name).\n"
        f"  2. Worker tools={worker_tools}, flow={flow_name}, transfer_targets={transfer_targets}.\n"
        f"  3. Invalid finish_task payload returned structured validation error -> {bad_result}"
    )


def main(argv: list[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Audit this TheLook query against our 50 MB budget: "
            "SELECT * FROM `bigquery-public-data.thelook_ecommerce.order_items` "
            "CROSS JOIN `bigquery-public-data.thelook_ecommerce.products`"
        ],
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
