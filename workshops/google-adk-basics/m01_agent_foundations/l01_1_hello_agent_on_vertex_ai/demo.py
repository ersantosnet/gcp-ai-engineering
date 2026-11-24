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
"""Lesson l01_1 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.agents import LlmAgent
from pydantic import ValidationError

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Trigger controlled LlmAgent name and mode validation errors."""
    _ = cfg
    prefix = "[offline] " if offline else ""
    lines: list[str] = []

    try:
        LlmAgent(name="01_invalid_agent", model=lesson_agent.DEFAULT_MODEL)
    except (ValidationError, ValueError) as exc:
        lines.append(
            f"{prefix}Caught invalid identifier error ({type(exc).__name__}): "
            "LlmAgent.name must be a valid Python identifier (no leading digits)."
        )

    try:
        LlmAgent(
            name="thelook_bad_mode",
            model=lesson_agent.DEFAULT_MODEL,
            mode="strict_json",  # type: ignore[arg-type]
        )
    except (ValidationError, ValueError) as exc:
        lines.append(
            f"{prefix}Caught invalid mode error ({type(exc).__name__}): "
            "LlmAgent.mode accepts only 'chat', 'task', or 'single_turn' (delegation semantics, not JSON schema mode)."
        )

    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name="l01_1_hello_agent_on_vertex_ai",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Which four core tables in bigquery-public-data.thelook_ecommerce "
            "power revenue and return-rate analysis?"
        ],
        owner_tag="basics:l01_1",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
