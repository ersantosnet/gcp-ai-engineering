#!/usr/bin/env python3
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
"""Lesson l03_5 6-stage CLI runner for BuiltInCodeExecutor quantitative analysis."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.code_executors import BuiltInCodeExecutor

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent.model_copy(deep=True)


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify BuiltInCodeExecutor attachment and document sandbox & deprecation boundaries."""
    _ = cfg
    prefix = "[offline] " if offline else ""
    assert isinstance(lesson_agent.root_agent.code_executor, BuiltInCodeExecutor), (
        "Expected lesson_agent.root_agent.code_executor to be BuiltInCodeExecutor."
    )
    lines = [
        (
            f"{prefix}Verified raw root_agent.code_executor is BuiltInCodeExecutor "
            "(stateless Gemini-managed Python sandbox, zero deprecation warnings)."
        ),
        (
            f"{prefix}Boundary check: BuiltInCodeExecutor cannot open private VPC sockets, "
            "read GCS buckets directly, or install custom pip wheels. Do NOT import the removed "
            "ADK 1.x Vertex AI code executor (removed from google-adk[gcp] in ADK 2.15); graduate to "
            "AgentEngineSandboxCodeExecutor / CloudRunSandboxCodeExecutor in google-adk-advanced."
        ),
    ]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name="l03_5_code_execution",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Outerwear & Coats recorded 1,420 orders with $184,250.00 gross revenue, "
            "an 8.4% return rate, and a 42% cost-of-goods ratio. Write Python code to "
            "compute exact AOV, net revenue after returns, and net gross profit."
        ],
        owner_tag="basics:l03_5",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
