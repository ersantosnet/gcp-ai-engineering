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
"""6-stage demo runner for Lesson l01_1: Sequential Workflow over TheLook BigQuery KPIs."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from google.adk import workflow as adk_workflow
from google.adk.workflow import Workflow

if __package__:
    from .agent import configure_clients, root_agent
else:
    from agent import configure_clients, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l01_1_sequential_workflow"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Configure live or offline BigQuery client and return the sequential Workflow."""
    cfg.apply_warning_free_env()
    configure_clients(bq_client=FakeBigQueryClient(project=cfg.project_id) if offline else None)
    return root_agent


def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Demonstrate ADK 2.15 graph validation: non-identifier lambda nodes and absent END symbol."""
    has_end = hasattr(adk_workflow, "END")
    caught_msg = ""
    try:
        Workflow(name="invalid_lambda_wf", edges=[("START", lambda x: x)])
    except Exception as exc:
        caught_msg = f"{type(exc).__name__}: {exc}"
    prefix = "[offline] " if offline else ""
    return (
        f"{prefix}Break-It verified two ADK 2.15 graph invariants:\n"
        f"  1. google.adk.workflow has END symbol? {has_end} (terminal nodes are inferred automatically).\n"
        f"  2. Anonymous lambda node rejected with -> {caught_msg}"
    )


def main(argv: list[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Generate today's TheLook top-category revenue briefing."],
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
